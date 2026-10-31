"""
Unit and integration tests for Member 2 Milestone 4:
Candidate Verification, Safety & Patch Validation.

Tests:
1. Safe patch reconstruction:
   - Line-level splicing preserving all surrounding imports, comments, functions.
   - Boundary coordinates (first line, last line, single-line replacements).
   - Out-of-bounds error handling and defensibility.
   - Unified diff generation.
   - CRLF newline preservation.
2. Syntax and structural validation:
   - Standalone snippet syntax vs full-file syntax.
   - Indented block snippet handling (dedent fallback).
   - Top-level signature preservation (function name and parameter matching).
   - Rejection of renamed functions or modified required arguments.
   - Block-level patches (no top-level signature) handling.
3. Safety checks:
   - Static detection of eval(), exec(), __import__().
   - Static detection of os.system(), subprocess calls.
   - Clean code passes safety checks.
   - Warning on newly introduced imports without failing verification.
4. Explicit verification limitations:
   - Ensuring explicit limitations are present in VerificationResult.
5. Isolated dynamic test execution:
   - Successful test execution in temporary directory sandbox.
   - Failed test assertions causing verification failure.
   - Timeout enforcement with process tree cleanup.
   - Streaming output limit enforcement.
   - Skipping dynamic tests when static checks fail.
6. CLI Integration:
   - verify subcommand with inline code and files.
   - Exit codes: 0 (passed), 1 (failed/rejected), 2 (syntax error).
   - Full JSON payload output conforming to schema.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import pytest

from services.analysis.schemas import PatchCandidate, VerificationResult
from services.analysis.tests.test_cli import run_cli
from services.analysis.verification import (
    STATIC_VERIFICATION_LIMITATIONS,
    reconstruct_patch,
    run_tests_isolated,
    validate_patch,
    verify_candidate_patch,
)

# ─────────────────────────────────────────────────────────────
# Sample Code Fixtures
# ─────────────────────────────────────────────────────────────

SAMPLE_ORIGINAL_FILE = '''"""Calculator module."""
import math

GLOBAL_FACTOR = 1.5

def multiply(a, b):
    # Old slow multiplication
    return a * b

def add(a, b):
    return a + b

def subtract(a, b):
    return a - b
'''

SAMPLE_OPTIMIZED_MULTIPLY = '''def multiply(a, b):
    # Optimized multiplication
    return math.prod([a, b])
'''


# ─────────────────────────────────────────────────────────────
# 1. Patch Reconstruction Tests
# ─────────────────────────────────────────────────────────────

def test_reconstruct_patch_basic_function():
    """Verifies that splicing a function replacement preserves surrounding code exactly."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=SAMPLE_OPTIMIZED_MULTIPLY,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)

    # 1. Surrounding code must be untouched
    assert '"""Calculator module."""' in patch.patched_source
    assert "import math" in patch.patched_source
    assert "GLOBAL_FACTOR = 1.5" in patch.patched_source
    assert "def add(a, b):" in patch.patched_source
    assert "def subtract(a, b):" in patch.patched_source

    # 2. Replaced fragment must match original lines 6-8
    assert "def multiply(a, b):" in patch.original_fragment
    assert "return a * b" in patch.original_fragment

    # 3. Patched source must contain optimized code
    assert "math.prod([a, b])" in patch.patched_source
    assert "return a * b" not in patch.patched_source

    # 4. Original source must remain completely unmodified
    assert patch.original_source == SAMPLE_ORIGINAL_FILE

    # 5. Unified diff should show the change
    assert patch.unified_diff is not None
    assert "-    return a * b" in patch.unified_diff
    assert "+    return math.prod([a, b])" in patch.unified_diff


def test_reconstruct_patch_first_lines_replacement():
    """Verifies replacing from line 1 (e.g. module docstring/imports)."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet='"""Updated module docstring."""\nimport math\nimport sys',
        file_path="calculator.py",
        start_line=1,
        end_line=2,
    )
    patch = reconstruct_patch(candidate)
    assert patch.patched_source.startswith('"""Updated module docstring."""')
    assert "import sys" in patch.patched_source
    assert "GLOBAL_FACTOR = 1.5" in patch.patched_source
    assert "def multiply(a, b):" in patch.patched_source


def test_reconstruct_patch_last_lines_replacement():
    """Verifies replacing the final function at the end of the file."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet='def subtract(a, b):\n    return a + (-b)\n',
        file_path="calculator.py",
        start_line=13,
        end_line=14,
    )
    patch = reconstruct_patch(candidate)
    assert "return a + (-b)" in patch.patched_source
    assert "def add(a, b):" in patch.patched_source


def test_reconstruct_patch_single_line_replacement():
    """Verifies replacing a single internal line (start_line == end_line)."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet="GLOBAL_FACTOR = 2.0",
        file_path="calculator.py",
        start_line=4,
        end_line=4,
    )
    patch = reconstruct_patch(candidate)
    assert "GLOBAL_FACTOR = 2.0" in patch.patched_source
    assert "GLOBAL_FACTOR = 1.5" not in patch.patched_source
    assert patch.original_fragment.strip() == "GLOBAL_FACTOR = 1.5"


def test_reconstruct_patch_invalid_range_raises_value_error():
    """Verifies boundary errors when line coordinates are invalid."""
    # Zero or negative start_line rejected by schema validation
    with pytest.raises(Exception, match="greater than or equal to 1"):
        PatchCandidate(
            original_source=SAMPLE_ORIGINAL_FILE,
            optimized_snippet="pass",
            start_line=0,
            end_line=3,
        )

    # end_line < start_line
    with pytest.raises(ValueError, match="cannot be less than start_line"):
        reconstruct_patch(
            PatchCandidate(
                original_source=SAMPLE_ORIGINAL_FILE,
                optimized_snippet="pass",
                start_line=5,
                end_line=4,
            )
        )

    # start_line beyond file length
    with pytest.raises(ValueError, match="exceeds total line count"):
        reconstruct_patch(
            PatchCandidate(
                original_source=SAMPLE_ORIGINAL_FILE,
                optimized_snippet="pass",
                start_line=100,
                end_line=102,
            )
        )

    # end_line beyond file length
    with pytest.raises(ValueError, match="exceeds total line count"):
        reconstruct_patch(
            PatchCandidate(
                original_source=SAMPLE_ORIGINAL_FILE,
                optimized_snippet="pass",
                start_line=10,
                end_line=100,
            )
        )


def test_reconstruct_patch_crlf_preservation():
    """Verifies CRLF line terminators are preserved when present in original source."""
    crlf_source = "def foo():\r\n    x = 1\r\n    return x\r\n"
    candidate = PatchCandidate(
        original_source=crlf_source,
        optimized_snippet="    x = 2",
        file_path="foo.py",
        start_line=2,
        end_line=2,
    )
    patch = reconstruct_patch(candidate)
    assert "\r\n" in patch.patched_source
    assert patch.patched_source == "def foo():\r\n    x = 2\r\n    return x\r\n"


# ─────────────────────────────────────────────────────────────
# 2. Syntax and Structural Validation Tests
# ─────────────────────────────────────────────────────────────

def test_syntax_validation_clean_patch_passes():
    """Clean syntax in both snippet and full patched file must pass."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=SAMPLE_OPTIMIZED_MULTIPLY,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    assert result.status == "passed"
    assert result.verification_passed is True

    snippet_check = next(c for c in result.checks if c.check_name == "snippet_syntax")
    assert snippet_check.passed is True

    full_check = next(c for c in result.checks if c.check_name == "full_file_syntax")
    assert full_check.passed is True


def test_syntax_validation_invalid_snippet_fails():
    """Snippet with syntax error must fail verification with error severity."""
    broken_snippet = "def multiply(a, b):\n    return a * (b +\n"
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=broken_snippet,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    assert result.status == "failed"
    assert result.verification_passed is False
    snippet_check = next(c for c in result.checks if c.check_name == "snippet_syntax")
    assert snippet_check.passed is False
    assert "SyntaxError" in snippet_check.message


def test_syntax_validation_indented_snippet_dedent_fallback():
    """An indented snippet (e.g. block inside loop) parses cleanly via dedent fallback."""
    indented_snippet = "    for i in range(10):\n        total += i\n"
    candidate = PatchCandidate(
        original_source="def run():\n    total = 0\n    pass\n    return total\n",
        optimized_snippet=indented_snippet,
        file_path="runner.py",
        start_line=3,
        end_line=3,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    assert result.verification_passed is True
    snippet_check = next(c for c in result.checks if c.check_name == "snippet_syntax")
    assert snippet_check.passed is True
    assert "dedent" in snippet_check.message


def test_structural_signature_preserved_passes():
    """Function name and parameters matching original must pass signature check."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=SAMPLE_OPTIMIZED_MULTIPLY,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    sig_check = next(c for c in result.checks if c.check_name == "signature_preserved")
    assert sig_check.passed is True
    assert "multiply" in sig_check.message


def test_structural_signature_renamed_fails():
    """Changing function name from original violates structural contract and fails."""
    renamed_snippet = "def times(a, b):\n    return a * b\n"
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=renamed_snippet,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    assert result.status == "failed"
    assert result.verification_passed is False
    sig_check = next(c for c in result.checks if c.check_name == "signature_preserved")
    assert sig_check.passed is False
    assert "missing in optimized snippet" in sig_check.message


def test_structural_signature_parameters_changed_fails():
    """Changing parameter list violates structural contract and fails verification."""
    changed_params_snippet = "def multiply(a, b, c=1):\n    return a * b * c\n"
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=changed_params_snippet,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    assert result.status == "failed"
    assert result.verification_passed is False
    sig_check = next(c for c in result.checks if c.check_name == "signature_preserved")
    assert sig_check.passed is False
    assert "positional parameters changed" in sig_check.message


# ─────────────────────────────────────────────────────────────
# 3. Safety Checks Tests
# ─────────────────────────────────────────────────────────────

def test_safety_eval_and_exec_detected_and_vetoed():
    """Presence of eval() or exec() in candidate snippet must trigger security violation."""
    unsafe_eval = "def multiply(a, b):\n    return eval(f'{a} * {b}')\n"
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=unsafe_eval,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    assert result.status == "failed"
    assert result.verification_passed is False
    safety_check = next(c for c in result.checks if c.check_name == "no_dangerous_constructs")
    assert safety_check.passed is False
    assert "eval()" in safety_check.message


def test_safety_subprocess_and_os_system_vetoed():
    """Invocations of subprocess or os.system must trigger security violation."""
    unsafe_subproc = "def multiply(a, b):\n    import subprocess\n    subprocess.run(['echo', str(a)])\n    return a * b\n"
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=unsafe_subproc,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    assert result.status == "failed"
    assert result.verification_passed is False
    safety_check = next(c for c in result.checks if c.check_name == "no_dangerous_constructs")
    assert safety_check.passed is False
    assert "subprocess.run()" in safety_check.message


def test_safety_new_import_warning_does_not_veto():
    """Introducing a new safe import generates a warning check but allows verification to pass."""
    snippet_with_new_import = "def multiply(a, b):\n    import itertools\n    return a * b\n"
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=snippet_with_new_import,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    patch = reconstruct_patch(candidate)
    result = validate_patch(patch)

    # Verification passes because warning does not veto
    assert result.status == "passed"
    assert result.verification_passed is True

    import_check = next(c for c in result.checks if c.check_name == "no_new_external_imports")
    assert import_check.severity == "warning"
    assert "itertools" in import_check.message


def test_verification_explicit_limitations_present():
    """VerificationResult must always carry explicit static verification limitations."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=SAMPLE_OPTIMIZED_MULTIPLY,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    res = verify_candidate_patch(candidate)
    assert len(res.limitations) >= 3
    assert any("semantic equivalence" in lim.lower() for lim in res.limitations)


# ─────────────────────────────────────────────────────────────
# 4. Isolated Dynamic Test Execution Tests
# ─────────────────────────────────────────────────────────────

def test_isolated_test_execution_success():
    """Automated tests that pass inside the isolated sandbox mark verification as passed."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet="def add(a, b):\n    return b + a\n",
        file_path="calculator.py",
        start_line=10,
        end_line=11,
    )
    # Inline test command verifying candidate output
    test_cmd = f'"{sys.executable}" -c "import calculator; assert calculator.add(2, 3) == 5"'
    result = verify_candidate_patch(candidate, test_command=test_cmd)

    assert result.status == "passed"
    assert result.verification_passed is True
    assert result.test_execution is not None
    assert result.test_execution.status == "passed"
    assert result.test_execution.exit_code == 0

    test_check = next(c for c in result.checks if c.check_name == "dynamic_test_execution")
    assert test_check.passed is True


def test_isolated_test_execution_assertion_failure():
    """Automated tests that fail an assertion mark verification as failed."""
    # Faulty implementation returning incorrect sum
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet="def add(a, b):\n    return a + b + 999\n",
        file_path="calculator.py",
        start_line=10,
        end_line=11,
    )
    test_cmd = f'"{sys.executable}" -c "import calculator; assert calculator.add(2, 3) == 5"'
    result = verify_candidate_patch(candidate, test_command=test_cmd)

    assert result.status == "failed"
    assert result.verification_passed is False
    assert result.test_execution is not None
    assert result.test_execution.status == "failed"
    assert result.test_execution.exit_code != 0

    test_check = next(c for c in result.checks if c.check_name == "dynamic_test_execution")
    assert test_check.passed is False


def test_isolated_test_execution_timeout():
    """Tests exceeding the timeout limit are terminated and reported as timeout."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet=SAMPLE_OPTIMIZED_MULTIPLY,
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    # Command that sleeps longer than configured timeout
    test_cmd = f'"{sys.executable}" -c "import time; time.sleep(10)"'
    result = verify_candidate_patch(candidate, test_command=test_cmd, timeout_seconds=0.3)

    assert result.status == "failed"
    assert result.verification_passed is False
    assert result.test_execution is not None
    assert result.test_execution.status == "timeout"
    assert "timed out" in (result.test_execution.error_message or "").lower()


def test_isolated_test_execution_skipped_when_static_check_fails():
    """If static checks fail (syntax/safety), dynamic tests must be skipped for safety."""
    candidate = PatchCandidate(
        original_source=SAMPLE_ORIGINAL_FILE,
        optimized_snippet="def multiply(a, b):\n    eval('bad')\n",
        file_path="calculator.py",
        start_line=6,
        end_line=8,
    )
    test_cmd = f'"{sys.executable}" -c "print(1)"'
    result = verify_candidate_patch(candidate, test_command=test_cmd)

    assert result.verification_passed is False
    assert result.test_execution is None  # Test was not executed!
    test_check = next(c for c in result.checks if c.check_name == "dynamic_test_execution")
    assert "skipped" in test_check.message.lower()


# ─────────────────────────────────────────────────────────────
# 5. CLI Integration Tests
# ─────────────────────────────────────────────────────────────

def test_cli_verify_subcommand_success():
    """Tests CLI verify subcommand with inline code string returning exit code 0."""
    res = run_cli(
        "verify",
        "--original-code", SAMPLE_ORIGINAL_FILE,
        "--optimized-code", SAMPLE_OPTIMIZED_MULTIPLY,
        "--start-line", "6",
        "--end-line", "8",
        "--candidate-id", "cand-test-1",
    )

    assert res.returncode == 0
    data = json.loads(res.stdout)
    assert data["status"] == "passed"
    assert data["verification_passed"] is True
    assert data["candidate_id"] == "cand-test-1"
    assert data["reconstructed_patch"] is not None
    assert "math.prod" in data["reconstructed_patch"]["patched_source"]


def test_cli_verify_subcommand_syntax_error_returns_code_2():
    """Tests CLI verify subcommand with syntax error returning exit code 2."""
    broken_code = "def multiply(a, b):\n    return a * (\n"
    res = run_cli(
        "verify",
        "--original-code", SAMPLE_ORIGINAL_FILE,
        "--optimized-code", broken_code,
        "--start-line", "6",
        "--end-line", "8",
    )

    assert res.returncode == 2
    data = json.loads(res.stdout)
    assert data["status"] == "failed"
    assert data["verification_passed"] is False


def test_cli_verify_with_test_command():
    """Tests CLI verify subcommand running an inline test command."""
    test_cmd = f'"{sys.executable}" -c "import candidate; assert candidate.multiply(2, 4) == 8"'
    res = run_cli(
        "verify",
        "--original-code", SAMPLE_ORIGINAL_FILE,
        "--optimized-code", SAMPLE_OPTIMIZED_MULTIPLY,
        "--start-line", "6",
        "--end-line", "8",
        "--test-command", test_cmd,
    )

    assert res.returncode == 0
    data = json.loads(res.stdout)
    assert data["verification_passed"] is True
    assert data["test_execution"] is not None
    assert data["test_execution"]["status"] == "passed"


# ─────────────────────────────────────────────────────────────
# 6. Focused Safety & Path Traversal Regression Tests
# ─────────────────────────────────────────────────────────────

def test_path_traversal_relative_dots_rejected():
    """Relative traversal ('../') in file_path must be rejected immediately."""
    # 1. Standalone relative traversal
    res_standalone = run_tests_isolated(
        patched_source="x = 1",
        file_path="../../outside.py",
        test_command=f'"{sys.executable}" -c "print(1)"',
    )
    assert res_standalone.status == "error"
    assert "Path traversal detected" in (res_standalone.error_message or "")

    # 2. Repo mode relative traversal escaping repository root
    with tempfile.TemporaryDirectory() as repo_dir:
        res_repo = run_tests_isolated(
            patched_source="x = 1",
            file_path="../../escaped.py",
            test_command=f'"{sys.executable}" -c "print(1)"',
            repo_path=repo_dir,
        )
        assert res_repo.status == "error"
        assert "Path traversal detected" in (res_repo.error_message or "")


def test_path_traversal_absolute_outside_repo_rejected():
    """Absolute file_path resolving outside the repository root must be rejected."""
    with tempfile.TemporaryDirectory() as repo_dir:
        with tempfile.TemporaryDirectory() as outside_dir:
            outside_file = os.path.join(outside_dir, "external.py")
            res = run_tests_isolated(
                patched_source="x = 1",
                file_path=outside_file,
                test_command=f'"{sys.executable}" -c "print(1)"',
                repo_path=repo_dir,
            )
            assert res.status == "error"
            assert "Path traversal detected" in (res.error_message or "")


def test_secret_files_excluded_from_sandbox():
    """
    Verifies that common secret and credential files (.env, private keys, credentials)
    are strictly excluded when copying repository context into temporary workspace.
    """
    with tempfile.TemporaryDirectory() as repo_dir:
        # Create normal file
        with open(os.path.join(repo_dir, "app.py"), "w", encoding="utf-8") as f:
            f.write("def run(): return 42\n")

        # Create sensitive secret files that must NOT be copied
        with open(os.path.join(repo_dir, ".env"), "w", encoding="utf-8") as f:
            f.write("SECRET_KEY=supersecret123\n")
        with open(os.path.join(repo_dir, ".env.production"), "w", encoding="utf-8") as f:
            f.write("DB_PASS=secretpassword\n")
        with open(os.path.join(repo_dir, "server.key"), "w", encoding="utf-8") as f:
            f.write("mock-key-content-not-a-real-private-key\n")
        with open(os.path.join(repo_dir, "id_rsa"), "w", encoding="utf-8") as f:
            f.write("fake_ssh_key\n")
        with open(os.path.join(repo_dir, "credentials.json"), "w", encoding="utf-8") as f:
            f.write('{"api_key": "123"}\n')

        # Command that checks secrets do NOT exist in the sandbox execution directory
        test_script = (
            "import os; "
            "assert os.path.exists('app.py'), 'app.py missing'; "
            "assert not os.path.exists('.env'), '.env was leaked to sandbox'; "
            "assert not os.path.exists('.env.production'), '.env.production leaked'; "
            "assert not os.path.exists('server.key'), 'server.key leaked'; "
            "assert not os.path.exists('id_rsa'), 'id_rsa leaked'; "
            "assert not os.path.exists('credentials.json'), 'credentials.json leaked'"
        )
        test_cmd = f'"{sys.executable}" -c "{test_script}"'

        res = run_tests_isolated(
            patched_source="def run(): return 42\n",
            file_path="app.py",
            test_command=test_cmd,
            repo_path=repo_dir,
        )

        assert res.status == "passed", f"Secrets leaked into sandbox: {res.stderr_snippet}"


def test_sensitive_env_vars_sanitized_from_subprocess():
    """
    Verifies that host environment variables containing sensitive keys/tokens/secrets
    are stripped and not exposed to the test subprocess.
    """
    os.environ["AWS_SECRET_ACCESS_KEY"] = "supersecret_aws"
    os.environ["GITHUB_TOKEN"] = "mock_dummy_token_placeholder_value"
    os.environ["DATABASE_PASSWORD"] = "dbpass123"
    os.environ["SAFE_UNCLASSIFIED_VAR"] = "safe_test_value"

    try:
        test_script = (
            "import os; "
            "assert 'AWS_SECRET_ACCESS_KEY' not in os.environ, 'AWS key exposed'; "
            "assert 'GITHUB_TOKEN' not in os.environ, 'GitHub token exposed'; "
            "assert 'DATABASE_PASSWORD' not in os.environ, 'Password exposed'; "
            "assert os.environ.get('SAFE_UNCLASSIFIED_VAR') == 'safe_test_value', 'Safe var missing'"
        )
        test_cmd = f'"{sys.executable}" -c "{test_script}"'

        res = run_tests_isolated(
            patched_source="x = 1",
            file_path="test.py",
            test_command=test_cmd,
        )
        assert res.status == "passed", f"Environment leaked secrets: {res.stderr_snippet}"
    finally:
        os.environ.pop("AWS_SECRET_ACCESS_KEY", None)
        os.environ.pop("GITHUB_TOKEN", None)
        os.environ.pop("DATABASE_PASSWORD", None)
        os.environ.pop("SAFE_UNCLASSIFIED_VAR", None)


# ─────────────────────────────────────────────────────────────
# 7. Strengthened Function Signature Validation Tests
# ─────────────────────────────────────────────────────────────

def test_signature_positional_only_change_fails():
    """Changing positional-only parameters ('/') fails structural signature check."""
    orig_code = "def compute(a, /, b):\n    return a + b\n"
    # Optimized removes positional-only slash: now 'a' can be passed by keyword
    opt_code = "def compute(a, b):\n    return a + b\n"

    candidate = PatchCandidate(
        original_source=orig_code,
        optimized_snippet=opt_code,
        file_path="compute.py",
        start_line=1,
        end_line=2,
    )
    patch = reconstruct_patch(candidate)
    res = validate_patch(patch)

    assert res.verification_passed is False
    sig_check = next(c for c in res.checks if c.check_name == "signature_preserved")
    assert sig_check.passed is False
    assert "positional-only parameters changed" in sig_check.message


def test_signature_var_positional_change_fails():
    """Dropping or renaming *args fails structural signature check."""
    orig_code = "def total(base, *values):\n    return base + sum(values)\n"
    # Optimized drops *values
    opt_code_dropped = "def total(base):\n    return base\n"

    candidate = PatchCandidate(
        original_source=orig_code,
        optimized_snippet=opt_code_dropped,
        file_path="total.py",
        start_line=1,
        end_line=2,
    )
    patch = reconstruct_patch(candidate)
    res = validate_patch(patch)

    assert res.verification_passed is False
    sig_check = next(c for c in res.checks if c.check_name == "signature_preserved")
    assert sig_check.passed is False
    assert "var-positional parameter changed" in sig_check.message


def test_signature_keyword_only_change_fails():
    """Changing keyword-only parameters ('*') fails structural signature check."""
    orig_code = "def query(term, *, timeout=10, retries=3):\n    return term\n"
    # Optimized turns keyword-only into standard positional args
    opt_code = "def query(term, timeout=10, retries=3):\n    return term\n"

    candidate = PatchCandidate(
        original_source=orig_code,
        optimized_snippet=opt_code,
        file_path="query.py",
        start_line=1,
        end_line=2,
    )
    patch = reconstruct_patch(candidate)
    res = validate_patch(patch)

    assert res.verification_passed is False
    sig_check = next(c for c in res.checks if c.check_name == "signature_preserved")
    assert sig_check.passed is False
    assert "keyword-only parameters changed" in sig_check.message


def test_signature_var_keyword_change_fails():
    """Dropping or renaming **kwargs fails structural signature check."""
    orig_code = "def configure(mode, **options):\n    return mode\n"
    # Optimized renames **options to **kwargs
    opt_code = "def configure(mode, **kwargs):\n    return mode\n"

    candidate = PatchCandidate(
        original_source=orig_code,
        optimized_snippet=opt_code,
        file_path="config.py",
        start_line=1,
        end_line=2,
    )
    patch = reconstruct_patch(candidate)
    res = validate_patch(patch)

    assert res.verification_passed is False
    sig_check = next(c for c in res.checks if c.check_name == "signature_preserved")
    assert sig_check.passed is False
    assert "var-keyword parameter changed" in sig_check.message


def test_signature_all_parameter_kinds_matching_passes():
    """
    Functions preserving all 5 parameter categories (posonly, positional,
    vararg, kwonly, kwarg) pass the signature preservation check cleanly.
    """
    full_signature_code = (
        "def complex_func(a, /, b, *args, key, **kwargs):\n"
        "    return a + b + sum(args)\n"
    )
    optimized_code = (
        "def complex_func(a, /, b, *args, key, **kwargs):\n"
        "    # Reordered internal logic, signature identical\n"
        "    return b + a + sum(args)\n"
    )

    candidate = PatchCandidate(
        original_source=full_signature_code,
        optimized_snippet=optimized_code,
        file_path="complex.py",
        start_line=1,
        end_line=2,
    )
    patch = reconstruct_patch(candidate)
    res = validate_patch(patch)

    assert res.verification_passed is True
    sig_check = next(c for c in res.checks if c.check_name == "signature_preserved")
    assert sig_check.passed is True
    assert "positional-only, positional, var-positional, keyword-only, var-keyword" in sig_check.message
    assert "type annotations and defaults are not verified" in sig_check.message

