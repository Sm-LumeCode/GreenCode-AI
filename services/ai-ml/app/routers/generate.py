"""POST /generate — LLM optimization candidate generation router."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.schemas.models import CandidateResponse, GenerateRequest
from generation.providers.demo import DemoProvider
from generation.validators import validate_candidate_guards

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
    if request.language.lower() != "python" or request.pattern != "PY-MEM-001":
        raise HTTPException(
            status_code=422,
            detail="No supported actionable transformation was detected (supported: Python PY-MEM-001).",
        )

    # Use the deterministic rewriter as a source-level precondition check before
    # any provider can be called. It rejects absent patterns and unsafe inputs.
    preflight = await DemoProvider().generate(request)
    if not preflight.optimized_code.strip():
        raise HTTPException(
            status_code=422,
            detail="Opportunity is hidden, unsafe, or does not meet PY-MEM-001 preconditions.",
        )

    provider_name = request.provider or (
        settings.llm_provider if settings.greencode_mode == "live" else "demo"
    )

    if settings.greencode_mode == "mock":
        candidate = preflight
    else:
        from generation.providers.base import ProviderError
        from generation.providers.factory import get_provider
        try:
            provider = get_provider(provider_name, settings=settings)
            candidate = await provider.generate(request)
        except ProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            # Do not echo arbitrary provider exception contents to the client.
            raise HTTPException(status_code=502, detail="Generation failed safely.") from exc

    if candidate.refusal or candidate.status == "refused":
        # Refusals are explicit domain outcomes, not failed candidate patches.
        # Normalize away any code a provider may have returned alongside one.
        candidate.optimized_code = ""
        candidate.status = "refused"
        candidate.refusal = candidate.refusal or candidate.explanation or "Provider refused generation."
        return candidate

    if not candidate.optimized_code.strip():
        raise HTTPException(status_code=422, detail="Provider did not produce an applicable candidate.")

    source_line_count = max(1, len(request.original_code.splitlines()))
    start_line = request.target_start_line if request.target_start_line is not None else 1
    end_line = request.target_end_line if request.target_end_line is not None else source_line_count
    if start_line > source_line_count or end_line > source_line_count or end_line < start_line:
        raise HTTPException(status_code=422, detail="Requested target range is outside the source file.")
    original_lines = request.original_code.splitlines()
    replacement_lines = candidate.optimized_code.splitlines()
    patched_source = "\n".join(
        original_lines[: start_line - 1]
        + replacement_lines
        + original_lines[end_line:]
    )
    guard = validate_candidate_guards(
        raw_payload=candidate.model_dump(),
        replacement=candidate.optimized_code,
        original_source=request.original_code,
        patched_source=patched_source,
        start_line=start_line,
        end_line=end_line,
    )
    if not guard.is_valid:
        raise HTTPException(
            status_code=422,
            detail=f"Generated candidate failed Gate 1: {guard.reason_code}",
        )
    return candidate
