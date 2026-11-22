"""
GreenCode AI — End-to-End PY-MEM-001 Integration Test Suite.

Verifies the complete integration of all 6 components across Member 1 and Member 2:
1. Member 2 AST Parsing, Coordinate Mapping, and Finding/FeatureVector Detection.
2. Member 1 Opportunity Scorer V1 (opportunity_score, bucket, evidence, soft risks).
3. Member 1 Candidate Generation (DemoProvider for PY-MEM-001).
4. Gate 1: Cheap Guard Validators (JSON, syntax, denylist, diff partition).
5. Gate 2: Member 2 Verification Engine (signature preservation, isolated test execution).
6. Benchmarking & SCI Energy and Carbon Estimation (duration, speedup, Joules, gCO2e).
7. Full failure-path workflows ensuring strict downstream stage boundaries.
"""
from __future__ import annotations

import os
import sys
import tempfile
import textwrap
import pytest

# This package is commonly tested from services/ai-ml, while the integration
# tests import the sibling services.analysis package from the repository root.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from app.schemas.models import GenerateRequest
from generation.providers.demo import DemoProvider
from generation.validators import ValidationReasonCode, validate_candidate_guards
from opportunity.scorer_v1 import score_opportunity
from services.analysis.benchmarking.engine import BenchmarkEngine
from services.analysis.detectors.list_to_set_detector import ListToSetDetector
from services.analysis.energy.registry import get_grid_intensity_preset
from services.analysis.language_adapters.python_adapter import PythonLanguageAdapter
from services.analysis.schemas import PatchCandidate, PowerModelConfig
from services.analysis.verification import verify_candidate_patch


# ---------------------------------------------------------------------------
# Phase 1 to 6: Full Successful End-to-End Pipeline
# ---------------------------------------------------------------------------

class TestEndToEndPYMEM001Pipeline:
    @pytest.mark.asyncio
    async def test_complete_pipeline_real_finding_to_carbon(self):
        """
        Complete end-to-end integration test demonstrating a genuine repository
        finding travelling through all 6 pipeline stages.
        """
        # Genuine Python source code containing PY-MEM-001 pattern
        source_code = textwrap.dedent("""\
            def filter_authorized_users(login_attempts, authorized_ids):
                valid_count = 0
                for user_id in login_attempts:
                    if user_id in authorized_ids:
                        valid_count += 1
                return valid_count

            if __name__ == '__main__':
                attempts = list(range(500))
                auth = list(range(10, 50))
                filter_authorized_users(attempts, auth)
        """)

        # -------------------------------------------------------------------
        # Phase 1: Real Finding & FeatureVector from Analysis Engine
        # -------------------------------------------------------------------
        adapter = PythonLanguageAdapter()
        parsed = adapter.parse_string(source_code, file_path="auth_service.py")
        assert parsed.is_valid is True
        assert len(parsed.functions) == 1

        fn_meta = parsed.functions[0]
        assert fn_meta.name == "filter_authorized_users"

        detector = ListToSetDetector()
        findings = detector.detect(parsed)
        assert len(findings) == 1

        finding = findings[0]
        assert finding.rule_id == "R-LOOP-LIST-MEMBERSHIP"
        assert finding.range.start_line == 4  # 'if user_id in authorized_ids:'
        assert finding.safety.status == "uncertain"

        # Feature Vector
        feature_vector = fn_meta.to_member1_feature_vector(file_path="auth_service.py")
        assert feature_vector.cyclomatic_complexity >= 1
        assert feature_vector.loop_depth == 1

        # Scorer V1
        scorer_result = score_opportunity(finding, feature_vector)
        assert scorer_result.opportunity_score > 0.0
        assert scorer_result.bucket in ("Medium", "High")
        assert scorer_result.score_kind == "rule_based"
        assert scorer_result.model_version == "rules-v1"
        assert scorer_result.requires_review is True
        assert scorer_result.vetoed is False
        assert scorer_result.suppressed is False
        assert len(scorer_result.evidence) > 0
        assert any("n =" in ev for ev in scorer_result.evidence)
        assert any("L =" in ev for ev in scorer_result.evidence)

        # -------------------------------------------------------------------
        # Phase 2: Candidate Generation (Demo Provider)
        # -------------------------------------------------------------------
        gen_request = GenerateRequest(
            opportunity_id=finding.finding_id,
            original_code=source_code,
            language="python",
            pattern="PY-MEM-001",
        )
        provider = DemoProvider()
        candidate_response = await provider.generate(gen_request)

        assert candidate_response.opportunity_id == finding.finding_id
        assert candidate_response.candidate_id is not None
        assert candidate_response.origin == "demo_template"
        assert candidate_response.provider == "demo"
        assert candidate_response.label == "Demo Candidate"
        assert candidate_response.optimized_code != ""
        assert "authorized_ids_set = set(authorized_ids)" in candidate_response.optimized_code
        assert "if user_id in authorized_ids_set:" in candidate_response.optimized_code

        # -------------------------------------------------------------------
        # Phase 3: Gate 1 Cheap Guards
        # -------------------------------------------------------------------
        total_lines = len(source_code.splitlines())
        guard_result = validate_candidate_guards(
            original_source=source_code,
            patched_source=candidate_response.optimized_code,
            start_line=1,
            end_line=total_lines,
        )
        assert guard_result.is_valid is True
        assert guard_result.reason_code is None

        # -------------------------------------------------------------------
        # Phase 4: Gate 2 Verification Engine (Member 2)
        # -------------------------------------------------------------------
        patch_candidate = PatchCandidate(
            original_source=source_code,
            optimized_snippet=candidate_response.optimized_code.strip(),
            file_path="auth_service.py",
            start_line=1,
            end_line=total_lines,
            candidate_id=candidate_response.candidate_id,
            opportunity_id=finding.finding_id,
        )

        verification_result = verify_candidate_patch(patch_candidate)
        assert verification_result.status == "passed"
        assert verification_result.verification_passed is True

        # Check all static verification gates passed
        check_dict = {c.check_name: c.passed for c in verification_result.checks}
        assert check_dict.get("snippet_syntax") is True
        assert check_dict.get("full_file_syntax") is True
        assert check_dict.get("signature_preserved") is True
        assert check_dict.get("no_dangerous_constructs") is True
        assert check_dict.get("no_new_external_imports") is True

        # -------------------------------------------------------------------
        # Phase 5: Empirical Benchmarking
        # -------------------------------------------------------------------
        with tempfile.TemporaryDirectory() as td:
            orig_script = os.path.join(td, "orig_auth.py")
            opt_script = os.path.join(td, "opt_auth.py")

            with open(orig_script, "w", encoding="utf-8") as f:
                f.write(source_code)
            with open(opt_script, "w", encoding="utf-8") as f:
                f.write(candidate_response.optimized_code)

            power_model = PowerModelConfig(cpu_tdp_watts=45.0, cpu_idle_watts=5.0)
            grid_intensity = get_grid_intensity_preset("US")
            assert grid_intensity is not None

            engine = BenchmarkEngine(
                default_iterations=3,
                default_warmup=1,
                default_timeout_seconds=5.0,
                power_model=power_model,
                carbon_intensity=grid_intensity,
            )

            comparison = engine.compare(
                original_source=orig_script,
                optimized_source=opt_script,
                is_file_path=True,
                power_model=power_model,
                carbon_intensity=grid_intensity,
            )

            assert comparison.is_valid_comparison is True
            assert comparison.original.iterations_completed == 3
            assert comparison.optimized.iterations_completed == 3
            assert comparison.speedup is not None
            assert comparison.speedup > 0.0

            # ---------------------------------------------------------------
            # Phase 6: Energy and Carbon Estimation
            # ---------------------------------------------------------------
            assert comparison.energy_comparison is not None
            assert comparison.energy_comparison.is_valid_comparison is True
            assert comparison.energy_comparison.original_energy.method == "model_based"
            assert comparison.energy_comparison.optimized_energy.method == "model_based"
            assert comparison.energy_comparison.energy_savings_percent is not None

            assert comparison.carbon_comparison is not None
            assert comparison.carbon_comparison.is_valid_comparison is True
            assert comparison.carbon_comparison.carbon_savings_percent is not None


# ---------------------------------------------------------------------------
# Phase 7: Failure-Path Pipeline Boundary Tests
# ---------------------------------------------------------------------------

class TestPipelineFailurePaths:
    def test_failure_path_1_scorer_rejects_vetoed_opportunity(self):
        """
        Failure Path 1: Scorer vetoes an unsafe opportunity (Veto V10 / unsafe).
        Downstream policy: Candidate generation is stopped.
        """
        code = "def f(): pass"
        adapter = PythonLanguageAdapter()
        parsed = adapter.parse_string(code, file_path="f.py")
        fv = parsed.functions[0].to_member1_feature_vector(file_path="f.py")

        # Mock an unsafe finding
        fake_finding = {
            "finding_id": "opp-unsafe-1",
            "rule_id": "PY-MEM-001",
            "safety": {"is_safe": False, "status": "unsafe", "reasons": ["Direct mutation detected"]},
        }
        res = score_opportunity(fake_finding, fv)
        assert res.vetoed is True
        assert res.opportunity_score == 0.0
        assert res.bucket == "Hidden"

        # Downstream gate: do not proceed to generation
        proceed_to_generation = not res.vetoed and res.opportunity_score > 0.0
        assert proceed_to_generation is False

    @pytest.mark.asyncio
    async def test_failure_path_2_demo_provider_rejects_mutated_container(self):
        """
        Failure Path 2: Container is mutated inside the loop.
        Provider returns precondition failed sentinel.
        Downstream policy: Cheap guards and verification are not invoked.
        """
        mutated_code = textwrap.dedent("""\
            def mutate_loop(items):
                res = []
                for x in range(10):
                    if x in items:
                        items.append(x)  # Mutation!
                return res
        """)
        req = GenerateRequest(opportunity_id="opp-mut-1", original_code=mutated_code, pattern="PY-MEM-001")
        provider = DemoProvider()
        resp = await provider.generate(req)

        assert resp.optimized_code == ""
        assert resp.label is not None and "Precondition Failed" in resp.label
        assert "mutated" in resp.explanation

        # Downstream gate: do not validate or verify empty candidate code
        proceed_to_guards = bool(resp.optimized_code.strip())
        assert proceed_to_guards is False

    def test_failure_path_3_cheap_guards_reject_malicious_import(self):
        """
        Failure Path 3: Candidate introduces disallowed new import.
        Cheap guards return DISALLOWED_NEW_IMPORT.
        Downstream policy: Verification and benchmarking are aborted immediately.
        """
        orig_code = "def run():\n    return 42\n"
        malicious_patch = "import subprocess\ndef run():\n    subprocess.run(['dir'])\n"

        guard_res = validate_candidate_guards(
            original_source=orig_code,
            patched_source=malicious_patch,
            start_line=1,
            end_line=2,
        )
        assert guard_res.is_valid is False
        assert guard_res.reason_code == ValidationReasonCode.DISALLOWED_NEW_IMPORT

        # Downstream gate: sandbox execution prevented
        proceed_to_sandbox = guard_res.is_valid
        assert proceed_to_sandbox is False

    def test_failure_path_4_cheap_guards_reject_diff_outside_range(self):
        """
        Failure Path 4: Candidate modifies source lines outside target range.
        Cheap guards return DIFF_OUTSIDE_RANGE.
        """
        orig_code = "header = 1\ntarget = [1, 2]\nfooter = 3\n"
        bad_diff_patch = "header = 999  # MODIFIED OUTSIDE RANGE\ntarget = [1, 2]\nfooter = 3\n"

        guard_res = validate_candidate_guards(
            original_source=orig_code,
            patched_source=bad_diff_patch,
            start_line=2,
            end_line=2,
        )
        assert guard_res.is_valid is False
        assert guard_res.reason_code == ValidationReasonCode.DIFF_OUTSIDE_RANGE

    def test_failure_path_5_verification_fails_on_broken_syntax(self):
        """
        Failure Path 5: Candidate snippet has invalid syntax.
        Member 2 verification returns status='failed'.
        """
        orig_code = "def calc():\n    return 1\n"
        broken_snippet = "def calc():\n    return (\n"

        candidate = PatchCandidate(
            original_source=orig_code,
            optimized_snippet=broken_snippet,
            start_line=1,
            end_line=2,
        )
        v_res = verify_candidate_patch(candidate)
        assert v_res.status == "failed"
        assert v_res.verification_passed is False

        # Downstream gate: do not benchmark failed verification
        proceed_to_benchmarking = v_res.verification_passed
        assert proceed_to_benchmarking is False

    def test_failure_path_6_verification_times_out_on_infinite_loop(self):
        """
        Failure Path 6: Candidate executes an infinite loop during test execution.
        Runner enforces timeout and terminates worker process.
        """
        orig_code = "def loop_fn():\n    pass\n"
        hanging_code = "def loop_fn():\n    while True:\n        pass\n"

        candidate = PatchCandidate(
            original_source=orig_code,
            optimized_snippet=hanging_code,
            start_line=1,
            end_line=2,
        )
        # Run with short timeout
        v_res = verify_candidate_patch(
            candidate,
            test_command=f'"{sys.executable}" -c "import time; time.sleep(10)"',
            timeout_seconds=0.3,
        )
        assert v_res.status == "failed"
        assert v_res.verification_passed is False
        assert any("timeout" in c.message.lower() for c in v_res.checks)

    def test_failure_path_7_energy_unavailable_without_power_model(self):
        """
        Failure Path 7: Benchmarking without a power model reports energy as unavailable.
        No invalid fabricated energy savings are claimed.
        """
        orig_code = "x = sum(range(100))\n"
        opt_code = "x = sum(range(100))\n"

        with tempfile.TemporaryDirectory() as td:
            f_orig = os.path.join(td, "orig.py")
            f_opt = os.path.join(td, "opt.py")
            with open(f_orig, "w") as f:
                f.write(orig_code)
            with open(f_opt, "w") as f:
                f.write(opt_code)

            # Benchmark without power model or carbon intensity
            engine = BenchmarkEngine(
                default_iterations=2,
                default_warmup=1,
                default_timeout_seconds=5.0,
                power_model=None,
                carbon_intensity=None,
            )
            comparison = engine.compare(f_orig, f_opt, is_file_path=True)

            assert comparison.is_valid_comparison is True
            # Keep unavailable energy explicit without inventing savings when
            # no power model or direct hardware reading was supplied.
            assert comparison.energy_comparison is not None
            assert comparison.energy_comparison.is_valid_comparison is False
            assert comparison.energy_comparison.original_energy.status == "unavailable"
            assert comparison.energy_comparison.optimized_energy.status == "unavailable"
            assert comparison.energy_comparison.energy_savings_joules is None
            assert comparison.energy_comparison.energy_savings_percent is None
            assert comparison.carbon_comparison is not None
            assert comparison.carbon_comparison.is_valid_comparison is False
            assert comparison.carbon_comparison.original_carbon.status == "unavailable"
            assert comparison.carbon_comparison.optimized_carbon.status == "unavailable"
            assert comparison.carbon_comparison.carbon_savings_gco2e is None
