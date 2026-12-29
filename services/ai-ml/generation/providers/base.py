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
from typing import Any, Optional

from app.schemas.models import CandidateResponse, GenerateRequest
from generation.prompts.builder import PromptBuilder, PromptBundle


class ProviderError(RuntimeError):
    """Raised when a provider fails to return valid JSON after one retry."""


def enforce_registered_request(provider_name: str, request: GenerateRequest) -> None:
    """Reject provider calls that the central registry does not authorize."""
    from generation.pattern_registry import resolve_request
    result = resolve_request(request.pattern, request.original_code, provider_name,
                             contract_version=request.contract_version,
                             pattern_version=request.pattern_version, category=request.category)
    if not result.applicable:
        reason = result.reason.value if result.reason else "REFUSED"
        raise ProviderError(f"Pattern registry refusal {reason}: {result.detail}")


class AIProvider(ABC):
    """Base contract for all LLM/code-optimization providers."""

    #: Set by concrete classes; used to stamp candidate.origin/provider
    PROVIDER_NAME: str = ""

    def _build_prompt(
        self,
        request: GenerateRequest,
        *,
        output_schema: Optional[dict[str, Any]] = None,
        k_examples: int = 2,
    ) -> PromptBundle:
        """Build the canonical, budget-limited prompt shared by all providers."""
        source_lines = request.original_code.splitlines()
        start = request.target_start_line or 1
        end = request.target_end_line or max(1, len(source_lines))
        if end < start or start > max(1, len(source_lines)):
            raise ProviderError("Invalid target source range")
        end = min(end, max(1, len(source_lines)))
        target = "\n".join(source_lines[start - 1:end])
        if not target.strip():
            raise ProviderError("Target source range is empty")
        bundle = PromptBuilder().build(
            language=request.language,
            pattern=request.pattern,
            category=request.category or _category_for_pattern(request.pattern),
            target_code=target,
            full_source=request.original_code,
            target_start_line=start,
            target_end_line=end,
            output_schema=output_schema,
            k_examples=k_examples,
        )
        if bundle.estimated_tokens > PromptBuilder.MAX_TOKEN_BUDGET:
            raise ProviderError("Prompt exceeds configured token budget")
        return bundle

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

def _category_for_pattern(pattern: str) -> str:
    normalized = pattern.upper()
    if "MEM" in normalized or "ALLOC" in normalized:
        return "MEMORY"
    if "LOOP" in normalized or "CALL" in normalized or "COMPLEX" in normalized:
        return "RUNTIME"
    return "GENERAL"
