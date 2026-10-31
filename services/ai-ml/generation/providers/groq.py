"""
Groq cloud LLM provider.

Requires GROQ_API_KEY in environment.
Uses httpx async client; retries once on non-JSON response.
origin and provider are set by OUR CODE, never from model output.
"""
from __future__ import annotations

import json
import logging
from typing import Any
from uuid import uuid4

import httpx

from app.config import Settings
from app.schemas.models import CandidateResponse, GenerateRequest
from generation.providers.base import AIProvider, ProviderError

logger = logging.getLogger(__name__)


class GroqProvider(AIProvider):
    PROVIDER_NAME = "groq"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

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

        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "temperature": 0.2,
            "max_tokens": 1024,
        }

        parsed: dict[str, Any] | None = None
        for attempt in range(2):
            raw_json = await self._call_api(payload)
            parsed = self._parse_json(raw_json)
            if parsed and "optimized_code" in parsed and "explanation" in parsed:
                break
            if attempt == 0:
                logger.warning("Groq returned non-JSON or missing required keys on attempt 1; retrying.")
            else:
                raise ProviderError(
                    f"Groq returned non-JSON or invalid schema after 2 attempts. Raw: {raw_json[:200]}"
                )

        assert parsed is not None
        return CandidateResponse(
            service_version=self._settings.service_version,
            candidate_id=str(uuid4()),
            opportunity_id=request.opportunity_id,
            optimized_code=str(parsed["optimized_code"]),
            explanation=str(parsed["explanation"]),
            # origin and provider ALWAYS set by our code
            origin=self.PROVIDER_NAME,
            provider=self.PROVIDER_NAME,
            label=None,
            value_kind="unavailable",
        )

    async def _call_api(self, payload: dict[str, Any]) -> str:
        url = f"{self._settings.groq_base_url.rstrip('/')}/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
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
        if response.status_code == 404:
            raise ProviderError(
                f"Groq endpoint or model '{self._settings.groq_model}' not found (404). "
                "Check GROQ_MODEL and GROQ_BASE_URL."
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
                elif isinstance(err_data, dict) and "message" in err_data:
                    err_msg = f"{err_msg}: {err_data['message']}"
            except Exception:
                err_msg = f"{err_msg}: {response.text[:200]}"
            raise ProviderError(f"Groq API error ({err_msg}).")

        try:
            data = response.json()
            return str(data["choices"][0]["message"]["content"])
        except (KeyError, IndexError, json.JSONDecodeError) as exc:
            raise ProviderError(f"Unexpected response structure from Groq: {exc}") from exc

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
        except json.JSONDecodeError:
            return None
