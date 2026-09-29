"""
ML Optimization Opportunity Detector using Scikit-Learn
"""

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from greencode.core.interfaces import OptimizationDetector
from greencode.core.types import (
    CodeFeatureVector,
    DetectionResult,
    OptimizationCategory,
    Priority,
)


class MLOptimizationDetector(OptimizationDetector):
    """Supervised ML Detector predicting code optimization opportunities."""

    def __init__(self):
        self.model = RandomForestClassifier(n_estimators=50, random_state=42)
        self.is_trained = False
        self._initialize_baseline_model()

    def _initialize_baseline_model(self):
        """Train an initial supervised model on synthetic seed dataset representing AST patterns."""
        # Feature columns:
        # [complexity, loop_depth, nested_loops, function_calls, memory_allocs, io_ops, db_calls, loc, repeated_computations, raw_tokens]
        X_train = np.array([
            [2, 0, 0, 1, 0, 0, 0, 5, 0, 10],      # Clean simple code -> No opportunity
            [12, 2, 1, 8, 5, 0, 0, 30, 4, 80],    # High loop depth & repeated comp -> Opportunity
            [15, 3, 2, 15, 10, 2, 0, 50, 8, 150], # Inefficient nested loops -> Opportunity
            [4, 1, 0, 2, 1, 0, 0, 12, 0, 25],     # Normal loop -> No opportunity
            [8, 1, 0, 10, 2, 0, 5, 15, 3, 60],    # Repeated DB/IO in loop -> Opportunity
            [1, 0, 0, 0, 0, 0, 0, 3, 0, 5],       # Minimal code -> No opportunity
        ])
        y_train = np.array([0, 1, 1, 0, 1, 0])  # 1 = Has optimization opportunity

        self.model.fit(X_train, y_train)
        self.is_trained = True

    def _extract_feature_array(self, features: CodeFeatureVector) -> np.ndarray:
        return np.array([[
            features.cyclomatic_complexity,
            features.loop_depth,
            features.nested_loops,
            features.function_calls,
            features.memory_allocations,
            features.io_operations,
            features.db_calls,
            features.code_size_loc,
            features.repeated_computations,
            features.raw_ast_tokens,
        ]])

    def predict_opportunity(self, features: CodeFeatureVector) -> DetectionResult:
        X = self._extract_feature_array(features)
        prob = self.model.predict_proba(X)[0][1]

        # ML prediction threshold
        has_opp = prob > 0.45 or features.repeated_computations > 0 or features.nested_loops > 0 or features.db_calls > 1

        category = OptimizationCategory.GENERAL
        priority = Priority.LOW

        if features.repeated_computations > 0:
            category = OptimizationCategory.REPEATED_COMPUTATION
            priority = Priority.HIGH if prob > 0.6 else Priority.MEDIUM
        elif features.nested_loops > 0:
            category = OptimizationCategory.INEFFICIENT_LOOP
            priority = Priority.HIGH
        elif features.db_calls > 1:
            category = OptimizationCategory.N_PLUS_ONE_QUERY
            priority = Priority.CRITICAL

        reason = (
            f"ML Model predicted probability {prob:.2f}. "
            f"Detected {features.repeated_computations} repeated computations, "
            f"{features.nested_loops} nested loops, loop depth {features.loop_depth}."
        )

        return DetectionResult(
            has_opportunity=has_opp,
            category=category,
            priority=priority,
            confidence=float(prob),
            reason=reason,
        )
