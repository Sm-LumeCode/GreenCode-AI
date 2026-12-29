"""
Unit and integration tests for GreenCode AI Measurement-Driven AIML System.

Tests:
1. Feature extraction & schema versioning (baseline 8 features & extended 16 features).
2. Dataset record integrity, deduplication, and label logic.
3. Opportunity Classifier inference & confidence output.
4. Optimization Benefit Regressor inference & prediction range.
5. Safety veto immutability (ML cannot override safety vetoes).
6. Fallback behavior when model artifacts are absent or invalid.
7. Zero target leakage (pre-execution features only).
"""
from __future__ import annotations

import os
import pathlib
import sys
import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_REPO = _ROOT.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from app.config import Settings
from app.schemas.models import CodeFeatureVector as AIMLCodeFeatureVector, SourceRange as AIMLSourceRange
from detector.model import (
    BASELINE_RUNTIME_FEATURE_SCHEMA,
    EXTENDED_FEATURE_SCHEMA,
    MLDetectorModel,
)
from detector.pipeline import DetectorPipeline
from features.runtime_features import (
    extract_ast_metrics,
    extract_extended_feature_vector,
    to_baseline_feature_array,
    to_extended_feature_array,
)


SAMPLE_LOOP_CODE = """
def find_item(target, items):
    for x in items:
        if x == target:
            return True
    return False
"""

SAMPLE_UNSAFE_CODE = """
def dangerous(user_input):
    return eval(user_input)
"""

SAMPLE_CANDIDATE_CODE = """
def find_item(target, items):
    items_set = set(items)
    return target in items_set
"""


def test_feature_extraction_baseline():
    """Verify 8 baseline AST metrics are correctly extracted."""
    metrics = extract_ast_metrics(SAMPLE_LOOP_CODE)
    assert metrics.loop_depth >= 1
    assert metrics.cyclomatic_complexity >= 2
    assert not metrics.has_unsafe_eval
    assert not metrics.has_side_effects


def test_feature_extraction_unsafe():
    """Verify unsafe eval is detected statically."""
    metrics = extract_ast_metrics(SAMPLE_UNSAFE_CODE)
    assert metrics.has_unsafe_eval is True


def test_extended_features_non_leaking():
    """Verify extended 16-feature vector contains only pre-execution features."""
    feats = extract_extended_feature_vector(
        original_code=SAMPLE_LOOP_CODE,
        candidate_code=SAMPLE_CANDIDATE_CODE,
        pattern="PY-MEM-001",
    )
    assert len(feats) == len(EXTENDED_FEATURE_SCHEMA)
    for key in EXTENDED_FEATURE_SCHEMA:
        assert key in feats
        assert isinstance(feats[key], float)

    # Ensure no runtime/benchmark measurements exist in features (Leakage Prevention)
    forbidden = ["runtime", "speedup", "joules", "energy", "elapsed", "improvement_pct"]
    for k in feats.keys():
        for f in forbidden:
            assert f not in k.lower(), f"Leakage detected: {k}"


def test_ml_model_loading_and_inference():
    """Verify MLDetectorModel loads production dual artifact and runs inference."""
    settings = Settings()
    model = MLDetectorModel(settings.ml_model_path)
    loaded = model.load()
    assert loaded is True
    assert model.is_loaded is True
    assert model.is_regressor_loaded is True

    # Test classification inference
    dummy_feats = [1.0] * len(model.feature_schema)
    proba = model.predict_proba(dummy_feats)
    assert isinstance(proba, float)
    assert 0.0 <= proba <= 1.0

    # Test benefit regression inference
    benefit = model.predict_benefit(dummy_feats)
    assert benefit is not None
    assert isinstance(benefit, float)


def test_pipeline_safety_veto_not_overridden():
    """HARD INVARIANT: ML cannot override safety vetoes from rules.py."""
    settings = Settings()
    pipeline = DetectorPipeline(settings)

    unsafe_vec = AIMLCodeFeatureVector(
        file_path="test.py",
        symbol="dangerous",
        language="python",
        cyclomatic_complexity=1,
        loop_depth=0,
        has_nested_loops=False,
        repeated_calls_in_loop=False,
        large_alloc_in_loop=False,
        has_unsafe_eval=True,  # Safety veto
        has_side_effects=False,
        loc=2,
        source_range=AIMLSourceRange(start_line=1, end_line=2),
    )

    resp = pipeline.run(unsafe_vec)
    assert resp.safety_vetoed is True
    assert resp.is_opportunity is False
    assert resp.confidence_kind == "rule_based"


def test_missing_model_fallback():
    """Verify safe fallback to rule baseline when model path is non-existent."""
    missing_model = MLDetectorModel("non_existent_model_artifact_xyz.joblib")
    assert missing_model.load() is False
    assert missing_model.is_loaded is False
    assert missing_model.is_regressor_loaded is False

    with pytest.raises(RuntimeError):
        missing_model.predict_proba([0.0] * 8)

    assert missing_model.predict_benefit([0.0] * 8) is None
