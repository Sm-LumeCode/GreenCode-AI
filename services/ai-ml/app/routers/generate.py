"""POST /generate — LLM optimization candidate generation router."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.schemas.models import CandidateResponse, GenerateRequest

router = APIRouter(prefix="/generate", tags=["generate"])


@router.post("", response_model=CandidateResponse)
async def generate(request: GenerateRequest) -> CandidateResponse:
    """
    Generate an optimized candidate patch via the configured LLM provider.

    HARD RULES enforced here:
    - origin and provider are ALWAYS set by our code, never from model output.
    - Demo candidates always carry label='Demo Candidate'.
    - Non-JSON model responses → ProviderError (no fabricated fallback).

    MOCK mode: returns a fixed Demo Candidate response.
    LIVE mode: uses the provider specified in request, falling back to LLM_PROVIDER from config.
    """
    provider_name = request.provider or (
        settings.llm_provider if settings.greencode_mode == "live" else "demo"
    )

    if settings.greencode_mode == "mock":
        from mock.responses import mock_generate
        return mock_generate(
            opportunity_id=request.opportunity_id,
            provider=provider_name,
        )

    from generation.providers.base import ProviderError
    from generation.providers.factory import get_provider
    try:
        provider = get_provider(provider_name, settings=settings)
        return await provider.generate(request)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Generation failed: {exc}") from exc
