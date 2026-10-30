"""Tests for detector rules and pipeline."""
from __future__ import annotations

import pytest

from app.schemas.models import CodeFeatureVector, SourceRange
from detector.rules import evaluate_rules


def _make_features(**overrides) -> CodeFeatureVector:
    defaults = dict(
        file_path="test.py",
        symbol="fn",
        language="python",
        cyclomatic_complexity=3,
        loop_depth=1,
        has_nested_loops=False,
        repeated_calls_in_loop=False,
        large_alloc_in_loop=False,
        has_unsafe_eval=False,
        has_side_effects=False,
        loc=20,
        source_range=SourceRange(start_line=1, end_line=20),
    )
    defaults.update(overrides)
    return CodeFeatureVector(**defaults)


class TestSafetyVetoes:
    def test_unsafe_eval_triggers_veto(self):
        f = _make_features(has_unsafe_eval=True)
        result = evaluate_rules(f)
        assert result.safety_vetoed is True
        assert result.pattern == "R-UNSAFE-EVAL"
        assert result.confidence == 1.0

    def test_side_effect_triggers_veto(self):
        f = _make_features(has_side_effects=True)
        result = evaluate_rules(f)
        assert result.safety_vetoed is True
        assert result.pattern == "R-SIDE-EFFECT"

    def test_veto_fires_even_if_also_nested_loop(self):
        """Safety veto must win even when a scoring rule also matches."""
        f = _make_features(has_unsafe_eval=True, has_nested_loops=True, loop_depth=3)
        result = evaluate_rules(f)
        assert result.safety_vetoed is True

    def test_both_vetoes_present_unsafe_eval_wins(self):
        """eval veto is checked first."""
        f = _make_features(has_unsafe_eval=True, has_side_effects=True)
        result = evaluate_rules(f)
        assert result.pattern == "R-UNSAFE-EVAL"


class TestOpportunityRules:
    def test_nested_loop_detected(self):
        f = _make_features(loop_depth=2, has_nested_loops=True)
        result = evaluate_rules(f, loop_depth_threshold=2)
        assert result.fired is True
        assert result.pattern == "R-LOOP-NESTED"
        assert result.safety_vetoed is False

    def test_nested_loop_not_detected_below_threshold(self):
        f = _make_features(loop_depth=1, has_nested_loops=False)
        result = evaluate_rules(f, loop_depth_threshold=2)
        assert result.fired is False

    def test_high_complexity_detected(self):
        f = _make_features(cyclomatic_complexity=12)
        result = evaluate_rules(f, complexity_threshold=10)
        assert result.fired is True
        assert result.pattern == "R-COMPLEXITY-HIGH"

    def test_repeated_call_detected(self):
        f = _make_features(repeated_calls_in_loop=True)
        result = evaluate_rules(f)
        assert result.fired is True
        assert result.pattern == "R-REPEATED-CALL"

    def test_memory_alloc_detected(self):
        f = _make_features(large_alloc_in_loop=True)
        result = evaluate_rules(f)
        assert result.fired is True
        assert result.pattern == "R-MEMORY-ALLOC"

    def test_no_rule_fires_for_clean_code(self):
        f = _make_features()
        result = evaluate_rules(f)
        assert result.fired is False
        assert result.safety_vetoed is False
        assert result.confidence == 0.0

    def test_higher_confidence_wins_among_rules(self):
        """Both nested-loop and high-complexity fire; nested-loop has higher conf."""
        f = _make_features(
            loop_depth=4,
            has_nested_loops=True,
            cyclomatic_complexity=11,
        )
        result = evaluate_rules(f, loop_depth_threshold=2, complexity_threshold=10)
        assert result.pattern == "R-LOOP-NESTED"
