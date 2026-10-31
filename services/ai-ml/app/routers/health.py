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
    Reports ml_model_loaded=True if a trained model exists, or False if operating
    on the baseline fallback (rule-based detector).
    """
    model_path = Path(settings.ml_model_path)
    if not model_path.is_absolute() and not model_path.exists():
        service_dir = Path(__file__).resolve().parent.parent
        model_path = service_dir / settings.ml_model_path
    ml_model_loaded = model_path.is_file()

    return HealthResponse(
        service_version=settings.service_version,
        status="ok",
        mode=settings.greencode_mode,
        ml_model_loaded=ml_model_loaded,
    )
