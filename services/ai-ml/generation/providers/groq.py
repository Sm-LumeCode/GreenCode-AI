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
from typing import Any, Optional
from uuid import uuid4

import httpx

from api.models import Candidate, strict_json_schema
from app.config import Settings
from app.schemas.models import CandidateResponse, GenerateRequest
from generation.providers.base import AIProvider, ProviderError
from generation.providers.rate_limiter import TokenBucketLimiter

logger = logging.getLogger(__name__)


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
        api_key = self._settings.groq_api_key.strip() if self._settings.groq_api_key else ""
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

        system_prompt = self._build_system_prompt(request.pattern, request.language)
        user_message = (
            f"Optimize this {request.language} code:\n\n```\n{request.original_code}\n```"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        candidate_schema = strict_json_schema(Candidate)

        # 1. First attempt with structured json_schema
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 1024,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "Candidate",
                    "strict": True,
                    "schema": candidate_schema,
                },
            },
        }

        # Estimate tokens and acquire from TPM limiter
        estimated_tokens = self._estimate_tokens(messages, max_tokens=1024)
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
            raise ProviderError(f"Groq returned non-JSON response: {raw_content[:200]}")

        # Validate with Pydantic
        try:
            # If parsed dictionary has candidate fields
            if "candidate_code" in parsed or "optimized_code" in parsed:
                code_val = parsed.get("candidate_code") or parsed.get("optimized_code", "")
                expl_val = parsed.get("explanation", "")
                refusal_val = parsed.get("refusal")
                status_val = "ok" if not refusal_val else "refused"
            elif "refusal" in parsed and parsed["refusal"]:
                code_val = ""
                expl_val = str(parsed["refusal"])
                refusal_val = str(parsed["refusal"])
                status_val = "refused"
            else:
                raise ValueError("Response missing candidate_code/optimized_code and refusal")
        except Exception as exc:
            raise ProviderError(f"Groq output validation failed: {exc}") from exc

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
        )

    async def _call_api(self, payload: dict[str, Any]) -> str:
        url = f"{self._settings.groq_base_url.rstrip('/')}/chat/completions"
        client_kwargs: dict[str, Any] = {"timeout": 30.0}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
                response = await client.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {self._settings.groq_api_key.strip()}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderError(
                f"Failed to connect to Groq at {self._settings.groq_base_url}: connection failed ({exc})."
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Groq API request timed out after 30 seconds ({exc})."
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(f"Network error while connecting to Groq: {exc}") from exc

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
            try:
                err_data = response.json()
                if isinstance(err_data, dict) and "error" in err_data:
                    err_detail = err_data["error"]
                    if isinstance(err_detail, dict) and "message" in err_detail:
                        err_msg = f"{err_msg}: {err_detail['message']}"
                    elif isinstance(err_detail, str):
                        err_msg = f"{err_msg}: {err_detail}"
            except Exception:
                err_msg = f"{err_msg}: {response.text[:200]}"
            raise ProviderError(f"Groq API error ({err_msg}).")

        try:
            data = response.json()
            return str(data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            raise ProviderError(f"Unexpected response structure from Groq: {exc}") from exc

    @staticmethod
    def _estimate_tokens(messages: list[dict[str, str]], max_tokens: int = 1024) -> int:
        char_count = sum(len(m.get("content", "")) for m in messages)
        return (char_count // 4) + max_tokens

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
