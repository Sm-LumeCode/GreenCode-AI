"""
Abstract AIProvider interface.

HARD RULES for all implementations:
- `candidate.origin` and `candidate.provider` MUST be set by our code
  after the model responds — never trusted from model output.
- The system prompt always demands strict JSON output only.
- On non-JSON / malformed-JSON response: retry once, then raise ProviderError.
- No fabricated fallback responses on failure.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.models import CandidateResponse, GenerateRequest


class ProviderError(RuntimeError):
    """Raised when a provider fails to return valid JSON after one retry."""


class AIProvider(ABC):
    """Base contract for all LLM/code-optimization providers."""

    #: Set by concrete classes; used to stamp candidate.origin/provider
    PROVIDER_NAME: str = ""

    @abstractmethod
    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        """
        Generate an optimized candidate for the given request.

        Implementations MUST:
        1. Build a system prompt demanding strict JSON output.
        2. Set origin=self.PROVIDER_NAME and provider=self.PROVIDER_NAME
           in the returned CandidateResponse (never from model output).
        3. Retry once on non-JSON response, then raise ProviderError.
        """
        ...

    def _build_system_prompt(self, pattern: str, language: str) -> str:
        return (
            "You are a code-optimization assistant. "
            f"You detected pattern '{pattern}' in {language} code. "
            "Respond ONLY with a valid JSON object containing exactly these keys:\n"
            '  "optimized_code": "<complete optimized function as a string>",\n'
            '  "explanation": "<one paragraph plain-text explanation>"\n'
            "Do NOT include markdown, commentary, or any other keys."
        )
