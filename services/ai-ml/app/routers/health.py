"""GET /health — service health-check router."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

from app.config import settings
from app.schemas.models import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health() -> HealthResponse:
    """
    Returns service liveness and current mode.
    In MOCK mode, `mode` field is 'mock' so Member 3 can detect it.
    """
    ml_model_loaded = Path(settings.ml_model_path).exists()

    return HealthResponse(
        service_version=settings.service_version,
        status="ok",
        mode=settings.greencode_mode,
        ml_model_loaded=ml_model_loaded,
    )
