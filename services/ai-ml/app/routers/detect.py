"""POST /detect — opportunity detection router."""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.schemas.models import DetectRequest, DetectResponse

router = APIRouter(prefix="/detect", tags=["detect"])


@router.post("", response_model=DetectResponse)
async def detect(request: DetectRequest) -> DetectResponse:
    """
    Detect inefficiency opportunities in a code feature vector.

    In MOCK mode returns a fixed, correctly-shaped sample response.
    In LIVE mode runs the rule-based detector pipeline (+ optional ML model).
    """
    if settings.greencode_mode == "mock":
        from mock.responses import mock_detect
        return mock_detect(features=request.features)

    from detector.pipeline import DetectorPipeline
    pipeline = DetectorPipeline(settings=settings)
    return pipeline.run(request.features)
