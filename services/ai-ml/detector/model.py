"""
scikit-learn ML model wrapper — secondary detection and benefit estimation path.

Baseline fallback design:
Activated only when:
  1. A trained .joblib artefact exists at ML_MODEL_PATH and passes format/gate validation.
  2. For detection: rule confidence is ambiguous (< 0.6 and no veto).

Supports dual model architecture:
  - Model 1: Opportunity Classifier (is_worthwhile_optimization)
  - Model 2: Optimization Benefit Regressor (runtime_improvement_pct)

If no trained artefact exists, safely falls back to deterministic rule-based
detection without raising an error.

HARD RULE: safety vetoes from rules.py are NEVER overridden here.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

logger = logging.getLogger(__name__)

ARTIFACT_FORMAT_VERSION = "greencode-detector-artifact-v1"
APPROVED_SCHEMA_VERSIONS = ("runtime-ast-v1", "runtime-v2")

BASELINE_RUNTIME_FEATURE_SCHEMA = (
    "cyclomatic_complexity",
    "loop_depth",
    "has_nested_loops",
    "repeated_calls_in_loop",
    "large_alloc_in_loop",
    "has_unsafe_eval",
    "has_side_effects",
    "loc",
)

EXTENDED_FEATURE_SCHEMA = (
    "cyclomatic_complexity",
    "loop_depth",
    "has_nested_loops",
    "repeated_calls_in_loop",
    "large_alloc_in_loop",
    "has_unsafe_eval",
    "has_side_effects",
    "loc",
    "has_membership_test",
    "has_container_conversion",
    "candidate_loc",
    "candidate_complexity",
    "delta_loc",
    "delta_complexity",
    "delta_loop_depth",
    "pattern_code",
)

RUNTIME_FEATURE_SCHEMA = BASELINE_RUNTIME_FEATURE_SCHEMA


def resolve_model_path(model_path: str) -> Path:
    """Resolve relative artifact paths consistently from cwd or service root."""
    path = Path(model_path)
    if path.is_absolute() or path.exists():
        return path.resolve()
    service_dir = Path(__file__).resolve().parent.parent
    return (service_dir / path).resolve()


joblib: Any
try:
    import joblib
    import numpy as np
    from sklearn.pipeline import Pipeline as SKPipeline
    _SKLEARN_AVAILABLE = True
except ImportError:
    joblib = None
    _SKLEARN_AVAILABLE = False


class MLDetectorModel:
    """Thin wrapper around persisted scikit-learn models (classifier + regressor)."""

    def __init__(self, model_path: str) -> None:
        self._path = resolve_model_path(model_path)
        self._model: Optional[Any] = None
        self._regressor: Optional[Any] = None
        self._feature_schema: Tuple[str, ...] = RUNTIME_FEATURE_SCHEMA
        self._feature_schema_version: str = "runtime-ast-v1"
        self._loaded = False

    def load(self) -> bool:
        """
        Attempt to load the model artefact. Returns True if successful.
        If no artefact exists, safely falls back to rule-only baseline detection.
        """
        if not _SKLEARN_AVAILABLE:
            logger.warning("scikit-learn/joblib not installed; ML model disabled (rule-only baseline active).")
            return False
        if not self._path.exists():
            logger.info("No ML model artefact at %s; using rule-based baseline fallback.", self._path)
            return False
        try:
            artifact = joblib.load(self._path)
            if not isinstance(artifact, dict):
                logger.warning("Ignoring legacy or unversioned model artifact; rule baseline remains active.")
                return False
            if artifact.get("artifact_format") != ARTIFACT_FORMAT_VERSION:
                logger.warning("Ignoring model artifact with unsupported format; rule baseline remains active.")
                return False
            if artifact.get("adopted") is not True:
                logger.info("Model artifact is not adopted; rule baseline remains active.")
                return False

            schema_ver = str(artifact.get("feature_schema_version", ""))
            if schema_ver not in APPROVED_SCHEMA_VERSIONS:
                logger.warning("Model feature schema version '%s' is not approved; rule baseline remains active.", schema_ver)
                return False

            if artifact.get("evaluation_gate_passed") is not True:
                logger.info("Model evaluation gate is not passed; rule baseline remains active.")
                return False

            schema = tuple(artifact.get("feature_schema", ()))
            if schema not in (BASELINE_RUNTIME_FEATURE_SCHEMA, EXTENDED_FEATURE_SCHEMA):
                logger.warning("Model feature schema does not match approved schemas; rule baseline remains active.")
                return False

            model = artifact.get("classifier_model") or artifact.get("model")
            if model is None:
                logger.warning("Model artifact contains no classifier estimator; rule baseline remains active.")
                return False

            expected_len = len(schema)
            n_in = getattr(model, "n_features_in_", None)
            if n_in is not None and n_in != expected_len:
                logger.warning("Model feature dimension (%d) does not match schema (%d); rule baseline remains active.", n_in, expected_len)
                return False

            self._model = model
            self._regressor = artifact.get("regressor_model")
            self._feature_schema = schema
            self._feature_schema_version = schema_ver
            self._loaded = True
            logger.info("ML detector model loaded successfully from %s (schema: %s, features: %d)", self._path, schema_ver, expected_len)
            return True
        except Exception as exc:
            logger.error("Failed to load ML model from %s: %s; using rule-based baseline fallback.", self._path, exc)
            return False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    @property
    def is_regressor_loaded(self) -> bool:
        return self._loaded and (self._regressor is not None)

    @property
    def feature_schema(self) -> Tuple[str, ...]:
        return self._feature_schema

    @property
    def feature_schema_version(self) -> str:
        return self._feature_schema_version

    def _prepare_vector(self, feature_vector: Union[List[float], Dict[str, float]]) -> List[float]:
        """Validate and align input feature vector strictly against active model schema."""
        if isinstance(feature_vector, dict):
            missing = [k for k in self._feature_schema if k not in feature_vector]
            if missing:
                raise ValueError(
                    f"Missing required features for schema '{self._feature_schema_version}': {missing}."
                )
            return [float(feature_vector[k]) for k in self._feature_schema]

        if len(feature_vector) != len(self._feature_schema):
            raise ValueError(
                f"Expected {len(self._feature_schema)} features for schema '{self._feature_schema_version}', got {len(feature_vector)}."
            )
        return [float(x) for x in feature_vector]

    def predict_proba(self, feature_vector: Union[List[float], Dict[str, float]]) -> float:
        """
        Return probability of the sample being a worthwhile optimization opportunity.
        value_kind: 'predicted'.
        """
        if not self._loaded or self._model is None:
            raise RuntimeError("Model not loaded; baseline fallback should have been used.")
        aligned = self._prepare_vector(feature_vector)
        import numpy as np  # noqa: PLC0415
        X = np.array([aligned])
        proba = self._model.predict_proba(X)
        # Class 1 = "is worthwhile optimization"
        return float(proba[0, 1])

    def predict_benefit(self, feature_vector: Union[List[float], Dict[str, float]]) -> Optional[float]:
        """
        Return predicted runtime improvement percentage (Model 2).
        Positive = expected speedup percentage, Negative = expected regression.
        Returns None if regressor is not loaded.
        """
        if not self.is_regressor_loaded or self._regressor is None:
            return None
        aligned = self._prepare_vector(feature_vector)
        import numpy as np  # noqa: PLC0415
        X = np.array([aligned])
        pred = self._regressor.predict(X)
        return round(float(pred[0]), 2)
