"""
Tests for generation cheap guard validators (generation/validators.py).

Verifies one test per failure mode:
1. INVALID_JSON
2. SCHEMA_VIOLATION
3. EMPTY_REPLACEMENT
4. INVALID_TARGET_RANGE
5. SYNTAX_ERROR
6. DISALLOWED_NEW_IMPORT
7. FORBIDDEN_EXEC
8. FORBIDDEN_EVAL
9. FORBIDDEN_COMPILE
10. FORBIDDEN_DUNDER_IMPORT
11. FORBIDDEN_OS_SYSTEM
12. FORBIDDEN_SUBPROCESS
13. FORBIDDEN_SOCKET
14. FORBIDDEN_NETWORK
15. FORBIDDEN_OPEN_WRITE
16. DIFF_OUTSIDE_RANGE
Plus positive passes for clean candidates, read-only open, existing imports, and fenced JSON.
"""
from __future__ import annotations

import textwrap
import pytest

from generation.validators import (
    ValidationReasonCode,
    validate_ast_denylist,
    validate_candidate_guards,
    validate_diff_range,
    validate_json_schema,
    validate_replacement_and_range,
    validate_syntax,
)


# ---------------------------------------------------------------------------
# Guard 1: JSON and Schema Validation
# ---------------------------------------------------------------------------

class TestJsonSchemaGuard:
    def test_failure_mode_invalid_json(self):
        """Failure mode 1: Malformed JSON string returns INVALID_JSON."""
        raw = "{'bad_quotes': True, unquoted: 123"
        res = validate_json_schema(raw)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.INVALID_JSON
        assert "Malformed JSON" in res.message

    def test_failure_mode_schema_violation_missing_key(self):
        """Failure mode 2a: Missing required schema key returns SCHEMA_VIOLATION."""
        raw = '{"optimized_code": "def f(): pass"}'  # missing explanation
        res = validate_json_schema(raw)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.SCHEMA_VIOLATION
        assert "explanation" in res.message

    def test_failure_mode_schema_violation_wrong_type(self):
        """Failure mode 2b: Wrong field type returns SCHEMA_VIOLATION."""
        raw = '{"optimized_code": 12345, "explanation": "Valid text"}'
        res = validate_json_schema(raw)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.SCHEMA_VIOLATION
        assert "must be of type str" in res.message

    def test_failure_mode_schema_violation_not_an_object(self):
        """Failure mode 2c: JSON array instead of object returns SCHEMA_VIOLATION."""
        raw = '["optimized_code", "explanation"]'
        res = validate_json_schema(raw)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.SCHEMA_VIOLATION
        assert "Expected top-level JSON object" in res.message

    def test_success_clean_json(self):
        raw = '{"optimized_code": "def f(): return 1", "explanation": "Replaced loop"}'
        res = validate_json_schema(raw)
        assert res.is_valid
        assert res.reason_code is None

    def test_success_fenced_markdown_json(self):
        raw = textwrap.dedent("""\
            ```json
            {
                "optimized_code": "def f(): return True",
                "explanation": "Extracted set lookup"
            }
            ```
        """)
        res = validate_json_schema(raw)
        assert res.is_valid


# ---------------------------------------------------------------------------
# Guard 2: Non-empty replacement and target range
# ---------------------------------------------------------------------------

class TestReplacementAndRangeGuard:
    def test_failure_mode_empty_replacement(self):
        """Failure mode 3: Empty or whitespace replacement returns EMPTY_REPLACEMENT."""
        res = validate_replacement_and_range("   \n\t  ", 5, 8)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.EMPTY_REPLACEMENT

    def test_failure_mode_invalid_target_range_zero_start(self):
        """Failure mode 4a: Start line < 1 returns INVALID_TARGET_RANGE."""
        res = validate_replacement_and_range("x = 1", 0, 5)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.INVALID_TARGET_RANGE

    def test_failure_mode_invalid_target_range_inverted(self):
        """Failure mode 4b: end_line < start_line returns INVALID_TARGET_RANGE."""
        res = validate_replacement_and_range("x = 1", 10, 8)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.INVALID_TARGET_RANGE

    def test_success_valid_replacement_and_range(self):
        res = validate_replacement_and_range("y = x + 1", 3, 5)
        assert res.is_valid


# ---------------------------------------------------------------------------
# Guard 3: Syntax Validation (ast.parse)
# ---------------------------------------------------------------------------

class TestSyntaxGuard:
    def test_failure_mode_syntax_error(self):
        """Failure mode 5: Patched source with syntax error returns SYNTAX_ERROR."""
        bad_source = "def broken(\n    return 42\n"
        res = validate_syntax(bad_source)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.SYNTAX_ERROR
        assert "Syntax error in patched file" in res.message
        assert res.details.get("lineno") is not None

    def test_success_clean_syntax(self):
        good_source = "def valid():\n    return 42\n"
        res = validate_syntax(good_source)
        assert res.is_valid


# ---------------------------------------------------------------------------
# Guard 4: AST Denylist
# ---------------------------------------------------------------------------

class TestAstDenylistGuard:
    def test_failure_mode_disallowed_new_import(self):
        """Failure mode 6: Introducing new imports not in original returns DISALLOWED_NEW_IMPORT."""
        orig = "def f(items):\n    return [x for x in items]\n"
        patched = "import shutil\ndef f(items):\n    return [x for x in items]\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.DISALLOWED_NEW_IMPORT
        assert "shutil" in res.message

    def test_failure_mode_forbidden_exec(self):
        """Failure mode 7: exec() call returns FORBIDDEN_EXEC."""
        patched = "def f(items):\n    exec('result = []')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_EXEC

    def test_failure_mode_forbidden_eval(self):
        """Failure mode 8: eval() call returns FORBIDDEN_EVAL."""
        patched = "def f(items):\n    return eval('items')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_EVAL

    def test_failure_mode_forbidden_compile(self):
        """Failure mode 9: compile() call returns FORBIDDEN_COMPILE."""
        patched = "def f(items):\n    code = compile('1 + 1', '<string>', 'eval')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_COMPILE

    def test_failure_mode_forbidden_dunder_import(self):
        """Failure mode 10: __import__() call returns FORBIDDEN_DUNDER_IMPORT."""
        patched = "def f(items):\n    mod = __import__('os')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_DUNDER_IMPORT

    def test_failure_mode_forbidden_os_system(self):
        """Failure mode 11: os.system() call returns FORBIDDEN_OS_SYSTEM."""
        orig = "import os\n"
        patched = "import os\ndef f():\n    os.system('echo dangerous')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_OS_SYSTEM

    def test_failure_mode_forbidden_subprocess(self):
        """Failure mode 12: subprocess usage returns FORBIDDEN_SUBPROCESS."""
        orig = "import subprocess\n"
        patched = "import subprocess\ndef f():\n    subprocess.run(['ls'])\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_SUBPROCESS

    def test_failure_mode_forbidden_socket(self):
        """Failure mode 13: socket usage returns FORBIDDEN_SOCKET."""
        orig = "import socket\n"
        patched = "import socket\ndef f():\n    s = socket.socket()\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_SOCKET

    def test_failure_mode_forbidden_network(self):
        """Failure mode 14: requests/urllib/http call returns FORBIDDEN_NETWORK."""
        orig = "import requests\n"
        patched = "import requests\ndef f():\n    requests.get('https://example.com')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_NETWORK

    def test_failure_mode_forbidden_open_write_positional(self):
        """Failure mode 15a: open() with positional write mode returns FORBIDDEN_OPEN_WRITE."""
        patched = "def f():\n    with open('log.txt', 'w') as f:\n        f.write('hi')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_OPEN_WRITE
        assert "'w'" in res.message

    def test_failure_mode_forbidden_open_append_keyword(self):
        """Failure mode 15b: open() with keyword mode='a+' returns FORBIDDEN_OPEN_WRITE."""
        patched = "def f():\n    f = open('data.bin', mode='a+b')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_OPEN_WRITE

    def test_success_open_read_allowed(self):
        """Read-only open is allowed."""
        patched = "def f():\n    with open('data.txt', 'r') as f:\n        return f.read()\n"
        res = validate_ast_denylist(patched)
        assert res.is_valid

    def test_success_preexisting_imports_allowed(self):
        """Imports present in original source are allowed in patched source."""
        orig = "import math\nimport json\ndef f(x): return x"
        patched = "import math\nimport json\ndef f(x): return math.sqrt(x)"
        res = validate_ast_denylist(patched, orig)
        assert res.is_valid


# ---------------------------------------------------------------------------
# Guard 5: Diff Range Validation
# ---------------------------------------------------------------------------

class TestDiffRangeGuard:
    def test_failure_mode_diff_outside_range_before(self):
        """Failure mode 16a: Modification before target range returns DIFF_OUTSIDE_RANGE."""
        orig = textwrap.dedent("""\
            # Line 1: Header
            x = 10
            y = 20
            target_var = [1, 2, 3]
            for item in items:
                pass
            z = 99
        """)
        # target_var is at line 4 (range 4 to 4)
        # But line 1 was modified outside range:
        patched = textwrap.dedent("""\
            # Line 1: Header MODIFIED
            x = 10
            y = 20
            target_var_set = set(target_var)
            for item in items:
                pass
            z = 99
        """)
        res = validate_diff_range(orig, patched, start_line=4, end_line=4)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.DIFF_OUTSIDE_RANGE
        assert "before target range at line 1" in res.message

    def test_failure_mode_diff_outside_range_after(self):
        """Failure mode 16b: Modification after target range returns DIFF_OUTSIDE_RANGE."""
        orig = textwrap.dedent("""\
            x = 10
            target_var = [1, 2, 3]
            z = 99
        """)
        # target is line 2 to 2
        # But line 3 was modified outside range:
        patched = textwrap.dedent("""\
            x = 10
            target_var_set = set(target_var)
            z = 1000000
        """)
        res = validate_diff_range(orig, patched, start_line=2, end_line=2)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.DIFF_OUTSIDE_RANGE
        assert "after target range" in res.message

    def test_success_diff_only_within_range(self):
        orig = textwrap.dedent("""\
            header = 'top'
            old_code = [1, 2]
            footer = 'bottom'
        """)
        # Replace line 2 with 2 lines
        patched = textwrap.dedent("""\
            header = 'top'
            new_code_1 = 1
            new_code_2 = 2
            footer = 'bottom'
        """)
        res = validate_diff_range(orig, patched, start_line=2, end_line=2)
        assert res.is_valid


# ---------------------------------------------------------------------------
# Composite Candidate Guard Runner
# ---------------------------------------------------------------------------

class TestCompositeCandidateGuards:
    def test_all_guards_pass_on_clean_candidate(self):
        orig = textwrap.dedent("""\
            def check(items):
                allowed = [1, 2, 3]
                for item in items:
                    if item in allowed:
                        print(item)
        """)
        # Range 3 to 4 replaced:
        patched = textwrap.dedent("""\
            def check(items):
                allowed = [1, 2, 3]
                allowed_set = set(allowed)
                for item in items:
                    if item in allowed_set:
                        print(item)
        """)
        raw_json = {
            "optimized_code": patched,
            "explanation": "Converted list membership to set lookup for PY-MEM-001.",
        }
        res = validate_candidate_guards(
            raw_payload=raw_json,
            replacement="    allowed_set = set(allowed)\n    for item in items:\n        if item in allowed_set:\n            print(item)",
            original_source=orig,
            patched_source=patched,
            start_line=3,
            end_line=5,
        )
        assert res.is_valid
        assert res.reason_code is None

    def test_composite_early_exit_on_first_failure(self):
        """Composite runner stops at the first failure (Guard 1 JSON)."""
        res = validate_candidate_guards(
            raw_payload="INVALID JSON STRING {",
            replacement="x = 1",
            original_source="x = 0",
            patched_source="x = 1",
            start_line=1,
            end_line=1,
        )
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.INVALID_JSON


# ---------------------------------------------------------------------------
# Adversarial AST Denylist Test Cases
# ---------------------------------------------------------------------------

class TestAdversarialAstDenylist:
    def test_aliased_import_os_operating_system(self):
        """Aliased import: 'import os as operating_system; operating_system.system()' detected."""
        orig = "import os\n"
        patched = "import os as operating_system\ndef f():\n    operating_system.system('calc')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_OS_SYSTEM
        assert "operating_system" in str(res.details) or "os.system" in res.message

    def test_aliased_function_from_import_os_system(self):
        """Aliased function import: 'from os import system as sys_call; sys_call()' detected."""
        orig = "import os\n"
        patched = "from os import system as sys_call\ndef f():\n    sys_call('calc')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_OS_SYSTEM
        assert "sys_call" in res.message

    def test_aliased_dangerous_builtin_variable(self):
        """Variable aliasing dangerous function: 'my_exec = exec' detected."""
        patched = "def f():\n    my_exec = exec\n    my_exec('print(1)')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_EXEC
        assert "Forbidden aliasing of exec()" in res.message

    def test_aliased_eval_variable(self):
        """Variable aliasing eval: 'my_eval = eval' detected."""
        patched = "def f():\n    my_eval = eval\n    return my_eval('2 + 2')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_EVAL
        assert "Forbidden aliasing of eval()" in res.message

    def test_qualified_builtins_exec(self):
        """Qualified call: 'builtins.exec()' detected."""
        orig = "import builtins\n"
        patched = "import builtins\ndef f():\n    builtins.exec('print(1)')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_EXEC

    def test_qualified_builtins_eval(self):
        """Qualified call: '__builtins__.eval()' detected."""
        orig = "import __builtins__\n"
        patched = "import __builtins__\ndef f():\n    __builtins__.eval('1')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_EVAL

    def test_aliased_builtins_compile(self):
        """Aliased builtins module: 'import builtins as b; b.compile()' detected."""
        orig = "import builtins\n"
        patched = "import builtins as b\ndef f():\n    b.compile('x=1', '', 'exec')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_COMPILE

    def test_from_builtins_import_dunder_import(self):
        """From builtins import __import__ as imp detected."""
        orig = "import builtins\n"
        patched = "from builtins import __import__ as my_imp\ndef f():\n    my_imp('os')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_DUNDER_IMPORT

    def test_aliased_subprocess_proc_call(self):
        """Aliased subprocess import: 'from subprocess import Popen as proc; proc()' detected."""
        orig = "import subprocess\n"
        patched = "from subprocess import Popen as proc\ndef f():\n    proc(['ls'])\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_SUBPROCESS

    def test_aliased_subprocess_attribute_pipe(self):
        """Aliased subprocess module: 'import subprocess as sp; sp.PIPE' detected."""
        orig = "import subprocess\n"
        patched = "import subprocess as sp\ndef f():\n    p = sp.PIPE\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_SUBPROCESS

    def test_aliased_socket_call(self):
        """Aliased socket function: 'from socket import socket as s_sock; s_sock()' detected."""
        orig = "import socket\n"
        patched = "from socket import socket as s_sock\ndef f():\n    s = s_sock()\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_SOCKET

    def test_aliased_socket_attribute_af_inet(self):
        """Aliased socket module attribute: 'import socket as sock; sock.AF_INET' detected."""
        orig = "import socket\n"
        patched = "import socket as sock\ndef f():\n    family = sock.AF_INET\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_SOCKET

    def test_aliased_network_requests_get(self):
        """Aliased requests call: 'from requests import get as req_get; req_get()' detected."""
        orig = "import requests\n"
        patched = "from requests import get as req_get\ndef f():\n    req_get('https://example.com')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_NETWORK

    def test_aliased_network_urllib_request(self):
        """Aliased urllib call: 'from urllib.request import urlopen as u_open; u_open()' detected."""
        orig = "import urllib\n"
        patched = "from urllib.request import urlopen as u_open\ndef f():\n    u_open('https://example.com')\n"
        res = validate_ast_denylist(patched, orig)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_NETWORK

    def test_dynamic_write_mode_binop_concatenation(self):
        """Dynamic write mode using binary op: open('file', 'w' + 'b') detected."""
        patched = "def f():\n    open('dump.bin', 'w' + 'b')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_OPEN_WRITE

    def test_dynamic_write_mode_variable_rejected(self):
        """Dynamic open mode variable: open('file', mode) rejected as unproven."""
        patched = "def f(mode):\n    open('dump.bin', mode)\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_OPEN_WRITE
        assert "dynamic mode expression" in res.message

    def test_shadowed_exec_call_rejected_conservatively(self):
        """Shadowed exec function call is conservatively rejected by cheap static guard."""
        patched = "def exec(cmd):\n    return cmd.strip()\ndef f():\n    exec('safe')\n"
        res = validate_ast_denylist(patched)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.FORBIDDEN_EXEC


# ---------------------------------------------------------------------------
# Adversarial Diff Range Test Cases
# ---------------------------------------------------------------------------

class TestAdversarialDiffRange:
    def test_insertion_before_target_range(self):
        """Line inserted before target range returns DIFF_OUTSIDE_RANGE."""
        orig = "x = 1\ny = 2\nz = 3\n"
        # Target range is line 2 (y = 2). Someone inserts a comment before line 1:
        patched = "# Injected header\nx = 1\ny = 20\nz = 3\n"
        res = validate_diff_range(orig, patched, start_line=2, end_line=2)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.DIFF_OUTSIDE_RANGE
        assert "before target range at line 1" in res.message

    def test_deletion_before_target_range(self):
        """Line deleted before target range returns DIFF_OUTSIDE_RANGE."""
        orig = "header_1 = 1\nheader_2 = 2\ntarget = 3\nfooter = 4\n"
        # Target range is line 3. header_1 deleted:
        patched = "header_2 = 2\ntarget = 30\nfooter = 4\n"
        res = validate_diff_range(orig, patched, start_line=3, end_line=3)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.DIFF_OUTSIDE_RANGE

    def test_multiple_changed_regions_before_and_after(self):
        """Multiple modifications before and after target range both detected."""
        orig = "a = 1\nb = 2\ntarget = 3\nc = 4\n"
        # Target is line 3. Lines 1 and 4 are also modified:
        patched = "a = 100\nb = 2\ntarget = 300\nc = 400\n"
        res = validate_diff_range(orig, patched, start_line=3, end_line=3)
        assert not res.is_valid
        assert res.reason_code == ValidationReasonCode.DIFF_OUTSIDE_RANGE

    def test_boundary_changes_inside_range_allowed(self):
        """Modifying exactly the boundary lines INSIDE target range is permitted."""
        orig = "header = 0\nstart_bound = 1\nmid = 2\nend_bound = 3\nfooter = 4\n"
        # Target range is lines 2 to 4. start_bound and end_bound changed:
        patched = "header = 0\nstart_bound = 10\nmid = 2\nend_bound = 30\nfooter = 4\n"
        res = validate_diff_range(orig, patched, start_line=2, end_line=4)
        assert res.is_valid

    def test_boundary_changes_outside_range_rejected(self):
        """Modifying line start_line-1 or end_line+1 immediately outside range is rejected."""
        orig = "header = 0\ntarget = 1\nfooter = 2\n"
        # Target range is line 2. Modify line 1 (start_line - 1):
        patched_pre = "header = 999\ntarget = 10\nfooter = 2\n"
        res_pre = validate_diff_range(orig, patched_pre, start_line=2, end_line=2)
        assert not res_pre.is_valid
        assert res_pre.reason_code == ValidationReasonCode.DIFF_OUTSIDE_RANGE

        # Modify line 3 (end_line + 1):
        patched_post = "header = 0\ntarget = 10\nfooter = 999\n"
        res_post = validate_diff_range(orig, patched_post, start_line=2, end_line=2)
        assert not res_post.is_valid
        assert res_post.reason_code == ValidationReasonCode.DIFF_OUTSIDE_RANGE

    def test_line_count_expansion_with_replacement_partition(self):
        """Patch expands line count; 3-way partition check verifies correct alignment."""
        orig = "def foo():\n    target = [1, 2]\n    return target\n"
        replacement = "    target = [1, 2]\n    target_set = set(target)\n    optimized = True"
        patched = (
            "def foo():\n"
            "    target = [1, 2]\n"
            "    target_set = set(target)\n"
            "    optimized = True\n"
            "    return target\n"
        )
        res = validate_diff_range(orig, patched, start_line=2, end_line=2, replacement=replacement)
        assert res.is_valid

    def test_line_count_contraction_with_replacement_partition(self):
        """Patch contracts line count; 3-way partition check verifies correct alignment."""
        orig = "def foo():\n    a = 1\n    b = 2\n    c = 3\n    return 0\n"
        # Replace lines 2-4 (3 lines) with 1 line:
        replacement = "    all_sum = 6"
        patched = "def foo():\n    all_sum = 6\n    return 0\n"
        res = validate_diff_range(orig, patched, start_line=2, end_line=4, replacement=replacement)
        assert res.is_valid

    def test_diff_range_bounds_validation(self):
        """Invalid start_line and end_line bounds return INVALID_TARGET_RANGE."""
        orig = "a = 1\nb = 2\n"
        patched = "a = 1\nb = 2\n"
        res_neg = validate_diff_range(orig, patched, start_line=-1, end_line=2)
        assert not res_neg.is_valid
        assert res_neg.reason_code == ValidationReasonCode.INVALID_TARGET_RANGE

        res_inv = validate_diff_range(orig, patched, start_line=5, end_line=3)
        assert not res_inv.is_valid
        assert res_inv.reason_code == ValidationReasonCode.INVALID_TARGET_RANGE

        res_oob = validate_diff_range(orig, patched, start_line=10, end_line=12)
        assert not res_oob.is_valid
        assert res_oob.reason_code == ValidationReasonCode.INVALID_TARGET_RANGE


# ---------------------------------------------------------------------------
# Pipeline Integration & Security Boundary Verification
# ---------------------------------------------------------------------------

class TestPipelineIntegrationAndSecurityBoundary:
    @pytest.mark.asyncio
    async def test_demo_provider_through_guards_to_verification_success(self):
        """
        Verify the complete sequence:
        Candidate generation -> cheap guards -> verification engine.
        Clean candidate passes all cheap guards and reaches Member 2 verification.
        """
        import asyncio
        from app.schemas.models import GenerateRequest
        from generation.providers.demo import DemoProvider
        # The repository root may not be on sys.path when this package's
        # tests are invoked from services/ai-ml.
        repo_root = str(__import__("pathlib").Path(__file__).resolve().parents[3])
        if repo_root not in __import__("sys").path:
            __import__("sys").path.insert(0, repo_root)
        from services.analysis.schemas import PatchCandidate
        from services.analysis.verification import verify_candidate_patch

        original_code = textwrap.dedent("""\
            def check_matches(queries, items):
                total = 0
                for q in queries:
                    if q in items:
                        total += 1
                return total
        """)

        # 1. Candidate generation
        request = GenerateRequest(
            opportunity_id="opp-test-101",
            original_code=original_code,
            language="python",
            pattern="PY-MEM-001",
        )
        provider = DemoProvider()
        response = await provider.generate(request)

        assert response.optimized_code != ""
        assert response.origin == "demo_template"
        assert response.provider == "demo"
        assert response.label == "Demo Candidate"

        # 2. Cheap Guards
        guard_res = validate_candidate_guards(
            original_source=original_code,
            patched_source=response.optimized_code,
            start_line=1,
            end_line=6,
        )
        assert guard_res.is_valid is True
        assert guard_res.reason_code is None

        # 3. Verification Engine (Member 2)
        patch_candidate = PatchCandidate(
            original_source=original_code,
            optimized_snippet=response.optimized_code.strip(),
            start_line=1,
            end_line=6,
            candidate_id=response.candidate_id,
            opportunity_id=response.opportunity_id,
        )
        v_result = verify_candidate_patch(patch_candidate)
        assert v_result.status == "passed"
        assert v_result.verification_passed is True

    def test_candidate_failing_cheap_guard_never_sent_to_verification(self):
        """
        Candidates failing cheap guards are halted immediately with their
        typed ValidationReasonCode and never forwarded to isolated test execution.
        """
        original_code = "def f(items):\n    return [x for x in items]\n"
        malicious_patch = (
            "import os\n"
            "def f(items):\n"
            "    os.system('malicious_command')\n"
            "    return [x for x in items]\n"
        )

        guard_res = validate_candidate_guards(
            original_source=original_code,
            patched_source=malicious_patch,
            start_line=1,
            end_line=2,
        )

        assert not guard_res.is_valid
        assert guard_res.reason_code == ValidationReasonCode.DISALLOWED_NEW_IMPORT

        # Simulation: Pipeline policy stops on guard_res.is_valid is False
        executed_in_sandbox = False
        if guard_res.is_valid:
            executed_in_sandbox = True  # Must never be reached

        assert executed_in_sandbox is False

