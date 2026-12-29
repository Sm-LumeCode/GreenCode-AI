"""
Detector pipeline — orchestrates rules → [optional ML model] → DetectResponse.
Detector pipeline — orchestrates rules → [optional ML models] → DetectResponse.

Decision logic:
  1. Run all rules.
  2. If a safety veto fires → return immediately (ML cannot override).
  3. If a non-veto rule fires with confidence ≥ 0.6 → return rule result.
  4. If rule confidence < 0.6 AND ML model is loaded → augment with ML prob.
  5. If no rule fires → is_opportunity = False.
  6. Exposes predict_benefit() for regression benefit predictions.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Union

from app.config import Settings
from app.schemas.models import (
    CodeFeatureVector,
    DetectResponse,
    MetricValue,
)
from detector.rules import evaluate_rules
from detector.model import BASELINE_RUNTIME_FEATURE_SCHEMA, MLDetectorModel

logger = logging.getLogger(__name__)

_AMBIGUITY_THRESHOLD = 0.6


class DetectorPipeline:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._ml_model = MLDetectorModel(settings.ml_model_path)
        self._ml_model.load()

    @property
    def ml_model(self) -> MLDetectorModel:
        return self._ml_model

    def run(self, features: CodeFeatureVector) -> DetectResponse:
        rule_result = evaluate_rules(
            features,
            complexity_threshold=self._settings.detector_complexity_threshold,
            loop_depth_threshold=self._settings.detector_loop_depth_threshold,
        )

        # Safety veto — absolute; return immediately
        if rule_result.safety_vetoed:
            return DetectResponse(
                service_version=self._settings.service_version,
                file_path=features.file_path,
                symbol=features.symbol,
                pattern=rule_result.pattern,
                is_opportunity=False,  # vetoed → not actionable
                confidence=MetricValue(value=rule_result.confidence, value_kind="predicted"),
                confidence_kind="rule_based",
                safety_vetoed=True,
                veto_reason=rule_result.veto_reason,
                features=features,
            )

        final_confidence = rule_result.confidence
        confidence_kind = "rule_based"
        pattern = rule_result.pattern
        is_opportunity = rule_result.fired

        # ML augmentation — only when rule is ambiguous and active model schema matches
        if (
            rule_result.fired
            and rule_result.confidence < _AMBIGUITY_THRESHOLD
            and self._ml_model.is_loaded
        ):
            if self._ml_model.feature_schema != BASELINE_RUNTIME_FEATURE_SCHEMA:
                missing = [
                    k for k in self._ml_model.feature_schema
                    if k not in BASELINE_RUNTIME_FEATURE_SCHEMA
                ]
                logger.warning(
                    "ML model schema '%s' (%d features) requires features unavailable in CodeFeatureVector %s; "
                    "failing closed to deterministic rule-based fallback.",
                    self._ml_model.feature_schema_version,
                    len(self._ml_model.feature_schema),
                    missing,
                )
            else:
                feature_vec = _to_feature_vector(features)
                ml_prob = self._ml_model.predict_proba(feature_vec)
                # ML can raise confidence but cannot override a veto
                final_confidence = max(rule_result.confidence, ml_prob)
                confidence_kind = "predicted"

        return DetectResponse(
            service_version=self._settings.service_version,
            file_path=features.file_path,
            symbol=features.symbol,
            pattern=pattern,
            is_opportunity=is_opportunity,
            confidence=MetricValue(value=final_confidence, value_kind="predicted"),
            confidence_kind=confidence_kind,  # type: ignore[arg-type]
            safety_vetoed=False,
            veto_reason=None,
            features=features,
        )

    def predict_benefit(self, feature_vector: Union[List[float], Dict[str, float]]) -> Optional[float]:
        """Predicts runtime improvement percentage using the loaded regressor."""
        if not self._ml_model.is_regressor_loaded:
            return None
        return self._ml_model.predict_benefit(feature_vector)


def _to_feature_vector(f: CodeFeatureVector) -> list[float]:
    """Convert a CodeFeatureVector to a flat numeric array for sklearn."""
    return [
        float(f.cyclomatic_complexity),
        float(f.loop_depth),
        float(f.has_nested_loops),
        float(f.repeated_calls_in_loop),
        float(f.large_alloc_in_loop),
        float(f.has_unsafe_eval),
        float(f.has_side_effects),
        float(f.loc),
    ]
