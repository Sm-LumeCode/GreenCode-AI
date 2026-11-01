"""
GreenCode AI — Standalone Offline End-to-End Demonstration.

Demonstrates Member 1 components offline without external API keys:
1. Analysis & Detection: Real AST detector finds PY-MEM-001 (List Membership in Loop).
2. Opportunity Scoring: Member 1 Scorer evaluates opportunity bucket, safety & evidence.
3. Candidate Generation: DemoProvider generates the optimized candidate patch.
4. Cheap Guards (Gate 1): AST denylist, syntax check, and strict line range validation.
5. Multi-Objective Ranking (Gate 3): Transparent weighted multi-objective scoring.
6. Feedback & Privacy: Consent-gated telemetry logging (SHA-256 code hash) and CSV export.

This demo does not run Member 2 verification, benchmarking, energy, or carbon
measurement. Those values remain unavailable, and Member 3 owns full application
orchestration across Member 1 and Member 2.

Usage:
    python scripts/e2e_demo.py
"""
from __future__ import annotations

import asyncio
import os
import sys
import textwrap
import tempfile
from pathlib import Path

# Add project roots to sys.path
_ROOT = Path(__file__).resolve().parent.parent
_AI_ML = _ROOT / "services" / "ai-ml"
_ANALYSIS = _ROOT / "services" / "analysis"

for p in (str(_ROOT), str(_AI_ML), str(_ANALYSIS)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.config import Settings
from app.schemas.models import (
    CandidateRankInput,
    GenerateRequest,
    MetricValue,
)
from detectors.list_to_set_detector import ListToSetDetector
from feedback.export_csv import export_feedback_to_csv
from feedback.logger import FeedbackLogger
from feedback.schema import (
    CandidateFeedbackInfo,
    ConsentFlags,
    EnergyFeedbackInfo,
    FeedbackEventV1,
    compute_code_hash,
)
from generation.providers.demo import DemoProvider
from generation.validators import validate_candidate_guards
from opportunity.scorer_v1 import score_opportunity
from language_adapters.python_adapter import PythonLanguageAdapter
from ranking.ranker import CandidateRanker


async def run_e2e_demo() -> None:
    print("=" * 70)
    print("GreenCode AI — Member 1 Offline Component Demonstration")
    print("=" * 70)

    # -------------------------------------------------------------
    # 1. Real Repository Code & AST Detection
    # -------------------------------------------------------------
    print("\n[Step 1] AST Analysis & PY-MEM-001 Detection")
    source_code = textwrap.dedent("""\
        def filter_authorized_users(login_attempts, authorized_ids):
            valid_count = 0
            for user_id in login_attempts:
                if user_id in authorized_ids:
                    valid_count += 1
            return valid_count
    """)

    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(source_code, file_path="auth_service.py")
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1, "Expected finding from ListToSetDetector"
    finding = findings[0]
    fn_meta = parsed.functions[0]
    feature_vector = fn_meta.to_member1_feature_vector(file_path="auth_service.py")

    print(f"  Target File     : auth_service.py")
    print(f"  Target Function : {fn_meta.name}")
    print(f"  Rule Fired      : {finding.rule_id} ({finding.category})")
    print(f"  Target Line     : Line {finding.range.start_line} ('if user_id in authorized_ids:')")
    print(f"  Safety Status   : {finding.safety.status}")

    # -------------------------------------------------------------
    # 2. Opportunity Scoring (Member 1 Scorer V1)
    # -------------------------------------------------------------
    print("\n[Step 2] Opportunity Scoring (Member 1 Opportunity Scorer)")
    score_res = score_opportunity(finding, feature_vector)

    print(f"  Opportunity Score: {score_res.opportunity_score:.4f}")
    print(f"  Bucket          : {score_res.bucket}")
    print(f"  Score Kind      : {score_res.score_kind} ({score_res.model_version})")
    print(f"  Vetoed          : {score_res.vetoed}")
    print(f"  Requires Review : {score_res.requires_review}")
    print("  Key Evidence    :")
    for ev in score_res.evidence[:2]:
        print(f"    - {ev}")

    # -------------------------------------------------------------
    # 3. Candidate Generation (Demo Provider)
    # -------------------------------------------------------------
    print("\n[Step 3] Candidate Generation (Demo Provider V1)")
    gen_request = GenerateRequest(
        opportunity_id=finding.finding_id,
        original_code=source_code,
        language="python",
        pattern="PY-MEM-001",
        provider="demo",
    )
    provider = DemoProvider()
    candidate_resp = await provider.generate(gen_request)

    print(f"  Candidate ID    : {candidate_resp.candidate_id}")
    print(f"  Origin          : {candidate_resp.origin} ({candidate_resp.provider})")
    print(f"  Status          : {candidate_resp.status}")
    print(f"  Explanation     : {candidate_resp.explanation}")
    print("  Optimized Patch :")
    for line in candidate_resp.optimized_code.strip().splitlines()[:6]:
        print(f"    {line}")

    # -------------------------------------------------------------
    # 4. Gate 1 — Cheap Guards Validation
    # -------------------------------------------------------------
    print("\n[Step 4] Gate 1: Cheap Guards Validation")
    guard_result = validate_candidate_guards(
        original_source=source_code,
        patched_source=candidate_resp.optimized_code,
        start_line=1,
        end_line=6,
    )
    print(f"  Guards Passed   : {guard_result.is_valid}")
    if not guard_result.is_valid:
        print(f"  Guard Failure   : {guard_result.reason_code} - {guard_result.message}")
        sys.exit(1)
    print(f"  AST Safety Check: Valid Python syntax; no unauthorized imports, subprocess, or network calls.")

    # -------------------------------------------------------------
    # 5. Gate 3 — Multi-Objective Candidate Ranking
    # -------------------------------------------------------------
    print("\n[Step 5] Gate 3: Multi-Objective Candidate Ranking")
    settings = Settings(
        GREENCODE_MODE="live",
        LLM_PROVIDER="demo",
        RANKER_WEIGHT_RUNTIME=0.4,
        RANKER_WEIGHT_MEMORY=0.2,
        RANKER_WEIGHT_ENERGY=0.3,
        RANKER_WEIGHT_QUALITY=0.1,
    )
    rank_input = CandidateRankInput(
        candidate_id=candidate_resp.candidate_id,
        opportunity_id=candidate_resp.opportunity_id,
        safety_vetoed=False,
        verification_passed=None,
        runtime_speedup=None,
        memory_reduction=None,
        energy_saving=None,
        quality_delta=None,
    )
    ranker = CandidateRanker(settings=settings)
    rank_resp = ranker.rank([rank_input])
    ranked_cand = rank_resp.ranked[0]

    print(f"  Rank Position   : #{ranked_cand.rank}")
    print(f"  Status          : {ranked_cand.status}")
    print(f"  Evidence Tier   : {ranked_cand.evidence_tier}")
    score_val = ranked_cand.score.value if ranked_cand.score else None
    print(f"  Composite Score : {score_val if score_val is not None else 'unavailable (not benchmarked)'}")

    # -------------------------------------------------------------
    # 6. Consent-Gated Feedback Logging & CSV Export
    # -------------------------------------------------------------
    print("\n[Step 6] Opt-in Feedback Logging & Privacy Compliance")
    tmp_dir = Path(tempfile.mkdtemp(prefix="greencode-e2e-demo-"))
    demo_log_path = tmp_dir / "feedback_demo.jsonl"
    demo_csv_path = tmp_dir / "feedback_demo.csv"

    os.environ["GREENCODE_FEEDBACK"] = "on"
    feedback_logger = FeedbackLogger(log_path=demo_log_path)

    event = FeedbackEventV1(
        finding_id=compute_code_hash(candidate_resp.opportunity_id),
        language="python",
        category="efficiency",
        rule_id="PY-MEM-001",
        code_region_hash=compute_code_hash(source_code),
        raw_code=None,  # Suppressed by default (privacy invariant)
        features={
            "loop_depth": feature_vector.loop_depth,
            "complexity": feature_vector.cyclomatic_complexity,
        },
        scores={"score": score_val, "rank": ranked_cand.rank},
        candidate=CandidateFeedbackInfo(
            origin=candidate_resp.origin,
            provider=candidate_resp.provider,
            model="template-v1",
            transformation="list_to_set",
        ),
        verification={"status": "not_run"},
        benchmark={},
        energy=EnergyFeedbackInfo(value=0.0, value_kind="unavailable"),
        decision="accepted",
        consent=ConsentFlags(telemetry=True, raw_code=False),
    )

    logged = feedback_logger.log_event(event)
    print(f"  Feedback Logged : {logged} -> {demo_log_path}")
    print(f"  Code Region Hash: {event.code_region_hash}")
    print(f"  Raw Code Stored : {event.raw_code is not None} (strictly suppressed)")

    rows_exported = export_feedback_to_csv(demo_log_path, demo_csv_path)
    print(f"  Exported to CSV : {rows_exported} rows -> {demo_csv_path}")
    print("  Evidence Status : verification, benchmark, energy, and carbon were not run; no measured claims are submitted.")

    print("\n" + "=" * 70)
    print("Member 1 component demonstration completed; Member 2 verification and benchmarking were not run.")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(run_e2e_demo())
