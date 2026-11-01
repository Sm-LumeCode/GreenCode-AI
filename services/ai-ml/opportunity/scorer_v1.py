"""
GreenCode AI - Opportunity Scorer V1 Module.

Evaluates and scores a pre-detected optimization Finding for pattern PY-MEM-001:
- Input: Finding, FeatureVector, and calibration constants.
- Output: opportunity_score, bucket, score_kind='rule_based', model_version='rules-v1', evidence[].
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field

from opportunity.cost_model import (
    calc_gain,
    calc_l_star,
    calc_n_eff,
    calc_speedup,
    calc_t_cand,
    calc_t_orig,
)


class ScorerV1Result(BaseModel):
    """
    Standard output contract for Opportunity Scorer V1.
    """
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    opportunity_score: float = Field(..., description="Calculated opportunity score (0 to 100)")
    bucket: str = Field(..., description="Impact bucket: High, Medium, Low, or Hidden")
    score_kind: str = Field(default="rule_based", description="Type of scoring applied")
    model_version: str = Field(default="rules-v1", description="Scorer model version identifier")
    evidence: list[str] = Field(default_factory=list, description="Human-readable decision and provenance explanations")
    requires_review: bool = Field(default=False, description="Whether safety review is advised")

    # Diagnostic fields
    s_est: float = Field(default=0.0, description="Estimated speedup")
    l_star: float = Field(default=0.0, description="Break-even iteration threshold")
    n_eff: float = Field(default=0.0, description="Effective scan length")
    gain: float = Field(default=0.0, description="Normalized optimization gain")
    kappa: float = Field(default=0.0, description="Confidence score")
    rho: float = Field(default=0.0, description="Combined soft risk")
    vetoed: bool = Field(default=False, description="Whether safety veto fired")
    suppressed: bool = Field(default=False, description="Whether opportunity was suppressed")


def _get_field(container: Any, key: str, default: Any = None) -> Any:
    """
    Unified field access that works seamlessly across dicts, Pydantic models, and objects.
    """
    if container is None:
        return default
    if isinstance(container, dict):
        return container.get(key, default)
    return getattr(container, key, default)


def _extract_evidence_value(finding: Any, field_name: str) -> Optional[int]:
    """
    Extract a numeric value (e.g. list_size, iteration_hint) from Finding evidence or metadata.
    """
    if finding is None:
        return None

    # 1. Attribute finding.evidence (object or dict)
    ev = _get_field(finding, "evidence")
    if ev is not None:
        val = _get_field(ev, field_name)
        if val is not None:
            try:
                return int(val)
            except (ValueError, TypeError):
                pass

    # 2. In finding.metadata
    meta = _get_field(finding, "metadata")
    if isinstance(meta, dict):
        if "evidence" in meta:
            val = _get_field(meta["evidence"], field_name)
            if val is not None:
                try:
                    return int(val)
                except (ValueError, TypeError):
                    pass
        if field_name in meta and meta[field_name] is not None:
            try:
                return int(meta[field_name])
            except (ValueError, TypeError):
                pass

    # 3. Direct attribute on finding
    direct_val = _get_field(finding, field_name)
    if direct_val is not None:
        try:
            return int(direct_val)
        except (ValueError, TypeError):
            pass

    return None


def _extract_safety_status(finding: Any) -> str:
    """
    Extract normalized safety status from Finding: 'safe', 'unsafe', or 'needs_review'.
    """
    if finding is None:
        return "safe"

    # Check boolean safety_vetoed
    if _get_field(finding, "safety_vetoed", False) is True:
        return "unsafe"

    raw_safety = _get_field(finding, "safety")
    if raw_safety is not None:
        # String
        if isinstance(raw_safety, str):
            norm = raw_safety.strip().lower()
            if norm in ("unsafe", "vetoed", "veto"):
                return "unsafe"
            if norm in ("needs_review", "uncertain", "review", "needs-review"):
                return "needs_review"
            return "safe"
        # Dict
        if isinstance(raw_safety, dict):
            st = str(raw_safety.get("status", "")).strip().lower()
            if st in ("unsafe", "vetoed"):
                return "unsafe"
            if st in ("uncertain", "needs_review", "review"):
                return "needs_review"
            if raw_safety.get("is_safe") is False and not st:
                return "unsafe"
            return "safe"
        # SafetyReport object with .status or .is_safe
        if hasattr(raw_safety, "status"):
            st = str(getattr(raw_safety, "status")).strip().lower()
            if st in ("unsafe", "vetoed"):
                return "unsafe"
            if st in ("uncertain", "needs_review", "review"):
                return "needs_review"
            return "safe"
        if hasattr(raw_safety, "is_safe") and getattr(raw_safety, "is_safe") is False:
            return "unsafe"

    # Check metadata
    meta = _get_field(finding, "metadata")
    if isinstance(meta, dict):
        st_meta = meta.get("safety") or meta.get("safety_status")
        if st_meta is not None:
            norm = str(st_meta).strip().lower()
            if norm in ("unsafe", "vetoed"):
                return "unsafe"
            if norm in ("needs_review", "uncertain", "review"):
                return "needs_review"

    return "safe"


def _extract_int_feature(container: Any, field_name: str, default: int = 0) -> int:
    """
    Extract an integer count from a feature vector or finding (handles bools and ints).
    """
    if container is None:
        return default

    val = _get_field(container, field_name)
    if val is None:
        return default
    if isinstance(val, bool):
        return 1 if val else 0
    if isinstance(val, (int, float)):
        return int(val)
    return default


def _is_truthy(container: Any, field_name: str) -> bool:
    """
    Check if a boolean or indicator condition is true in container.
    """
    val = _get_field(container, field_name)
    return bool(val)


def _load_calibration_constants(
    calibration: Optional[Union[dict[str, Any], Path, str]] = None,
) -> tuple[float, float, float, float]:
    """
    Load calibration constants (c_l, c_b, c_h, w_loop) in nanoseconds.
    """
    if isinstance(calibration, dict):
        c_l = float(calibration.get("c_l", 8.46))
        c_b = float(calibration.get("c_b", 14.463))
        c_h = float(calibration.get("c_h", 15.186))
        raw_w = calibration.get("w_loop")
        if raw_w is None:
            raw_w = calibration.get("w", 13.984)
        w_loop = float(raw_w)
    else:
        # Load from path or default calibration.json
        if calibration is not None:
            calib_path = Path(calibration)
        else:
            calib_path = Path(__file__).parent.parent / "detector" / "calibration.json"

        if calib_path.exists():
            with open(calib_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            params = data.get("parameters", {})
            c_l = float(params.get("c_l", 8.46e-9))
            c_b = float(params.get("c_b", 14.463e-9))
            c_h = float(params.get("c_h", 15.186e-9))
            w_loop = float(params.get("w", 13.984e-9))
        else:
            c_l = 8.46
            c_b = 14.463
            c_h = 15.186
            w_loop = 13.984

    # Normalize units: if constants were saved in seconds (< 1e-4), convert to nanoseconds
    if c_l < 1e-4:
        c_l *= 1e9
    if c_b < 1e-4:
        c_b *= 1e9
    if c_h < 1e-4:
        c_h *= 1e9
    if w_loop < 1e-4:
        w_loop *= 1e9

    return c_l, c_b, c_h, w_loop


def evaluate_soft_risks(
    finding: Any,
    feature_vector: Any,
    safety_status: str,
    custom_soft_risks: Optional[Sequence[float]] = None,
) -> tuple[list[tuple[str, float]], float]:
    """
    Evaluate soft risks and combine them into rho:
    rho = min(0.6, 1 - prod(1 - r_j))
    """
    applied_risks: list[tuple[str, float]] = []

    if custom_soft_risks is not None:
        for idx, r in enumerate(custom_soft_risks):
            applied_risks.append((f"Custom soft risk #{idx+1}", float(r)))
    else:
        # 1. needs_review safety (0.20)
        if safety_status == "needs_review":
            applied_risks.append(("Finding safety marked as 'needs_review'", 0.20))

        # 2. Shared container (global/attribute) with unknown calls (0.20)
        is_shared = _is_truthy(feature_vector, "shared_container") or _is_truthy(finding, "shared_container")
        has_unknown_calls = _extract_int_feature(feature_vector, "unknown_calls", 0) > 0 or _extract_int_feature(finding, "unknown_calls", 0) > 0
        if is_shared and has_unknown_calls:
            applied_risks.append(("Shared container (global/attribute) with unknown calls in loop", 0.20))

        # 3. Query type unknown (0.10)
        query_type_known = _get_field(feature_vector, "query_type_known")
        if query_type_known is False or _is_truthy(feature_vector, "query_type_unknown") or _is_truthy(finding, "query_type_unknown"):
            applied_risks.append(("Query type is unknown", 0.10))

        # 4. Element types not all known simple hashable (0.15)
        elem_hashable = _get_field(feature_vector, "elements_hashable")
        if elem_hashable is False or _is_truthy(feature_vector, "elements_not_simple_hashable") or _is_truthy(finding, "elements_not_simple_hashable"):
            applied_risks.append(("Element types not all known simple hashable", 0.15))

        # 5. Elements are user-class instances (0.25)
        if _is_truthy(feature_vector, "elements_user_class") or _is_truthy(feature_vector, "elements_are_user_class_instances") or _is_truthy(finding, "elements_user_class"):
            applied_risks.append(("Elements are user-class instances", 0.25))

        # 6. No tests known (0.10)
        has_tests = _get_field(feature_vector, "has_tests_nearby")
        if has_tests is False or _is_truthy(feature_vector, "no_tests_known") or _is_truthy(finding, "no_tests_known"):
            applied_risks.append(("No tests known nearby", 0.10))

        # 7. Generator or async context (0.10)
        in_gen = (_is_truthy(feature_vector, "in_generator_or_async") or
                  _is_truthy(feature_vector, "is_generator") or
                  _is_truthy(feature_vector, "is_async") or
                  str(_get_field(feature_vector, "container_kind", "")).lower() == "generator")
        if in_gen:
            applied_risks.append(("Loop or comprehension executes in generator or async context", 0.10))

        # 8. Public API (0.05)
        if _is_truthy(feature_vector, "is_public_api") or _is_truthy(feature_vector, "public_api") or _is_truthy(finding, "is_public_api") or _is_truthy(finding, "public_api"):
            applied_risks.append(("Target function is part of public API", 0.05))

        # 9. Container is a parameter (0.05)
        if _is_truthy(feature_vector, "container_is_parameter") or _is_truthy(finding, "container_is_parameter"):
            applied_risks.append(("Target container is a passed parameter", 0.05))

    # Combine risks: rho = min(0.6, 1 - prod(1 - r_j))
    if not applied_risks:
        rho = 0.0
    else:
        prod = 1.0
        for _, r in applied_risks:
            prod *= (1.0 - r)
        rho = min(0.6, 1.0 - prod)

    return applied_risks, rho


def score_opportunity(
    finding: Any,
    feature_vector: Optional[Any] = None,
    calibration: Optional[Union[dict[str, Any], Path, str]] = None,
    custom_soft_risks: Optional[Sequence[float]] = None,
    hit_rate_override: Optional[float] = None,
) -> ScorerV1Result:
    """
    Score an already-detected optimization Finding using rule-based V1 criteria.

    Args:
        finding: Finding model or dict from Member 2.
        feature_vector: FeatureVector model or dict characterizing the code structure.
        calibration: Calibration parameters dict, path to calibration.json, or None.
        custom_soft_risks: Optional list of explicit risk values for testing/overriding.
        hit_rate_override: Optional explicit hit rate (defaults to prior 0.5).

    Returns:
        ScorerV1Result with opportunity_score, bucket, score_kind='rule_based',
        model_version='rules-v1', evidence[], and requires_review flag.
    """
    evidence: list[str] = []

    # 1. Load calibration constants (nanoseconds)
    c_l, c_b, c_h, w_loop = _load_calibration_constants(calibration)

    # 2. Extract n, L, h with provenance tracking
    n_raw = _extract_evidence_value(finding, "list_size")
    if n_raw is not None and n_raw > 0:
        n = float(n_raw)
        k_n = 1
        evidence.append(f"n = {int(n)} (read from Finding evidence.list_size)")
    else:
        n = 100.0
        k_n = 0
        evidence.append("n = 100 (prior fallback: evidence.list_size was absent)")

    L_raw = _extract_evidence_value(finding, "iteration_hint")
    if L_raw is not None and L_raw > 0:
        L = float(L_raw)
        k_L = 1
        L_is_known = True
        evidence.append(f"L = {int(L)} (read from Finding evidence.iteration_hint)")
    else:
        L = 100.0
        k_L = 0
        L_is_known = False
        evidence.append("L = 100 (prior fallback: evidence.iteration_hint was absent)")

    # Hit rate h: always 0.5 unless explicitly provided via supported interface
    if hit_rate_override is not None:
        h = float(hit_rate_override)
        evidence.append(f"h = {h:.2f} (supplied via explicit interface override)")
    else:
        h = 0.5
        evidence.append("h = 0.5 (prior fallback: hit rate is not statically known)")

    # 3. Calculate per-iteration overhead: w = w_loop + 25 * simple_stmts + 150 * unknown_calls
    simple_stmts = _extract_int_feature(feature_vector, "simple_stmts", 0)
    unknown_calls = _extract_int_feature(feature_vector, "unknown_calls", 0)
    w = w_loop + 25.0 * simple_stmts + 150.0 * unknown_calls
    evidence.append(
        f"w = w_loop ({w_loop:.3f} ns) + 25 * simple_stmts ({simple_stmts}) + 150 * unknown_calls ({unknown_calls}) = {w:.3f} ns"
    )

    # 4. Cost model evaluation
    n_eff = calc_n_eff(n=n, h=h)
    t_orig = calc_t_orig(n_eff=n_eff, L=L, c_l=c_l, w=w)
    t_cand = calc_t_cand(n=n, L=L, c_b=c_b, c_h=c_h, w=w)
    s_est = calc_speedup(t_orig=t_orig, t_cand=t_cand)
    l_star = calc_l_star(n=n, n_eff=n_eff, c_b=c_b, c_l=c_l, c_h=c_h)
    g = calc_gain(speedup=s_est)

    evidence.append(
        f"Cost model: n_eff = {n_eff:.2f}, T_orig = {t_orig:.1f} ns, T_cand = {t_cand:.1f} ns, "
        f"S_est = {s_est:.2f}, L_star = {l_star:.2f}"
    )
    evidence.append(f"Optimization gain g = {g:.4f} (log2(S_est)/log2(16) clipped to [0, 1])")

    # 5. Safety veto check
    safety_status = _extract_safety_status(finding)
    if safety_status == "unsafe":
        V = 0.0
        veto_reason = _get_field(finding, "veto_reason") or "Finding is flagged as unsafe"
        evidence.append(f"Safety veto applied (V = 0): {veto_reason}. Score forced to 0, candidate not allowed.")
    else:
        V = 1.0

    requires_review = (safety_status == "needs_review")
    if requires_review:
        evidence.append("Safety marked as 'needs_review': setting requires_review=True and applying 0.20 soft risk.")

    # 6. Soft risks evaluation
    applied_risks, rho = evaluate_soft_risks(
        finding=finding,
        feature_vector=feature_vector,
        safety_status=safety_status,
        custom_soft_risks=custom_soft_risks,
    )
    if applied_risks:
        for r_name, r_val in applied_risks:
            evidence.append(f"Soft risk applied: {r_name} (r = {r_val:.2f})")
        evidence.append(f"Combined risk rho = {rho:.4f} (min(0.6, 1 - prod(1 - r_j)))")
    else:
        evidence.append("No soft risks applied (rho = 0.0000)")

    # 7. Confidence kappa calculation
    k_h = 0.0
    k_w = 1.0 if unknown_calls == 0 else 0.0
    kappa = 0.35 * k_n + 0.30 * k_L + 0.15 * k_h + 0.20 * k_w
    evidence.append(
        f"Confidence kappa = 0.35*k_n({k_n}) + 0.30*k_L({k_L}) + 0.15*k_h({int(k_h)}) + 0.20*k_w({int(k_w)}) = {kappa:.4f}"
    )

    # 8. Calculate opportunity score
    # OS = 100 * V * g * (0.5 + 0.5 * kappa) * (1 - rho)
    if V == 0.0:
        opportunity_score = 0.0
    else:
        opportunity_score = 100.0 * V * g * (0.5 + 0.5 * kappa) * (1.0 - rho)

    # 9. Suppression check: S_est < 1.25 or (L is known and L < L_star)
    suppression_reasons: list[str] = []
    if s_est < 1.25:
        suppression_reasons.append(f"estimated speedup {s_est:.2f} is below 1.25 threshold")
    if L_is_known and L < l_star:
        suppression_reasons.append(f"known iteration count L ({int(L)}) is below break-even threshold L* ({l_star:.2f})")

    suppressed = len(suppression_reasons) > 0
    for sr in suppression_reasons:
        evidence.append(f"Suppressed: {sr}")

    # 10. Bucket determination
    if V == 0.0:
        bucket = "Hidden"
        evidence.append("Final Bucket = Hidden (due to safety veto)")
    elif suppressed:
        bucket = "Hidden"
        reasons_str = "; ".join(suppression_reasons)
        evidence.append(f"Final Bucket = Hidden (due to suppression: {reasons_str})")
    elif opportunity_score < 10.0:
        bucket = "Hidden"
        evidence.append(f"Final Bucket = Hidden (score {opportunity_score:.1f} < 10)")
    elif opportunity_score >= 60.0:
        bucket = "High"
        evidence.append(f"Final Bucket = High (score {opportunity_score:.1f} >= 60)")
    elif opportunity_score >= 30.0:
        bucket = "Medium"
        evidence.append(f"Final Bucket = Medium (30 <= score {opportunity_score:.1f} < 60)")
    else:
        bucket = "Low"
        evidence.append(f"Final Bucket = Low (10 <= score {opportunity_score:.1f} < 30)")

    evidence.append(f"Final Opportunity Score = {opportunity_score:.2f}")

    return ScorerV1Result(
        opportunity_score=round(opportunity_score, 4),
        bucket=bucket,
        score_kind="rule_based",
        model_version="rules-v1",
        evidence=evidence,
        requires_review=requires_review,
        s_est=s_est,
        l_star=l_star,
        n_eff=n_eff,
        gain=g,
        kappa=kappa,
        rho=rho,
        vetoed=(V == 0.0),
        suppressed=suppressed,
    )
