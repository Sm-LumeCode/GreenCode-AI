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
        if not self._settings.groq_api_key:
            raise ProviderError("GROQ_API_KEY is not configured.")

        system_prompt = self._build_system_prompt(request.pattern, request.language)
        user_message = (
            f"Optimize this {request.language} code:\n\n```\n{request.original_code}\n```"
        )

        payload = {
            "model": self._settings.groq_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "temperature": 0.2,
            "max_tokens": 1024,
        }

        for attempt in range(2):
            raw_json = await self._call_api(payload)
            parsed = self._parse_json(raw_json)
            if parsed:
                break
            if attempt == 0:
                logger.warning("Groq returned non-JSON on attempt 1; retrying.")
            else:
                raise ProviderError(
                    f"Groq returned non-JSON after 2 attempts. Raw: {raw_json[:200]}"
                )

        return CandidateResponse(
            service_version=self._settings.service_version,
            candidate_id=str(uuid4()),
            opportunity_id=request.opportunity_id,
            optimized_code=parsed["optimized_code"],  # type: ignore[index]
            explanation=parsed["explanation"],          # type: ignore[index]
            # origin and provider ALWAYS set by our code
            origin=self.PROVIDER_NAME,
            provider=self.PROVIDER_NAME,
            label=None,
            value_kind="unavailable",
        )

    async def _call_api(self, payload: dict[str, Any]) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._settings.groq_base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._settings.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return str(data["choices"][0]["message"]["content"])

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any] | None:
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
