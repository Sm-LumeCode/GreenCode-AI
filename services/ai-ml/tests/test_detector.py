"""Tests for detector rules and pipeline."""
from __future__ import annotations

from typing import Any
import pytest

from app.config import Settings
from app.schemas.models import CodeFeatureVector, SourceRange
from detector.pipeline import DetectorPipeline
from detector.pipeline import _to_feature_vector
from detector.rules import evaluate_rules
from detector.model import (
    ARTIFACT_FORMAT_VERSION,
    MLDetectorModel,
    RUNTIME_FEATURE_SCHEMA,
    resolve_model_path,
)


def _make_features(**overrides: Any) -> CodeFeatureVector:
    defaults: dict[str, Any] = dict(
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


class TestDetectorPipelineFallbackAndThresholds:
    def test_runtime_vector_order_matches_declared_artifact_schema(self):
        features = _make_features(
            cyclomatic_complexity=7, loop_depth=2, has_nested_loops=True,
            repeated_calls_in_loop=True, large_alloc_in_loop=False,
            has_unsafe_eval=False, has_side_effects=True, loc=40,
        )
        assert len(_to_feature_vector(features)) == len(RUNTIME_FEATURE_SCHEMA)
        assert _to_feature_vector(features) == [7.0, 2.0, 1.0, 1.0, 0.0, 0.0, 1.0, 40.0]

    def test_relative_model_path_resolves_under_service_root(self, monkeypatch, tmp_path):
        from detector import model as model_module
        service_root = tmp_path / "ai-ml"
        service_root.mkdir()
        monkeypatch.setattr(model_module, "__file__", str(service_root / "detector" / "model.py"))
        resolved = resolve_model_path("models/model.joblib")
        assert resolved == (service_root / "models" / "model.joblib").resolve()

    def test_training_and_runtime_default_model_paths_match(self):
        from app.config import Settings
        from detector.train import MODELS_DIR
        configured = resolve_model_path(Settings.model_construct().ml_model_path)
        assert configured == (MODELS_DIR / "ml_detector_v1.joblib").resolve()

    def test_unversioned_model_artifact_is_not_loaded(self, tmp_path):
        artifact_path = tmp_path / "legacy.joblib"
        artifact_path.write_bytes(b"legacy")
        model = MLDetectorModel(str(artifact_path))
        model.load()
        assert model.is_loaded is False

    def test_incompatible_feature_schema_artifact_is_not_loaded(self, tmp_path, monkeypatch):
        from detector import model as model_module
        artifact_path = tmp_path / "model.joblib"
        artifact_path.write_bytes(b"fixture")

        class Estimator:
            n_features_in_ = len(RUNTIME_FEATURE_SCHEMA)

        artifact = {
            "artifact_format": ARTIFACT_FORMAT_VERSION,
            "adopted": True,
            "feature_schema": ("n", "L", "hit_rate"),
            "model": Estimator(),
        }
        monkeypatch.setattr(model_module, "_SKLEARN_AVAILABLE", True)
        monkeypatch.setattr(model_module.joblib, "load", lambda _: artifact)
        model = MLDetectorModel(str(artifact_path))
        assert model.load() is False
        assert model.is_loaded is False

    def test_pipeline_fallback_when_model_file_does_not_exist(self):
        """When ML_MODEL_PATH does not exist, pipeline falls back to rule-based detection safely."""
        settings = Settings(
            GREENCODE_MODE="live",
            ML_MODEL_PATH="./ml_models/non_existent_detector.joblib",
        )
        pipeline = DetectorPipeline(settings=settings)
        assert pipeline._ml_model.is_loaded is False

        f = _make_features(loop_depth=2, has_nested_loops=True)
        resp = pipeline.run(f)
        assert resp.is_opportunity is True
        assert resp.pattern == "R-LOOP-NESTED"
        assert resp.confidence_kind == "rule_based"

    def test_pipeline_uses_configured_thresholds(self):
        """Detector thresholds from settings are honored in live mode."""
        # Standard threshold is 10. With threshold=15, CC=12 should NOT fire.
        custom_settings = Settings(
            GREENCODE_MODE="live",
            DETECTOR_COMPLEXITY_THRESHOLD=15,
            DETECTOR_LOOP_DEPTH_THRESHOLD=5,
        )
        pipeline = DetectorPipeline(settings=custom_settings)
        f = _make_features(cyclomatic_complexity=12, loop_depth=3, has_nested_loops=True)
        resp = pipeline.run(f)
        # Neither rule should fire because thresholds are 15 and 5
        assert resp.is_opportunity is False

        # Lower threshold to 11
        lower_settings = Settings(
            GREENCODE_MODE="live",
            DETECTOR_COMPLEXITY_THRESHOLD=11,
            DETECTOR_LOOP_DEPTH_THRESHOLD=5,
        )
        pipeline_lower = DetectorPipeline(settings=lower_settings)
        resp_lower = pipeline_lower.run(f)
        assert resp_lower.is_opportunity is True
        assert resp_lower.pattern == "R-COMPLEXITY-HIGH"


class TestRuntimeV2SchemaHandling:
    def test_extended_16_feature_schema_ordering(self):
        from detector.model import EXTENDED_FEATURE_SCHEMA
        from features.runtime_features import (
            EXTENDED_FEATURE_SCHEMA as RF_EXTENDED,
            extract_extended_feature_vector,
            to_extended_feature_array,
        )

        assert EXTENDED_FEATURE_SCHEMA == RF_EXTENDED
        assert len(EXTENDED_FEATURE_SCHEMA) == 16
        vec_dict = extract_extended_feature_vector(
            original_code="def f(xs):\n    for x in xs:\n        if x in xs:\n            return True\n    return False\n",
            candidate_code="def f(xs):\n    s = set(xs)\n    for x in xs:\n        if x in s:\n            return True\n    return False\n",
            pattern="PY-MEM-001",
        )
        assert tuple(vec_dict.keys()) == EXTENDED_FEATURE_SCHEMA
        arr = to_extended_feature_array(vec_dict)
        assert len(arr) == 16

    def test_model_rejects_missing_dict_features_and_wrong_length(self, tmp_path, monkeypatch):
        from detector import model as model_module
        from detector.model import EXTENDED_FEATURE_SCHEMA

        artifact_path = tmp_path / "ext_model.joblib"
        artifact_path.write_bytes(b"fixture")

        class Estimator:
            n_features_in_ = 16
            def predict_proba(self, X):
                return [[0.2, 0.8]]

        artifact = {
            "artifact_format": ARTIFACT_FORMAT_VERSION,
            "adopted": True,
            "evaluation_gate_passed": True,
            "feature_schema_version": "runtime-v2",
            "feature_schema": EXTENDED_FEATURE_SCHEMA,
            "classifier_model": Estimator(),
        }
        monkeypatch.setattr(model_module, "_SKLEARN_AVAILABLE", True)
        monkeypatch.setattr(model_module.joblib, "load", lambda _: artifact)
        model = MLDetectorModel(str(artifact_path))
        assert model.load() is True
        with pytest.raises(ValueError, match="Expected 16 features"):
            model.predict_proba([1.0] * 8)
        with pytest.raises(ValueError, match="Missing required features"):
            model.predict_proba({"cyclomatic_complexity": 1.0})

    def test_pipeline_fails_closed_on_runtime_v2_model(self, tmp_path, monkeypatch):
        from detector import model as model_module
        from detector.model import EXTENDED_FEATURE_SCHEMA

        artifact_path = tmp_path / "ext_model.joblib"
        artifact_path.write_bytes(b"fixture")

        class Estimator:
            n_features_in_ = 16
            def predict_proba(self, X):
                raise AssertionError("Should not be called with 8-feature CodeFeatureVector")

        artifact = {
            "artifact_format": ARTIFACT_FORMAT_VERSION,
            "adopted": True,
            "evaluation_gate_passed": True,
            "feature_schema_version": "runtime-v2",
            "feature_schema": EXTENDED_FEATURE_SCHEMA,
            "classifier_model": Estimator(),
        }
        monkeypatch.setattr(model_module, "_SKLEARN_AVAILABLE", True)
        monkeypatch.setattr(model_module.joblib, "load", lambda _: artifact)
        settings = Settings(
            GREENCODE_MODE="live",
            ML_MODEL_PATH=str(artifact_path),
            DETECTOR_COMPLEXITY_THRESHOLD=11,
            DETECTOR_LOOP_DEPTH_THRESHOLD=5,
        )
        pipeline = DetectorPipeline(settings=settings)
        assert pipeline.ml_model.is_loaded is True
        f = _make_features(cyclomatic_complexity=12, loop_depth=3, has_nested_loops=True)
        resp = pipeline.run(f)
        assert resp.is_opportunity is True
        assert resp.pattern == "R-COMPLEXITY-HIGH"
        assert resp.confidence_kind == "rule_based"
