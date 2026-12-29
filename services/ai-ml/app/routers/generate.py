"""POST /generate — LLM optimization candidate generation router."""
from __future__ import annotations

import logging
import ast
import hashlib
from fastapi import APIRouter, HTTPException

from app.config import settings
from app.schemas.models import CandidateResponse, GenerateRequest
from generation.providers.demo import DemoProvider
from generation.validators import validate_candidate_guards
from generation.pattern_registry import PATTERNS, resolve_request

router = APIRouter(prefix="/generate", tags=["generate"])
logger = logging.getLogger(__name__)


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
    if request.language.lower() != "python":
        raise HTTPException(
            status_code=422,
            detail="No supported actionable transformation was detected for this Python pattern.",
        )

    provider_name = request.provider or (
        settings.llm_provider if settings.greencode_mode == "live" else "demo"
    )
    compatibility = resolve_request(request.pattern, request.original_code, provider_name,
                                    contract_version=request.contract_version,
                                    pattern_version=request.pattern_version, category=request.category)
    if not compatibility.applicable:
        raise HTTPException(status_code=422, detail={"reason": compatibility.reason.value if compatibility.reason else "REFUSED",
                                                     "pattern": request.pattern, "detail": compatibility.detail})

    # Use the deterministic rewriter as a source-level precondition check before
    # any provider can be called. It rejects absent patterns and unsafe inputs.
    preflight = await DemoProvider().generate(request)
    if not preflight.optimized_code.strip():
        raise HTTPException(
            status_code=422,
            detail="Opportunity is hidden, unsafe, or does not meet PY-MEM-001 preconditions.",
        )

    logger.info("generation_config mode=%s requested_provider=%s selected_provider=%s groq_api_key_configured=%s model=%s",
                settings.greencode_mode, request.provider or "settings", provider_name,
                bool(settings.get_groq_api_key().strip()) if provider_name == "groq" else False,
                settings.groq_model if provider_name == "groq" else "n/a")

    if settings.greencode_mode == "live" and provider_name == "demo":
        raise HTTPException(
            status_code=400,
            detail="The demo provider is available only when GREENCODE_MODE=mock.",
        )

    if settings.greencode_mode == "mock":
        candidate = preflight
    else:
        from generation.providers.base import ProviderError
        from generation.providers.factory import get_provider
        try:
            provider = get_provider(provider_name, settings=settings, pattern_id=request.pattern)
            logger.info("generation_start provider=%s mode=%s pattern=%s", provider_name, settings.greencode_mode, request.pattern)
            candidate = await provider.generate(request)
            source_lines = request.original_code.splitlines()
            range_start = request.target_start_line or 1
            range_end = request.target_end_line or max(1, len(source_lines))
            original_target = "\n".join(source_lines[range_start - 1:range_end])
            candidate_changed = candidate.optimized_code.strip() != original_target.strip()
            logger.info("provider_response provider=%s mode=%s status=%s candidate_chars=%s candidate_changed=%s",
                        candidate.provider, settings.greencode_mode, candidate.status,
                        len(candidate.optimized_code), candidate_changed)
        except ProviderError as exc:
            logger.warning("generation_provider_error provider=%s mode=%s reason=%s", provider_name, settings.greencode_mode, _safe_reason(str(exc)))
            raise HTTPException(status_code=502, detail=_safe_reason(str(exc))) from exc
        except ValueError as exc:
            logger.warning("generation_configuration_error provider=%s mode=%s reason=%s", provider_name, settings.greencode_mode, _safe_reason(str(exc)))
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            # Do not echo arbitrary provider exception contents to the client.
            logger.exception("generation_internal_error provider=%s mode=%s", provider_name, settings.greencode_mode)
            raise HTTPException(status_code=502, detail="Generation failed safely.") from exc

    candidate.pattern_id = request.pattern
    candidate.pattern_version = compatibility.pattern_version
    candidate.contract_version = compatibility.contract_version
    candidate.prompt_version = compatibility.prompt_version
    if not candidate.retrieved_example_ids:
        candidate.retrieved_example_ids = list(compatibility.example_ids)
    candidate.candidate_sha256 = hashlib.sha256(candidate.optimized_code.encode("utf-8")).hexdigest()

    source_line_count = max(1, len(request.original_code.splitlines()))
    start_line = request.target_start_line if request.target_start_line is not None else 1
    end_line = request.target_end_line if request.target_end_line is not None else source_line_count
    if start_line > source_line_count or end_line > source_line_count or end_line < start_line:
        raise HTTPException(status_code=422, detail="Requested target range is outside the source file.")
    original_lines = request.original_code.splitlines()
    original_fragment = "\n".join(original_lines[start_line - 1:end_line])
    normalized_original = "\n".join(line.rstrip() for line in original_fragment.strip().splitlines())
    normalized_candidate = "\n".join(line.rstrip() for line in candidate.optimized_code.strip().splitlines())
    logger.info("generation_response provider=%s mode=%s status=%s candidate_present=%s candidate_changed=%s",
                candidate.provider, settings.greencode_mode, candidate.status,
                bool(candidate.optimized_code.strip()), normalized_candidate != normalized_original)

    if candidate.refusal or candidate.status == "refused":
        # Refusals are explicit domain outcomes, not failed candidate patches.
        # Normalize away any code a provider may have returned alongside one.
        candidate.optimized_code = ""
        candidate.status = "refused"
        candidate.refusal = candidate.refusal or candidate.explanation or "Provider refused generation."
        logger.warning("generation_refused provider=%s mode=%s reason=%s", provider_name, settings.greencode_mode, candidate.refusal)
        return candidate

    if not candidate.optimized_code.strip():
        logger.warning("generation_empty provider=%s mode=%s", provider_name, settings.greencode_mode)
        raise HTTPException(status_code=422, detail="Provider did not produce an applicable candidate.")

    if normalized_candidate == normalized_original:
        candidate.status = "no_change"
        candidate.explanation = "No code transformation was generated; the candidate matches the original source."
        logger.warning("generation_no_change provider=%s mode=%s", provider_name, settings.greencode_mode)
        return candidate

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
        logger.warning("generation_validation_failed provider=%s reason=%s", provider_name, guard.reason_code)
        raise HTTPException(
            status_code=422,
            detail=f"Generated candidate failed Gate 1: {guard.reason_code}: {guard.message}",
        )
    if request.pattern == "PY-INDEX-001" and not _preserves_first_record_match(candidate.optimized_code):
        logger.warning("generation_semantic_validation_failed provider=%s reason=first_match_or_missing_id_not_proven", provider_name)
        raise HTTPException(
            status_code=422,
            detail="Generated candidate failed semantic validation: PY-INDEX-001 must use first-match-preserving setdefault indexing and explicitly omit missing IDs.",
        )
    rule_guard = {
        "PY-EVENT-SET-001": _preserves_event_filter,
        "PY-INVARIANT-HOIST-001": lambda code: _preserves_hoisted_surcharge(request.original_code, code, start_line, end_line),
        "PY-CATEGORY-COUNT-001": _preserves_category_counts,
    }.get(request.pattern)
    if rule_guard is not None and not rule_guard(candidate.optimized_code):
        logger.warning("generation_semantic_validation_failed provider=%s pattern=%s", provider_name, request.pattern)
        raise HTTPException(status_code=422, detail=f"Generated candidate failed semantic validation for {request.pattern}.")
    logger.info("generation_complete requested_provider=%s actual_provider=%s mode=%s status=%s candidate_validation=passed verification=deferred_to_analysis_bridge",
                provider_name, candidate.provider, settings.greencode_mode, candidate.status)
    return candidate


def _safe_reason(message: str) -> str:
    """Redact API credentials before writing provider failures to diagnostic logs."""
    import re
    key = settings.get_groq_api_key().strip()
    message = re.sub(r"gsk_[A-Za-z0-9_-]{20,}", "gsk_***[REDACTED]***", message)
    return message.replace(key, "***[REDACTED]***") if key else message


def _preserves_first_record_match(candidate_code: str) -> bool:
    """Require the narrow operations that preserve duplicate and missing-ID behavior."""
    try:
        tree = ast.parse(candidate_code)
    except SyntaxError:
        return False
    setdefault_indexes = {
        node.func.value.id for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name) and node.func.attr == "setdefault"
        and len(node.args) == 2
    }
    membership_indexes = {
        node.comparators[0].id for node in ast.walk(tree)
        if isinstance(node, ast.Compare) and len(node.ops) == 1
        and isinstance(node.ops[0], ast.In) and len(node.comparators) == 1
        and isinstance(node.comparators[0], ast.Name)
    }
    overwriting_record_comprehension = any(
        isinstance(node, ast.DictComp)
        and isinstance(node.key, ast.Subscript)
        and isinstance(node.key.slice, ast.Constant)
        and node.key.slice.value == "id"
        for node in ast.walk(tree)
    )
    return bool(setdefault_indexes & membership_indexes) and not overwriting_record_comprehension


def _parse_candidate_function(code: str) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None
    return next((node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))), None)


def _preserves_event_filter(candidate_code: str) -> bool:
    fn = _parse_candidate_function(candidate_code)
    if fn is None:
        return False
    set_vars = {
        t.id for n in ast.walk(fn)
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
        and isinstance(n.value.func, ast.Name) and n.value.func.id == "set"
        and len(n.value.args) == 1 and isinstance(n.value.args[0], ast.Name)
        and n.value.args[0].id == "active_ids"
        for t in n.targets if isinstance(t, ast.Name)
    }
    set_vars.add("active_ids_set")
    filters = any(
        isinstance(n, ast.If) and isinstance(n.test, ast.Compare)
        and len(n.test.ops) == 1 and isinstance(n.test.ops[0], ast.In)
        and len(n.test.comparators) == 1 and isinstance(n.test.comparators[0], ast.Name)
        and n.test.comparators[0].id in set_vars
        and isinstance(n.test.left, ast.Subscript)
        and isinstance(n.test.left.slice, ast.Constant) and n.test.left.slice.value == 0
        and any(isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
                and isinstance(stmt.value.func, ast.Attribute) and stmt.value.func.attr == "append"
                for stmt in ast.walk(n))
        for n in ast.walk(fn)
    )
    return bool(set_vars) and filters


def _preserves_hoisted_surcharge(original_code: str, candidate_code: str, start_line: int, end_line: int) -> bool:
    original = ast.parse(original_code)
    fn_orig = next((n for n in ast.walk(original) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and n.lineno <= start_line and (n.end_lineno or n.lineno) >= end_line), None)
    fn_candidate = _parse_candidate_function(candidate_code)
    if fn_orig is None or fn_candidate is None:
        return False
    old_rate = next((n for n in ast.walk(fn_orig) if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "surcharge_rate" for t in n.targets)
                     and any(isinstance(p, ast.For) and p.iter is not None and isinstance(p.iter, ast.Name)
                             and p.iter.id == "orders" for p in _ast_parents(fn_orig, n))), None)
    new_rate = next((n for n in fn_candidate.body if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "surcharge_rate" for t in n.targets)), None)
    order_loop = next((n for n in ast.walk(fn_candidate) if isinstance(n, ast.For)
                       and isinstance(n.iter, ast.Name) and n.iter.id == "orders"), None)
    if old_rate is None or new_rate is None or order_loop is None or new_rate in ast.walk(order_loop):
        return False
    return ast.dump(old_rate.value, include_attributes=False) == ast.dump(new_rate.value, include_attributes=False)


def _ast_parents(root: ast.AST, target: ast.AST) -> list[ast.AST]:
    parents: dict[int, ast.AST] = {}
    for node in ast.walk(root):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
    result = []
    current = parents.get(id(target))
    while current is not None:
        result.append(current)
        current = parents.get(id(current))
    return result


def _preserves_category_counts(candidate_code: str) -> bool:
    fn = _parse_candidate_function(candidate_code)
    if fn is None:
        return False
    initialized = any(isinstance(n, ast.Assign) and isinstance(n.value, ast.DictComp)
                     and isinstance(n.value.key, ast.Name) and n.value.key.id == "category"
                     and isinstance(n.value.value, ast.Constant) and n.value.value.value == 0
                     and isinstance(n.value.generators[0].iter, ast.Name)
                     and n.value.generators[0].iter.id == "categories"
                     and any(isinstance(t, ast.Name) and t.id == "counts" for t in n.targets)
                     for n in ast.walk(fn))
    counted = any(isinstance(n, ast.For) and isinstance(n.iter, ast.Name) and n.iter.id == "products"
                  and any(isinstance(child, ast.AugAssign) and isinstance(child.target, ast.Subscript)
                          and isinstance(child.target.value, ast.Name) and child.target.value.id == "counts"
                          for child in ast.walk(n)) for n in ast.walk(fn))
    return initialized and counted
