"""GET /health — service health-check router."""
from __future__ import annotations

import json
from pathlib import Path
from fastapi import APIRouter

from app.config import settings
from app.schemas.models import HealthResponse
from detector.model import MLDetectorModel

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health() -> HealthResponse:
    """
    Returns service liveness, mode, provider configuration, and model status.
    In MOCK mode, `mode` field is 'mock' so Member 3 can detect it.
    Reports ml_model_loaded=True only if an adopted, versioned and compatible
    model artifact loads successfully.
    Never leaks API keys or secrets.
    """
    ml_model_loaded = MLDetectorModel(settings.ml_model_path).load()

    # Providers status
    providers = {
        "demo": "configured (local deterministic provider)",
        "groq": "configured (connectivity not checked)" if bool(settings.get_groq_api_key().strip()) else "unconfigured (missing GROQ_API_KEY)",
        "ollama": "configured (connectivity not checked)" if bool(settings.ollama_base_url.strip()) else "unconfigured (missing OLLAMA_BASE_URL)",
    }

    # Calibration version from detector/calibration.json
    service_dir = Path(__file__).resolve().parent.parent
    cal_path = service_dir / "detector" / "calibration.json"
    calibration_version = "uncalibrated"
    if cal_path.is_file():
        try:
            with cal_path.open("r", encoding="utf-8") as fh:
                cal_data = json.load(fh)
                calibration_version = cal_data.get("timestamp", "v1.0")
        except Exception:
            calibration_version = "v1.0"

    model_version = "detector-v1.0" if ml_model_loaded else "rule-baseline-v1.0"

    return HealthResponse(
        service_version=settings.service_version,
        status="ok",
        mode=settings.greencode_mode,
        ml_model_loaded=ml_model_loaded,
        providers=providers,
        model_version=model_version,
        calibration_version=calibration_version,
        ml_adopted=ml_model_loaded,
    )
