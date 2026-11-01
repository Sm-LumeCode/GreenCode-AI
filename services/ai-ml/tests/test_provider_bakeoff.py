from __future__ import annotations

import asyncio
import sys
from pathlib import Path

_SERVICE_DIR = Path(__file__).resolve().parent.parent
if str(_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVICE_DIR))

from app.schemas.models import CandidateResponse, GenerateRequest
from evaluation.provider_bakeoff import evaluate_provider
from generation.providers.base import ProviderError


class _RefusalProvider:
    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        return CandidateResponse(
            opportunity_id=request.opportunity_id,
            optimized_code="",
            explanation="unsafe",
            origin="llm",
            provider="test",
            status="refused",
            refusal="unsafe",
        )


class _FailingProvider:
    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        raise ProviderError("authentication failed")


def test_provider_bakeoff_separates_successful_refusal_from_provider_failure():
    cases = [{"snippet_id": "case-1", "original_code": "pass"}]
    success = asyncio.run(evaluate_provider("demo", _RefusalProvider(), cases))
    failure = asyncio.run(evaluate_provider("groq", _FailingProvider(), cases))
    unavailable = asyncio.run(evaluate_provider("ollama", None, cases, "server unavailable"))

    assert (success.status, success.attempted_calls, success.successful_responses, success.failed_calls) == (
        "SUCCESSFUL", 1, 1, 0
    )
    assert (failure.status, failure.attempted_calls, failure.successful_responses, failure.failed_calls) == (
        "ATTEMPTED_FAILED", 1, 0, 1
    )
    assert unavailable.status == "NOT TESTED"
    assert unavailable.tested_cases == 0
