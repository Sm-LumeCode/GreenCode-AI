"""
Rule-based opportunity detector — primary detection path.

Rules are pure typed functions; no ML model, fully auditable.
Safety vetoes (R-UNSAFE-EVAL, R-SIDE-EFFECT) are absolute and
cannot be overridden by any ML model.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional

from app.schemas.models import CodeFeatureVector


@dataclass(frozen=True)
class RuleResult:
    fired: bool
    pattern: Optional[str]
    confidence: float   # 0-1 heuristic; value_kind = "rule_based" (i.e. predicted)
    safety_vetoed: bool
    veto_reason: Optional[str]


# ─────────────────────────────────────────────────────────────
#  Individual rule functions
# ─────────────────────────────────────────────────────────────

def rule_unsafe_eval(f: CodeFeatureVector) -> Optional[RuleResult]:
    """R-UNSAFE-EVAL: safety veto — absolute, cannot be overridden."""
    if f.has_unsafe_eval:
        return RuleResult(
            fired=True,
            pattern="R-UNSAFE-EVAL",
            confidence=1.0,
            safety_vetoed=True,
            veto_reason="eval()/exec() detected in candidate scope.",
        )
    return None


def rule_side_effect(f: CodeFeatureVector) -> Optional[RuleResult]:
    """R-SIDE-EFFECT: safety veto — absolute, cannot be overridden."""
    if f.has_side_effects:
        return RuleResult(
            fired=True,
            pattern="R-SIDE-EFFECT",
            confidence=1.0,
            safety_vetoed=True,
            veto_reason="I/O or DB mutation detected in candidate scope.",
        )
    return None


def rule_nested_loop(
    f: CodeFeatureVector, threshold: int = 2
) -> Optional[RuleResult]:
    """R-LOOP-NESTED: nested loop depth ≥ threshold."""
    if f.loop_depth >= threshold and f.has_nested_loops:
        conf = min(0.5 + (f.loop_depth - threshold) * 0.15, 0.95)
        return RuleResult(
            fired=True,
            pattern="R-LOOP-NESTED",
            confidence=conf,
            safety_vetoed=False,
            veto_reason=None,
        )
    return None


def rule_high_complexity(
    f: CodeFeatureVector, threshold: int = 10
) -> Optional[RuleResult]:
    """R-COMPLEXITY-HIGH: cyclomatic complexity ≥ threshold (radon-aligned)."""
    if f.cyclomatic_complexity >= threshold:
        conf = min(0.45 + (f.cyclomatic_complexity - threshold) * 0.05, 0.90)
        return RuleResult(
            fired=True,
            pattern="R-COMPLEXITY-HIGH",
            confidence=conf,
            safety_vetoed=False,
            veto_reason=None,
        )
    return None


def rule_repeated_call(f: CodeFeatureVector) -> Optional[RuleResult]:
    """R-REPEATED-CALL: same expensive call inside a loop body."""
    if f.repeated_calls_in_loop:
        return RuleResult(
            fired=True,
            pattern="R-REPEATED-CALL",
            confidence=0.75,
            safety_vetoed=False,
            veto_reason=None,
        )
    return None


def rule_memory_alloc(f: CodeFeatureVector) -> Optional[RuleResult]:
    """R-MEMORY-ALLOC: large allocation inside hot loop."""
    if f.large_alloc_in_loop:
        return RuleResult(
            fired=True,
            pattern="R-MEMORY-ALLOC",
            confidence=0.70,
            safety_vetoed=False,
            veto_reason=None,
        )
    return None


# ─────────────────────────────────────────────────────────────
#  Rule runner
# ─────────────────────────────────────────────────────────────

def evaluate_rules(
    features: CodeFeatureVector,
    complexity_threshold: int = 10,
    loop_depth_threshold: int = 2,
) -> RuleResult:
    """
    Run all rules in priority order.
    Safety vetoes fire first and short-circuit evaluation.
    Returns the highest-confidence non-veto result if no veto fires.
    """
    # 1. Safety vetoes (absolute — checked first)
    for veto_rule in (rule_unsafe_eval, rule_side_effect):
        result = veto_rule(features)
        if result:
            return result

    # 2. Opportunity rules (highest confidence wins)
    opportunity_rules: list[Callable[[CodeFeatureVector], Optional[RuleResult]]] = [
        lambda f: rule_nested_loop(f, threshold=loop_depth_threshold),
        rule_repeated_call,
        rule_memory_alloc,
        lambda f: rule_high_complexity(f, threshold=complexity_threshold),
    ]
    best: Optional[RuleResult] = None
    for rule_fn in opportunity_rules:
        result = rule_fn(features)
        if result and (best is None or result.confidence > best.confidence):
            best = result

    if best:
        return best

    return RuleResult(
        fired=False,
        pattern=None,
        confidence=0.0,
        safety_vetoed=False,
        veto_reason=None,
    )
