"""
scikit-learn ML model wrapper — secondary detection path.

Baseline fallback design:
Activated only when:
  1. Rule confidence is ambiguous (< 0.6 and no veto), AND
  2. A trained .joblib artefact exists at ML_MODEL_PATH.

If no trained artefact exists (default un-trained state), this module is a no-op
and the detector falls back safely to the deterministic rule-based engine (detector/rules.py)
with confidence_kind="rule_based" without raising an error.

HARD RULE: safety vetoes from rules.py are NEVER overridden here.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

ARTIFACT_FORMAT_VERSION = "greencode-detector-artifact-v1"
RUNTIME_FEATURE_SCHEMA = (
    "cyclomatic_complexity",
    "loop_depth",
    "has_nested_loops",
    "repeated_calls_in_loop",
    "large_alloc_in_loop",
    "has_unsafe_eval",
    "has_side_effects",
    "loc",
)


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
    """Thin wrapper around a persisted scikit-learn pipeline."""

    def __init__(self, model_path: str) -> None:
        self._path = resolve_model_path(model_path)
        self._model: Optional[Any] = None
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
            if artifact.get("feature_schema_version") != "runtime-ast-v1":
                logger.warning("Model feature schema version is not approved for runtime; rule baseline remains active.")
                return False
            if artifact.get("evaluation_gate_passed") is not True:
                logger.info("Model evaluation gate is not passed; rule baseline remains active.")
                return False
            if tuple(artifact.get("feature_schema", ())) != RUNTIME_FEATURE_SCHEMA:
                logger.warning("Model feature schema does not match runtime; rule baseline remains active.")
                return False
            model = artifact.get("model")
            if model is None or getattr(model, "n_features_in_", None) != len(RUNTIME_FEATURE_SCHEMA):
                logger.warning("Model feature dimension does not match runtime; rule baseline remains active.")
                return False
            self._model = model
            self._loaded = True
            logger.info("ML detector model loaded successfully from %s", self._path)
            return True
        except Exception as exc:
            logger.error("Failed to load ML model from %s: %s; using rule-based baseline fallback.", self._path, exc)
            return False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def predict_proba(self, feature_vector: list[float]) -> float:
        """
        Return probability of the sample being an inefficiency opportunity.
        value_kind for this output: 'predicted'.
        """
        if not self._loaded or self._model is None:
            raise RuntimeError("Model not loaded; baseline fallback should have been used.")
        if len(feature_vector) != len(RUNTIME_FEATURE_SCHEMA):
            raise ValueError(
                f"Expected {len(RUNTIME_FEATURE_SCHEMA)} runtime features, got {len(feature_vector)}."
            )
        import numpy as np  # noqa: PLC0415
        X = np.array([feature_vector])
        proba = self._model.predict_proba(X)
        # Assumes binary classifier: class 1 = "is opportunity"
        return float(proba[0, 1])
