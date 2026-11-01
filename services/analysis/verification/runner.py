"""
Isolated Test Execution Runner for GreenCode AI - Member 2 (Milestone 4).

Executes automated tests against candidate patches in an isolated temporary
environment with strict timeouts, streaming output limits, and process-tree cleanup.

SAFETY & ISOLATION NOTICE:
-------------------------
- A temporary working directory alone is NOT an operating-system-level security sandbox
  or container. Arbitrary code executed by the test command runs with the full
  operating-system permissions and privileges of the current user.
- If shell execution (shell=True) remains enabled to support compound test commands
  (e.g. pytest or virtualenv scripts), test commands MUST be trusted. The shell does NOT
  provide sandboxing or syscall isolation.
- To protect user credentials, sensitive files (.env, private keys, SSH keys, credentials.json)
  are strictly excluded when copying repository context into the temporary workspace.
- The execution environment is sanitized to avoid exposing sensitive environment variables
  (API keys, tokens, secrets) to the test subprocess.
- Canonical path resolution strictly enforces that patched files cannot escape the repository
  or temporary workspace boundaries (path traversal prevention).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Optional

from services.analysis.benchmarking.collector import (
    StreamLimitReader,
    terminate_process_tree,
)
from services.analysis.schemas import TestExecutionResult

# Common secret, private key, credential, and build files strictly excluded from temporary workspace
SECRET_AND_BUILD_IGNORE_PATTERNS = (
    # VCS & caches
    ".git",
    "__pycache__",
    ".pytest_cache",
    "venv",
    ".venv",
    "node_modules",
    "dist",
    "build",
    # Secret and credential files
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.crt",
    "*.pfx",
    "*.p12",
    "id_rsa",
    "id_rsa.*",
    "id_ed25519",
    "id_ed25519.*",
    "id_dsa",
    "id_dsa.*",
    "id_ecdsa",
    "id_ecdsa.*",
    "credentials.json",
    "client_secret*.json",
    "*.credentials",
    ".aws",
    ".ssh",
    ".gnupg",
)


def _sanitize_environment(sandbox_dir: str) -> dict[str, str]:
    """
    Builds a sanitized environment dictionary for test execution.
    Excludes sensitive environment variables (API keys, secrets, tokens, credentials, passwords)
    while preserving variables required for OS process execution and Python runtime.
    """
    sensitive_markers = (
        "KEY",
        "SECRET",
        "TOKEN",
        "PASSWORD",
        "PASSWD",
        "AUTH",
        "CREDENTIAL",
        "PRIVATE",
    )
    clean_env: dict[str, str] = {}
    for k, v in os.environ.items():
        k_upper = k.upper()
        if any(marker in k_upper for marker in sensitive_markers):
            continue
        clean_env[k] = v

    clean_env["PYTHONPATH"] = sandbox_dir + os.pathsep + clean_env.get("PYTHONPATH", "")
    return clean_env


def run_tests_isolated(
    patched_source: str,
    file_path: str,
    test_command: str,
    repo_path: Optional[str] = None,
    timeout_seconds: float = 30.0,
    max_output_bytes: int = 4096,
) -> TestExecutionResult:
    """
    Runs `test_command` against `patched_source` inside an isolated temporary directory.

    PATH TRAVERSAL PROTECTION:
    - Resolves repository root and destination file path using canonical absolute paths.
    - Guarantees destination remains strictly inside the temporary workspace.
    - Rejects paths containing '..' or absolute paths escaping the repository root.
    - Never writes patched code outside the temporary directory.

    ENVIRONMENT & PERMISSION SCOPE:
    - Execution runs with current OS user permissions (not an OS sandbox container).
    - Excludes secrets (.env, keys) from copied repository files.
    - Sanitizes environment variables to prevent leaking credentials.
    - Uses trusted test_command; shell=True does not isolate syscalls.
    """
    if not test_command or not test_command.strip():
        return TestExecutionResult(
            status="error",
            error_message="Test command cannot be empty.",
        )

    # 1. Reject path traversal in standalone file_path
    norm_file_path = os.path.normpath(file_path)
    if norm_file_path.startswith("..") or "/../" in norm_file_path.replace("\\", "/"):
        return TestExecutionResult(
            status="error",
            error_message=f"Path traversal detected: file_path '{file_path}' contains relative traversal segments ('..').",
        )

    timeout = max(0.1, float(timeout_seconds))

    with tempfile.TemporaryDirectory(prefix="greencode_verify_") as temp_dir:
        canonical_temp_dir = os.path.realpath(os.path.abspath(temp_dir))
        sandbox_dir = canonical_temp_dir

        if repo_path:
            abs_repo_input = os.path.abspath(repo_path)
            if not os.path.isdir(abs_repo_input):
                return TestExecutionResult(
                    status="error",
                    error_message=f"Repository path does not exist or is not a directory: '{repo_path}'.",
                )
            canonical_repo = os.path.realpath(abs_repo_input)

            # Canonicalize target file_path relative to repository
            if os.path.isabs(file_path):
                canonical_target = os.path.realpath(os.path.abspath(file_path))
            else:
                canonical_target = os.path.realpath(os.path.abspath(os.path.join(canonical_repo, file_path)))

            # Verify that canonical_target is strictly contained within canonical_repo
            try:
                common_repo = os.path.commonpath([canonical_repo, canonical_target])
            except ValueError:
                common_repo = ""

            if common_repo != canonical_repo or canonical_target == canonical_repo:
                return TestExecutionResult(
                    status="error",
                    error_message=(
                        f"Path traversal detected: file_path '{file_path}' resolves outside "
                        f"repository root '{repo_path}'."
                    ),
                )

            rel_to_repo = os.path.relpath(canonical_target, canonical_repo)
            if rel_to_repo.startswith("..") or os.path.isabs(rel_to_repo):
                return TestExecutionResult(
                    status="error",
                    error_message=(
                        f"Path traversal detected: relative path '{rel_to_repo}' escapes "
                        f"repository root."
                    ),
                )

            # Copy repository to sandbox excluding secrets, credentials, and build artifacts
            target_sandbox = os.path.join(canonical_temp_dir, "repo")
            ignore_func = shutil.ignore_patterns(*SECRET_AND_BUILD_IGNORE_PATTERNS)
            shutil.copytree(canonical_repo, target_sandbox, ignore=ignore_func)
            sandbox_dir = os.path.realpath(target_sandbox)

            # Construct and verify destination file path inside sandbox
            dest_file_path = os.path.realpath(os.path.abspath(os.path.join(sandbox_dir, rel_to_repo)))
            try:
                common_sandbox = os.path.commonpath([sandbox_dir, dest_file_path])
            except ValueError:
                common_sandbox = ""

            if common_sandbox != sandbox_dir:
                return TestExecutionResult(
                    status="error",
                    error_message=(
                        f"Destination file '{dest_file_path}' escapes sandbox directory '{sandbox_dir}'."
                    ),
                )

            os.makedirs(os.path.dirname(dest_file_path), exist_ok=True)
            with open(dest_file_path, "w", encoding="utf-8") as f:
                f.write(patched_source)

        else:
            # Standalone file execution
            file_name = os.path.basename(norm_file_path)
            if not file_name or file_name in (".", ".."):
                return TestExecutionResult(
                    status="error",
                    error_message=f"Invalid file_path for standalone verification: '{file_path}'.",
                )

            dest_file_path = os.path.realpath(os.path.abspath(os.path.join(sandbox_dir, file_name)))
            try:
                common_standalone = os.path.commonpath([sandbox_dir, dest_file_path])
            except ValueError:
                common_standalone = ""

            if common_standalone != sandbox_dir:
                return TestExecutionResult(
                    status="error",
                    error_message=f"Destination file '{dest_file_path}' escapes sandbox directory.",
                )

            with open(dest_file_path, "w", encoding="utf-8") as f:
                f.write(patched_source)

        # Sanitize environment (exclude sensitive credentials, tokens, secrets)
        env = _sanitize_environment(sandbox_dir)

        proc: Optional[subprocess.Popen[bytes]] = None
        output_limit_hit = False

        def on_output_limit() -> None:
            nonlocal output_limit_hit
            output_limit_hit = True
            if proc is not None:
                terminate_process_tree(proc.pid)

        t0 = time.perf_counter()
        try:
            # Note: shell=True executes via system shell and requires trusted test commands.
            # It runs with the user's OS permissions and does not provide kernel-level isolation.
            proc = subprocess.Popen(
                test_command,
                shell=True,
                cwd=sandbox_dir,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            stdout_reader = StreamLimitReader(
                proc.stdout,
                max_bytes=max_output_bytes,
                on_limit_exceeded=on_output_limit,
            )
            stderr_reader = StreamLimitReader(
                proc.stderr,
                max_bytes=max_output_bytes,
                on_limit_exceeded=on_output_limit,
            )
            stdout_reader.start()
            stderr_reader.start()

            poll_interval = 0.02
            timed_out = False

            while proc.poll() is None:
                if time.perf_counter() - t0 > timeout:
                    timed_out = True
                    terminate_process_tree(proc.pid)
                    break
                if output_limit_hit:
                    break
                time.sleep(poll_interval)

            stdout_reader.stop()
            stderr_reader.stop()
            stdout_reader.join(timeout=0.2)
            stderr_reader.join(timeout=0.2)

            duration = round(time.perf_counter() - t0, 4)
            stdout_text = stdout_reader.get_text()
            stderr_text = stderr_reader.get_text()

            if output_limit_hit:
                return TestExecutionResult(
                    status="output_limit_exceeded",
                    exit_code=proc.returncode,
                    stdout_snippet=stdout_text,
                    stderr_snippet=stderr_text,
                    duration_seconds=duration,
                    error_message=f"Test process output exceeded limit of {max_output_bytes} bytes.",
                )

            if timed_out:
                return TestExecutionResult(
                    status="timeout",
                    exit_code=None,
                    stdout_snippet=stdout_text,
                    stderr_snippet=stderr_text,
                    duration_seconds=duration,
                    error_message=f"Test command timed out after {timeout} seconds.",
                )

            passed = (proc.returncode == 0)
            return TestExecutionResult(
                status="passed" if passed else "failed",
                exit_code=proc.returncode,
                stdout_snippet=stdout_text,
                stderr_snippet=stderr_text,
                duration_seconds=duration,
                error_message=None if passed else (stderr_text or f"Command exited with code {proc.returncode}"),
            )

        except Exception as e:
            if proc is not None:
                terminate_process_tree(proc.pid)
            duration = round(time.perf_counter() - t0, 4)
            return TestExecutionResult(
                status="error",
                exit_code=proc.returncode if proc else None,
                duration_seconds=duration,
                error_message=f"Test execution exception: {e}",
            )
