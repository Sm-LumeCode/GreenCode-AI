"""
End-to-end integration tests for Member 2: Analysis Engine.

Verifies complete cross-milestone pipeline execution:
1. Python AST parsing and coordinate mapping (Milestone 1).
2. Optimization opportunity detection with conservative safety analysis (Milestone 1).
3. Candidate patch reconstruction with unified diffs (Milestone 4).
4. Candidate verification: syntax, AST signatures (all 5 parameter kinds), safety checks,
   and isolated dynamic test suite execution (Milestone 4).
5. Empirical benchmarking with microsecond timing and process monitoring (Milestone 2).
6. SCI TDP-aligned energy and regional grid carbon estimation (Milestone 3).
7. Schema compatibility and export for Member 1 (POST /detect, POST /rank) and
   Member 3 (VS Code extension LSP diagnostics and webviews).
"""
from __future__ import annotations

import os
import sys
import tempfile
from typing import Any
import pytest

from services.analysis.benchmarking.engine import BenchmarkEngine
from services.analysis.detectors.list_to_set_detector import ListToSetDetector
from services.analysis.energy.registry import get_grid_intensity_preset
from services.analysis.language_adapters.python_adapter import PythonLanguageAdapter
from services.analysis.schemas import (
    CodeFeatureVector,
    FileAnalysisResponse,
    PatchCandidate,
    PowerModelConfig,
    VerificationResult,
)
from services.analysis.verification import verify_candidate_patch
from services.analysis.verification.patch_builder import reconstruct_patch


def test_full_pipeline_end_to_end_success():
    """
    Simulates the complete GreenCode AI workflow from raw source code to
    final verified, benchmarked, and carbon-estimated result.
    """
    # Step 1: Input source code with repeated list membership test
    original_code = (
        "import time\n\n"
        "def compute_valid_total(items, limit):\n"
        "    valid_ids = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]\n"
        "    count = 0\n"
        "    for item in items:\n"
        "        if item in valid_ids:\n"
        "            count += 1\n"
        "    return count\n\n"
        "if __name__ == '__main__':\n"
        "    sample = list(range(200))\n"
        "    compute_valid_total(sample, 200)\n"
    )

    # Step 2: AST parsing and coordinate mapping (Milestone 1)
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(original_code, file_path="pipeline_sample.py")
    assert parsed.is_valid is True
    assert len(parsed.functions) == 1
    fn_meta = parsed.functions[0]
    assert fn_meta.name == "compute_valid_total"
    assert fn_meta.range.start_line == 3
    assert fn_meta.range.end_line == 9

    # Step 3: Opportunity detection & safety analysis (Milestone 1)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.rule_id == "R-LOOP-LIST-MEMBERSHIP"
    assert finding.safety.status == "uncertain"
    assert finding.range.start_line == 7  # 'if item in valid_ids:'

    # Step 4: Export feature vector for Member 1 POST /detect
    member1_features: CodeFeatureVector = fn_meta.to_member1_feature_vector(file_path="pipeline_sample.py")
    assert member1_features.symbol == "compute_valid_total"
    assert member1_features.source_range.start_line == 3
    assert member1_features.source_range.end_line == 9
    assert member1_features.cyclomatic_complexity >= 1

    # Step 5: Export LSP coordinates for Member 3 VS Code extension
    lsp_dict = finding.range.to_lsp_dict()
    assert "start" in lsp_dict and "end" in lsp_dict
    assert lsp_dict["start"]["line"] == finding.range.vscode_start.line
    assert lsp_dict["start"]["character"] == finding.range.vscode_start.character

    # Step 6: Member 1 generates optimized candidate snippet
    optimized_snippet = (
        "def compute_valid_total(items, limit):\n"
        "    valid_ids = {10, 20, 30, 40, 50, 60, 70, 80, 90, 100}\n"
        "    count = 0\n"
        "    for item in items:\n"
        "        if item in valid_ids:\n"
        "            count += 1\n"
        "    return count"
    )

    # Step 7: Candidate patch reconstruction & diff generation (Milestone 4)
    candidate = PatchCandidate(
        original_source=original_code,
        optimized_snippet=optimized_snippet,
        file_path="pipeline_sample.py",
        start_line=fn_meta.range.start_line,
        end_line=fn_meta.range.end_line,
        candidate_id="cand-int-001",
        opportunity_id=finding.finding_id,
    )
    reconstructed = reconstruct_patch(candidate)
    assert "valid_ids = {10, 20" in reconstructed.patched_source
    assert "if __name__ == '__main__':" in reconstructed.patched_source
    assert reconstructed.unified_diff is not None
    assert "-    valid_ids = [10, 20" in reconstructed.unified_diff
    assert "+    valid_ids = {10, 20" in reconstructed.unified_diff

    # Step 8: Multi-gate candidate verification (Milestone 4)
    v_result: VerificationResult = verify_candidate_patch(candidate)
    assert v_result.status == "passed"
    assert v_result.verification_passed is True
    # Verify all 5 check kinds passed
    check_names = {c.check_name: c.passed for c in v_result.checks}
    assert check_names.get("snippet_syntax") is True
    assert check_names.get("full_file_syntax") is True
    assert check_names.get("signature_preserved") is True
    assert check_names.get("no_dangerous_constructs") is True
    assert check_names.get("no_new_external_imports") is True

    # Step 9: Empirical benchmarking (Milestone 2) + Energy & Carbon (Milestone 3)
    with tempfile.TemporaryDirectory() as td:
        orig_file = os.path.join(td, "orig.py")
        opt_file = os.path.join(td, "opt.py")
        with open(orig_file, "w", encoding="utf-8") as f:
            f.write(original_code)
        with open(opt_file, "w", encoding="utf-8") as f:
            f.write(reconstructed.patched_source)

        power_model = PowerModelConfig(cpu_tdp_watts=45.0, cpu_idle_watts=5.0)
        grid_preset = get_grid_intensity_preset("US")
        assert grid_preset is not None

        engine = BenchmarkEngine(
            default_iterations=3,
            default_warmup=1,
            default_timeout_seconds=5.0,
            power_model=power_model,
            carbon_intensity=grid_preset,
        )

        comparison = engine.compare(
            original_source=orig_file,
            optimized_source=opt_file,
            is_file_path=True,
            power_model=power_model,
            carbon_intensity=grid_preset,
        )

        assert comparison.is_valid_comparison is True
        assert comparison.speedup is not None
        assert comparison.speedup > 0.0
        assert comparison.time_improvement_percent is not None

        # Verify Energy comparison
        assert comparison.energy_comparison is not None
        assert comparison.energy_comparison.is_valid_comparison is True
        assert comparison.original.energy is not None
        assert comparison.optimized.energy is not None
        assert comparison.original.energy.status == "estimated"
        assert comparison.optimized.energy.status == "estimated"
        assert comparison.energy_comparison.energy_savings_joules is not None

        # Verify Carbon comparison
        assert comparison.carbon_comparison is not None
        assert comparison.carbon_comparison.is_valid_comparison is True
        assert comparison.original.carbon is not None
        assert comparison.optimized.carbon is not None
        assert comparison.original.carbon.status == "estimated"
        assert comparison.optimized.carbon.status == "estimated"
        assert comparison.carbon_comparison.carbon_savings_gco2e is not None

    # Step 10: Validate Member 1 Ranker payload interoperability
    # Member 1 Gate 1: safety_vetoed
    gate1_safety_vetoed = not v_result.verification_passed
    assert gate1_safety_vetoed is False
    # Member 1 Gate 2: verification_passed
    gate2_verification_passed = v_result.verification_passed
    assert gate2_verification_passed is True
    # Member 1 Gate 3: metrics
    rank_metrics: dict[str, Any] = {
        "candidate_id": candidate.candidate_id,
        "opportunity_id": candidate.opportunity_id,
        "safety_vetoed": gate1_safety_vetoed,
        "verification_passed": gate2_verification_passed,
        "runtime_speedup": {"value": comparison.speedup, "value_kind": "measured"},
        "energy_saving": {
            "value": (comparison.energy_comparison.energy_savings_percent or 0.0) / 100.0,
            "value_kind": "estimated",
        },
    }
    assert rank_metrics["runtime_speedup"]["value_kind"] == "measured"
    assert rank_metrics["energy_saving"]["value_kind"] == "estimated"


def test_full_pipeline_vetoed_candidate_with_eval():
    """
    Verifies that when a candidate introduces hazardous code (eval),
    the verification engine vetoes the candidate, failing Gate 2.
    """
    original_code = (
        "def compute(a, b):\n"
        "    return a + b\n"
    )
    # Candidate maliciously uses eval
    unsafe_snippet = (
        "def compute(a, b):\n"
        "    return eval(f'{a} + {b}')"
    )
    candidate = PatchCandidate(
        original_source=original_code,
        optimized_snippet=unsafe_snippet,
        start_line=1,
        end_line=2,
    )
    v_result = verify_candidate_patch(candidate)
    assert v_result.status == "failed"
    assert v_result.verification_passed is False
    dangerous_checks = [c for c in v_result.checks if c.check_name == "no_dangerous_constructs"]
    assert len(dangerous_checks) == 1
    assert dangerous_checks[0].passed is False
    assert "eval" in dangerous_checks[0].message


def test_full_pipeline_signature_mismatch_rejection():
    """
    Verifies that when a candidate alters function parameter names or kinds,
    the verification engine detects the structural mismatch and rejects it.
    """
    original_code = (
        "def calculate_tax(income, rate):\n"
        "    return income * rate\n"
    )
    # Candidate alters parameter names
    mismatched_snippet = (
        "def calculate_tax(gross_income, tax_rate):\n"
        "    return gross_income * tax_rate"
    )
    candidate = PatchCandidate(
        original_source=original_code,
        optimized_snippet=mismatched_snippet,
        start_line=1,
        end_line=2,
    )
    v_result = verify_candidate_patch(candidate)
    assert v_result.status == "failed"
    assert v_result.verification_passed is False
    sig_checks = [c for c in v_result.checks if c.check_name == "signature_preserved"]
    assert len(sig_checks) == 1
    assert sig_checks[0].passed is False
    assert "positional parameters changed" in sig_checks[0].message


def test_full_pipeline_with_isolated_dynamic_test_execution():
    """
    Verifies end-to-end isolated workspace test execution against candidate patch.
    """
    with tempfile.TemporaryDirectory() as repo_dir:
        math_file = os.path.join(repo_dir, "calculator.py")
        test_file = os.path.join(repo_dir, "test_calculator.py")

        with open(math_file, "w", encoding="utf-8") as f:
            f.write(
                "def fast_sum(items):\n"
                "    total = 0\n"
                "    for x in items:\n"
                "        total += x\n"
                "    return total\n"
            )

        with open(test_file, "w", encoding="utf-8") as f:
            f.write(
                "import unittest\n"
                "from calculator import fast_sum\n\n"
                "class TestCalc(unittest.TestCase):\n"
                "    def test_sum(self):\n"
                "        self.assertEqual(fast_sum([1, 2, 3, 4]), 10)\n\n"
                "if __name__ == '__main__':\n"
                "    unittest.main()\n"
            )

        # Candidate uses built-in sum()
        opt_snippet = (
            "def fast_sum(items):\n"
            "    return sum(items)"
        )

        with open(math_file, "r", encoding="utf-8") as f:
            orig_src = f.read()

        candidate = PatchCandidate(
            original_source=orig_src,
            optimized_snippet=opt_snippet,
            file_path="calculator.py",
            start_line=1,
            end_line=5,
        )

        # Execute candidate verification with dynamic test execution
        v_result = verify_candidate_patch(
            candidate=candidate,
            test_command=f'"{sys.executable}" test_calculator.py',
            repo_path=repo_dir,
            timeout_seconds=10.0,
        )

        assert v_result.status == "passed"
        assert v_result.verification_passed is True
        assert v_result.test_execution is not None
        assert v_result.test_execution.status == "passed"
        assert v_result.test_execution.exit_code == 0

