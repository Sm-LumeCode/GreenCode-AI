"""
Groq cloud LLM provider with structured output and token-per-minute limiting.

Features:
- OpenAI-compatible chat completions API via httpx.
- response_format with json_schema (strict: true) built via strict_json_schema(Candidate).
- Fallback to json_object + Pydantic validation when json_schema is unsupported.
- Local token-per-minute limiter governed by GROQ_TPM (default 8000).
- origin="llm" and provider="groq" are stamped by our code, never trusted from model.
"""
from __future__ import annotations

import json
import logging
import textwrap
import ast
from typing import Any, Optional
from uuid import uuid4

import httpx

from api.models import strict_json_schema
from app.config import Settings
from app.schemas.models import CandidateResponse, GenerateRequest
from generation.providers.base import AIProvider, ProviderError, enforce_registered_request
from generation.providers.rate_limiter import TokenBucketLimiter
from pydantic import BaseModel, ConfigDict

logger = logging.getLogger(__name__)


class GroqCandidateOutput(BaseModel):
    """Minimal model-authored payload; provider metadata is stamped locally."""
    model_config = ConfigDict(extra="forbid")
    candidate_code: str
    explanation: str


_GROQ_SYSTEM_PROMPT = """You are GreenCode AI, a careful Python optimization assistant.
Preserve program behavior, function signatures, return values, ordering, duplicate handling,
exceptions, mutations, and empty-input behavior. Refuse when a transformation cannot be
shown safe. Never invent benchmark, energy, or carbon values. Return only JSON with the
required fields candidate_code and explanation. candidate_code must be the COMPLETE
replacement text for the requested target range, not a diff or an indented fragment. Preserve
all definitions and surrounding code inside that range. Match the first line's indentation
exactly to the supplied target range (a top-level def starts at column zero); indent its body
one level deeper. Keep module-level statements at column zero and preserve valid Python
indentation for nested statements. Do not use markdown fences. If unsafe, return an empty
candidate_code and state the specific refusal reason in explanation. Put assumptions and
verification limitations in explanation."""


class GroqProvider(AIProvider):
    PROVIDER_NAME = "groq"

    def __init__(
        self,
        settings: Settings,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        limiter: Optional[TokenBucketLimiter] = None,
    ) -> None:
        self._settings = settings
        self._transport = transport
        tpm = getattr(settings, "groq_tpm", 8000)
        self.limiter = limiter or TokenBucketLimiter(tpm=tpm)

    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        enforce_registered_request(self.PROVIDER_NAME, request)
        api_key = self._settings.get_groq_api_key().strip()
        if not api_key or api_key == "your-groq-api-key-here":
            raise ProviderError(
                "GROQ_API_KEY is not configured or is using the placeholder value. "
                "Please configure a valid GROQ_API_KEY in your .env file."
            )

        model = self._settings.groq_model.strip() if self._settings.groq_model else ""
        if not model:
            raise ProviderError(
                "GROQ_MODEL is not configured. Please specify a valid model in your .env file."
            )

        logger.info("groq_config mode=%s requested_provider=groq actual_provider=groq api_key_configured=true model=%s",
                    self._settings.greencode_mode, model)
        schema = strict_json_schema(GroqCandidateOutput)
        prompt = self._build_prompt(request, output_schema=schema, k_examples=0)
        system_prompt = _GROQ_SYSTEM_PROMPT
        user_message = prompt.user_prompt
        if request.pattern == "PY-INDEX-001":
            required_signature = self._target_function_signature(request)
            user_message += (
                "\n\nPY-INDEX-001 SEMANTIC REQUIREMENTS: Build the ID index by iterating records "
                "in their existing order and inserting with dict.setdefault so the FIRST "
                "record for duplicate IDs wins. Do not use a dict comprehension or assignment "
                "that overwrites an existing ID. Iterate requested_ids in their original order. "
                "Check `requested_id in index` before indexing so missing IDs remain omitted. "
                "Preserve the original found list and append only the matching record name."
            )
            if required_signature:
                user_message += (
                    f" Include the complete replacement function with this exact definition line: "
                    f"{required_signature} The candidate must define that function; returning only its body is invalid."
                )
        elif request.pattern == "PY-EVENT-SET-001":
            user_message += (
                "\n\nPY-EVENT-SET-001 REQUIREMENTS: Build set(active_ids) once before the events loop. "
                "Filter each event using event[0] membership. Append the original event object in input order; "
                "preserve duplicate events and empty-input behavior. Do not reorder or deduplicate events."
            )
        elif request.pattern == "PY-INVARIANT-HOIST-001":
            user_message += (
                "\n\nPY-INVARIANT-HOIST-001 REQUIREMENTS: Move the exact surcharge_rate sum expression "
                "before the orders loop only. Keep the per-order multiplication and round(..., 2) expression "
                "unchanged so floating-point results remain identical. Do not simplify or reassociate arithmetic."
            )
        elif request.pattern == "PY-CATEGORY-COUNT-001":
            user_message += (
                "\n\nPY-CATEGORY-COUNT-001 REQUIREMENTS: Initialize counts with every category in its original "
                "order and a zero count, then make one pass over products and increment only keys present in "
                "counts. Preserve the original product['category'] KeyError behavior and category key order."
            )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        # 1. First attempt with structured json_schema
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2048,
            "reasoning_effort": "low",
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "Candidate",
                    "strict": True,
                    "schema": schema,
                },
            },
        }

        # Estimate tokens and acquire from TPM limiter
        estimated_tokens = self._estimate_tokens(messages, max_tokens=2048)
        await self.limiter.acquire(estimated_tokens)

        try:
            raw_content = await self._call_api(payload)
        except ProviderError as exc:
            # If the model does not support json_schema, fallback to json_object
            if "json_schema" in str(exc).lower() or "400" in str(exc):
                logger.info("Groq model does not support json_schema; falling back to json_object.")
                payload["response_format"] = {"type": "json_object"}
                raw_content = await self._call_api(payload)
            else:
                raise

        parsed = self._parse_json(raw_content)
        if not parsed:
            logger.warning("groq_response_parse status=failed reason=invalid_json")
            raise ProviderError("Groq returned a malformed non-JSON candidate response.")
        logger.info("groq_response_parse status=parsed")

        # Validate with Pydantic
        try:
            if "refusal" in parsed and parsed["refusal"]:
                code_val, expl_val = "", str(parsed["refusal"])
                refusal_val, status_val = expl_val, "refused"
            else:
                output = GroqCandidateOutput.model_validate(parsed)
                # Models sometimes indent an otherwise complete replacement
                # uniformly. Normalize only common leading whitespace; preserve
                # relative indentation and still require all downstream gates.
                code_val = textwrap.dedent(output.candidate_code).strip("\n")
                expl_val = output.explanation
                refusal_val = None
                status_val = "ok" if code_val.strip() else "refused"
                if status_val == "refused":
                    refusal_val = expl_val or "Provider returned no applicable candidate."
        except Exception as exc:
            logger.warning("groq_candidate_schema status=failed reason=%s", type(exc).__name__)
            raise ProviderError(f"Groq output validation failed ({type(exc).__name__}).") from exc

        logger.info("groq_candidate_schema status=passed candidate_chars=%s", len(str(code_val)))

        return CandidateResponse(
            service_version=self._settings.service_version,
            candidate_id=str(uuid4()),
            opportunity_id=request.opportunity_id,
            optimized_code=str(code_val),
            explanation=str(expl_val),
            origin=self.PROVIDER_NAME,  # Stamped by our code
            provider=self.PROVIDER_NAME,
            label=None,
            value_kind="unavailable",
            status=status_val,
            refusal=refusal_val,
            prompt_version="v1.0",
            retrieved_example_ids=list(prompt.retrieved_example_ids),
        )

    async def _call_api(self, payload: dict[str, Any]) -> str:
        url = f"{self._settings.groq_base_url.rstrip('/')}/chat/completions"
        client_kwargs: dict[str, Any] = {"timeout": 30.0}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        logger.info("groq_request_start model=%s api_key_configured=true", self._settings.groq_model)
        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                response = await client.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {self._settings.get_groq_api_key().strip()}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                logger.info("groq_http_response status=%s model=%s", response.status_code, self._settings.groq_model)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            logger.warning("groq_request_complete status=network_error error=%s", type(exc).__name__)
            raise ProviderError(
                f"Failed to connect to Groq at {self._settings.groq_base_url}: connection failed ({type(exc).__name__})."
            ) from exc
        except httpx.TimeoutException as exc:
            logger.warning("groq_request_complete status=timeout")
            raise ProviderError(
                "Groq API request timed out after 30 seconds."
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("groq_request_complete status=network_error error=%s", type(exc).__name__)
            raise ProviderError(f"Network error while connecting to Groq ({type(exc).__name__}).") from exc

        logger.info("groq_request_complete status=http_%s model=%s", response.status_code, self._settings.groq_model)

        if response.status_code == 401:
            raise ProviderError(
                "Groq authentication failed (401 Unauthorized): Invalid or expired GROQ_API_KEY."
            )
        if response.status_code == 403:
            raise ProviderError(
                "Groq access forbidden (403 Forbidden): Check API permissions."
            )
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After", "")
            raise ProviderError(
                f"Groq rate limit exceeded (429 Rate Limited). Retry-After: {retry_after}"
            )
        if response.status_code == 404:
            raise ProviderError(
                f"Groq endpoint or model '{self._settings.groq_model}' not found (404)."
            )
        if response.is_error:
            err_msg = f"HTTP {response.status_code}"
            raise ProviderError(f"Groq API error ({err_msg}).")

        try:
            data = response.json()
            return str(data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            raise ProviderError(f"Unexpected response structure from Groq ({type(exc).__name__}).") from exc

    @staticmethod
    def _estimate_tokens(messages: list[dict[str, str]], max_tokens: int = 1024) -> int:
        char_count = sum(len(m.get("content", "")) for m in messages)
        return (char_count // 4) + max_tokens

    @staticmethod
    def _target_function_signature(request: GenerateRequest) -> str | None:
        """Return the AST-derived function signature in the requested source range."""
        try:
            tree = ast.parse(request.original_code)
        except SyntaxError:
            return None
        start = request.target_start_line or 1
        end = request.target_end_line or len(request.original_code.splitlines())
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.lineno <= start <= (node.end_lineno or node.lineno) and (node.end_lineno or node.lineno) <= end:
                prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
                signature = f"{prefix}def {node.name}({ast.unparse(node.args)})"
                if node.returns is not None:
                    signature += f" -> {ast.unparse(node.returns)}"
                return signature + ":"
        return None

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any] | None:
        try:
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                lines = cleaned.splitlines()
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]
                cleaned = "\n".join(lines).strip()
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
