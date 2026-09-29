"""
Sandbox Verification Engine for Safe Code Validation
"""

import os
import shutil
import tempfile
import subprocess
from greencode.core.interfaces import VerificationEngine
from greencode.core.types import CandidatePatch, TestResult


class SandboxVerificationEngine(VerificationEngine):
    """Executes candidate code patches in isolated sandbox worktrees and validates tests."""

    def verify_candidate(
        self,
        repo_path: str,
        rel_filepath: str,
        original_code: str,
        candidate_patch: CandidatePatch,
        test_command: str = "pytest",
    ) -> TestResult:
        # Create isolated temporary directory sandbox
        with tempfile.TemporaryDirectory() as temp_dir:
            sandbox_repo = os.path.join(temp_dir, "sandbox_repo")
            # Copy whole repository into sandbox
            shutil.copytree(repo_path, sandbox_repo, ignore=shutil.ignore_patterns(".git", "__pycache__", "venv", ".venv"))

            target_file_path = os.path.join(sandbox_repo, rel_filepath)
            if not os.path.exists(target_file_path):
                return TestResult(
                    passed=False,
                    total_tests=0,
                    passed_tests=0,
                    failed_tests=1,
                    output=f"Target file {rel_filepath} not found in sandbox.",
                )

            # Apply candidate patch to target file in sandbox
            try:
                with open(target_file_path, "w", encoding="utf-8") as f:
                    f.write(candidate_patch.optimized_code)
            except Exception as e:
                return TestResult(
                    passed=False,
                    total_tests=0,
                    passed_tests=0,
                    failed_tests=1,
                    output=f"Failed to write patch: {str(e)}",
                )

            # Run build / test validation command inside sandbox
            try:
                env = os.environ.copy()
                env["PYTHONPATH"] = sandbox_repo + os.pathsep + env.get("PYTHONPATH", "")
                result = subprocess.run(
                    test_command,
                    shell=True,
                    cwd=sandbox_repo,
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=30,
                )

                passed = (result.returncode == 0)
                stdout = result.stdout + "\n" + result.stderr

                # Basic test count parse
                total = 1
                passed_cnt = 1 if passed else 0
                failed_cnt = 0 if passed else 1

                return TestResult(
                    passed=passed,
                    total_tests=total,
                    passed_tests=passed_cnt,
                    failed_tests=failed_cnt,
                    output=stdout.strip(),
                )

            except subprocess.TimeoutExpired:
                return TestResult(
                    passed=False,
                    total_tests=0,
                    passed_tests=0,
                    failed_tests=1,
                    output="Verification test command timed out after 30 seconds.",
                )
            except Exception as e:
                return TestResult(
                    passed=False,
                    total_tests=0,
                    passed_tests=0,
                    failed_tests=1,
                    output=f"Verification exception: {str(e)}",
                )
