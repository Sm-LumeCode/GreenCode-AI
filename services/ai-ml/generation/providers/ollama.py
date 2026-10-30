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
        system_prompt = self._build_system_prompt(request.pattern, request.language)
        user_message = (
            f"Optimize this {request.language} code:\n\n```\n{request.original_code}\n```"
        )

        payload = {
            "model": self._settings.ollama_model,
            "system": system_prompt,
            "prompt": user_message,
            "stream": False,
            "options": {"temperature": 0.2},
        }

        parsed: dict | None = None  # type: ignore[type-arg]
        for attempt in range(2):
            raw_json = await self._call_api(payload)
            parsed = self._parse_json(raw_json)
            if parsed:
                break
            if attempt == 0:
                logger.warning("Ollama returned non-JSON on attempt 1; retrying.")
            else:
                raise ProviderError(
                    f"Ollama returned non-JSON after 2 attempts. Raw: {raw_json[:200]}"
                )

        assert parsed is not None
        return CandidateResponse(
            service_version=self._settings.service_version,
            candidate_id=str(uuid4()),
            opportunity_id=request.opportunity_id,
            optimized_code=parsed["optimized_code"],
            explanation=parsed["explanation"],
            # origin and provider ALWAYS set by our code
            origin=self.PROVIDER_NAME,
            provider=self.PROVIDER_NAME,
            label=None,
            value_kind="unavailable",
        )

    async def _call_api(self, payload: dict[str, Any]) -> str:
        url = f"{self._settings.ollama_base_url}/api/generate"
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return str(data.get("response", ""))

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any] | None:
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
