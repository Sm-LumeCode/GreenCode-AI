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
    """
    if settings.greencode_mode == "mock":
        from mock.responses import mock_generate
        return mock_generate(
            opportunity_id=request.opportunity_id,
            provider=request.provider,
        )

    from generation.providers.factory import get_provider
    try:
        provider = get_provider(request.provider, settings=settings)
        return await provider.generate(request)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
