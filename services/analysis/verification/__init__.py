"""
Verification Engine for GreenCode AI - Member 2 (Milestone 4).

Candidate Verification, Safety & Patch Validation module providing:
- Safe line-level patch reconstruction from function-level LLM snippets.
- Static syntax, structural, and security hazard validation.
- Optional dynamic test execution inside isolated temporary environments.
- Direct output compatibility with Member 1's /rank Gate 2 ('verification_passed')
  and Member 3's UI diff viewer.
"""
from __future__ import annotations

from typing import Optional

from services.analysis.schemas import (
    PatchCandidate,
    ReconstructedPatch,
    VerificationCheck,
    VerificationResult,
)
from services.analysis.verification.patch_builder import reconstruct_patch
from services.analysis.verification.runner import run_tests_isolated
from services.analysis.verification.validator import (
    STATIC_VERIFICATION_LIMITATIONS,
    validate_patch,
)


def verify_candidate_patch(
    candidate: PatchCandidate,
    test_command: Optional[str] = None,
    repo_path: Optional[str] = None,
    timeout_seconds: float = 30.0,
    max_output_bytes: int = 4096,
) -> VerificationResult:
    """
    High-level orchestrator for verifying an optimization candidate patch:
    1. Reconstructs full patched source by splicing the snippet at the specified line coordinates.
    2. Runs multi-stage static validation (syntax, structural, security).
    3. If static checks pass and test_command is provided, runs tests in an isolated sandbox.
    4. Produces a unified VerificationResult with verification_passed flag.
    """
    # 1. Patch Reconstruction
    try:
        reconstructed = reconstruct_patch(candidate)
    except ValueError as e:
        return VerificationResult(
            status="failed",
            verification_passed=False,
            checks=[
                VerificationCheck(
                    check_name="patch_reconstruction",
                    passed=False,
                    message=f"Patch reconstruction failed: {e}",
                    severity="error",
                )
            ],
            reconstructed_patch=None,
            test_execution=None,
            limitations=list(STATIC_VERIFICATION_LIMITATIONS),
            candidate_id=candidate.candidate_id,
            opportunity_id=candidate.opportunity_id,
        )

    # 2. Static Validation
    result = validate_patch(
        reconstructed_patch=reconstructed,
        candidate_id=candidate.candidate_id,
        opportunity_id=candidate.opportunity_id,
    )

    # 3. Dynamic Test Execution (optional, executed only if static checks pass)
    if test_command and test_command.strip():
        if result.verification_passed:
            test_res = run_tests_isolated(
                patched_source=reconstructed.patched_source,
                file_path=candidate.file_path,
                test_command=test_command,
                repo_path=repo_path,
                timeout_seconds=timeout_seconds,
                max_output_bytes=max_output_bytes,
            )
            result.test_execution = test_res

            test_passed = (test_res.status == "passed")
            result.checks.append(
                VerificationCheck(
                    check_name="dynamic_test_execution",
                    passed=test_passed,
                    message=(
                        f"Isolated test execution {test_res.status} in {test_res.duration_seconds}s"
                        + (f": {test_res.error_message}" if test_res.error_message else ".")
                    ),
                    severity="error",
                )
            )

            if not test_passed:
                result.verification_passed = False
                result.status = "failed"
        else:
            result.checks.append(
                VerificationCheck(
                    check_name="dynamic_test_execution",
                    passed=False,
                    message="Dynamic test execution skipped because preceding static checks failed.",
                    severity="info",
                )
            )

    return result


__all__ = [
    "reconstruct_patch",
    "validate_patch",
    "run_tests_isolated",
    "verify_candidate_patch",
    "STATIC_VERIFICATION_LIMITATIONS",
]

