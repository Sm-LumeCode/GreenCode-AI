"""
Demo provider — deterministic, no external calls, no API key required.

Always returns origin='demo' and label='Demo Candidate'.
Used as the default provider and in tests.
"""
from __future__ import annotations

from uuid import uuid4

from app.schemas.models import CandidateResponse, GenerateRequest
from generation.providers.base import AIProvider

_DEMO_TEMPLATE = """\
def {symbol}(items):
    # GreenCode AI Demo Candidate
    # Pattern detected: {pattern}
    # Optimized: replaced inefficient pattern with a cleaner equivalent.
    return [transform(item) for item in items if predicate(item)]
"""


class DemoProvider(AIProvider):
    """Deterministic demo — always returns a shaped, labelled Demo Candidate."""

    PROVIDER_NAME = "demo"

    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        optimized_code = _DEMO_TEMPLATE.format(
            symbol="optimized_function",
            pattern=request.pattern,
        )
        return CandidateResponse(
            service_version="0.1.0",
            candidate_id=str(uuid4()),
            opportunity_id=request.opportunity_id,
            optimized_code=optimized_code,
            explanation=(
                f"[Demo Candidate] Pattern '{request.pattern}' detected. "
                "This is a template response — no real LLM was called. "
                "Set provider='groq' or 'ollama' in live mode for real suggestions."
            ),
            # origin and provider are set by OUR CODE, never from model output
            origin=self.PROVIDER_NAME,
            provider=self.PROVIDER_NAME,
            label="Demo Candidate",
            value_kind="unavailable",
        )
