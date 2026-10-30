"""
scikit-learn ML model wrapper — secondary detection path.

Activated only when:
  1. Rule confidence is ambiguous (< 0.6 and no veto), AND
  2. A trained .joblib artefact exists at ML_MODEL_PATH.

If no artefact exists, this module is a no-op and the
detector falls back gracefully to rule-only output.

HARD RULE: safety vetoes from rules.py are NEVER overridden here.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

try:
    import joblib
    import numpy as np
    from sklearn.pipeline import Pipeline as SKPipeline
    _SKLEARN_AVAILABLE = True
except ImportError:
    _SKLEARN_AVAILABLE = False


class MLDetectorModel:
    """Thin wrapper around a persisted scikit-learn pipeline."""

    def __init__(self, model_path: str) -> None:
        self._path = Path(model_path)
        self._model: Optional[Any] = None
        self._loaded = False

    def load(self) -> bool:
        """Attempt to load the model artefact. Returns True if successful."""
        if not _SKLEARN_AVAILABLE:
            logger.warning("scikit-learn/joblib not installed; ML model disabled.")
            return False
        if not self._path.exists():
            logger.info("No ML model artefact at %s; using rule-only detection.", self._path)
            return False
        try:
            self._model = joblib.load(self._path)
            self._loaded = True
            logger.info("ML detector model loaded from %s", self._path)
            return True
        except Exception as exc:
            logger.error("Failed to load ML model: %s", exc)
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
            raise RuntimeError("Model not loaded.")
        import numpy as np  # noqa: PLC0415
        X = np.array([feature_vector])
        proba = self._model.predict_proba(X)
        # Assumes binary classifier: class 1 = "is opportunity"
        return float(proba[0, 1])
