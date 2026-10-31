"""POST /detect — opportunity detection router."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.schemas.models import DetectRequest, DetectResponse

router = APIRouter(prefix="/detect", tags=["detect"])


@router.post("", response_model=DetectResponse)
async def detect(request: DetectRequest) -> DetectResponse:
    """
    Detect inefficiency opportunities in a code feature vector.

    In MOCK mode: returns a fixed, correctly-shaped sample response.
    In LIVE mode: runs the detector pipeline (using DETECTOR_COMPLEXITY_THRESHOLD
    and DETECTOR_LOOP_DEPTH_THRESHOLD). If no trained ML model artefact exists at ML_MODEL_PATH,
    the pipeline safely uses rule-based detection as a documented baseline fallback.
    """
    if settings.greencode_mode == "mock":
        from mock.responses import mock_detect
        return mock_detect(features=request.features)

    if request.features is None:
        raise HTTPException(status_code=400, detail="Field 'features' is required for live detection.")

    from detector.pipeline import DetectorPipeline
    pipeline = DetectorPipeline(settings=settings)
    return pipeline.run(request.features)
