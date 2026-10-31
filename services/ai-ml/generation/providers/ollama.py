"""
Ollama local LLM provider.

Calls the local Ollama HTTP API (no API key required).
Uses httpx async; retries once on non-JSON response.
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


class OllamaProvider(AIProvider):
    PROVIDER_NAME = "ollama"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        model = self._settings.ollama_model.strip() if self._settings.ollama_model else ""
        if not model:
            raise ProviderError(
                "OLLAMA_MODEL is not configured. Please specify a model in your .env file."
            )

        base_url = self._settings.ollama_base_url.strip() if self._settings.ollama_base_url else ""
        if not base_url:
            raise ProviderError(
                "OLLAMA_BASE_URL is not configured. Please specify a URL in your .env file."
            )

        system_prompt = self._build_system_prompt(request.pattern, request.language)
        user_message = (
            f"Optimize this {request.language} code:\n\n```\n{request.original_code}\n```"
        )

        payload = {
            "model": model,
            "system": system_prompt,
            "prompt": user_message,
            "stream": False,
            "options": {"temperature": 0.2},
        }

        parsed: dict[str, Any] | None = None
        for attempt in range(2):
            raw_json = await self._call_api(payload)
            parsed = self._parse_json(raw_json)
            if parsed and "optimized_code" in parsed and "explanation" in parsed:
                break
            if attempt == 0:
                logger.warning("Ollama returned non-JSON or missing required keys on attempt 1; retrying.")
            else:
                raise ProviderError(
                    f"Ollama returned non-JSON or invalid schema after 2 attempts. Raw: {raw_json[:200]}"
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
        url = f"{self._settings.ollama_base_url.rstrip('/')}/api/generate"
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(url, json=payload)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderError(
                f"Failed to connect to Ollama at {url}. "
                "Ensure Ollama is installed and running (`ollama serve`)."
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Ollama request timed out after 60 seconds ({exc})."
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(f"Network error while connecting to Ollama: {exc}") from exc

        if response.status_code == 404:
            err_msg = ""
            try:
                err_data = response.json()
                if isinstance(err_data, dict) and "error" in err_data:
                    err_msg = f": {err_data['error']}"
            except Exception:
                pass
            raise ProviderError(
                f"Ollama model '{self._settings.ollama_model}' not found (404){err_msg}. "
                f"Run `ollama pull {self._settings.ollama_model}` or check OLLAMA_MODEL."
            )
        if response.is_error:
            err_msg = f"HTTP {response.status_code}"
            try:
                err_data = response.json()
                if isinstance(err_data, dict) and "error" in err_data:
                    err_msg = f"{err_msg}: {err_data['error']}"
            except Exception:
                err_msg = f"{err_msg}: {response.text[:200]}"
            raise ProviderError(f"Ollama error ({err_msg}).")

        try:
            data = response.json()
            return str(data.get("response", ""))
        except Exception as exc:
            raise ProviderError(f"Invalid JSON returned by Ollama: {exc}") from exc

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
