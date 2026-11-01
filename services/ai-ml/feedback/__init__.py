"""
Feedback module — consent-gated telemetry and developer decision logging.
"""
from feedback.logger import FeedbackLogger
from feedback.schema import (
    CandidateFeedbackInfo,
    ConsentFlags,
    EnergyFeedbackInfo,
    FeedbackEventV1,
    compute_code_hash,
)
from feedback.export_csv import export_feedback_to_csv

__all__ = [
    "FeedbackLogger",
    "FeedbackEventV1",
    "CandidateFeedbackInfo",
    "EnergyFeedbackInfo",
    "ConsentFlags",
    "compute_code_hash",
    "export_feedback_to_csv",
]

