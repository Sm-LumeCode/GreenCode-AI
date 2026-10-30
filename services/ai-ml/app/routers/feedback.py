"""POST /feedback — opt-in feedback logging router."""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.schemas.models import FeedbackRequest, FeedbackResponse

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("", response_model=FeedbackResponse)
async def feedback(request: FeedbackRequest) -> FeedbackResponse:
    """
    Log developer Accept/Reject decision.

    HARD RULES:
    - Nothing is stored unless consent=True.
    - Only SHA-256 hash of code + anonymised features are stored.
    - Raw source code, file paths, symbol names are NEVER stored.

    MOCK mode: acknowledges but does not persist.
    """
    if settings.greencode_mode == "mock":
        from mock.responses import mock_feedback
        return mock_feedback()

    from feedback.logger import FeedbackLogger
    logger = FeedbackLogger(settings=settings)
    return logger.log(request)
