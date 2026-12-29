"""
Ollama local LLM provider.

Features:
- Calls local Ollama HTTP API endpoint /api/chat.
- Sets format to the Candidate JSON schema.
- Sets temperature to 0.
- Validates response using Candidate Pydantic schema.
- origin="llm" and provider="ollama" set by our code.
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
from generation.providers.base import AIProvider, ProviderError, enforce_registered_request

logger = logging.getLogger(__name__)


class OllamaProvider(AIProvider):
    PROVIDER_NAME = "ollama"

    def __init__(
        self,
        settings: Settings,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self._settings = settings
        self._transport = transport

    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        enforce_registered_request(self.PROVIDER_NAME, request)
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

        prompt = self._build_prompt(request)
        system_prompt = prompt.system_prompt
        user_message = prompt.user_prompt

        candidate_schema = strict_json_schema(Candidate)

        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "stream": False,
            "format": candidate_schema,
            "options": {"temperature": 0},
        }

        raw_content = await self._call_api(payload)
        parsed = self._parse_json(raw_content)
        if not parsed:
            raise ProviderError(f"Ollama returned non-JSON response: {raw_content[:200]}")

        # Validate with Pydantic
        try:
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
            raise ProviderError(f"Ollama output validation failed: {exc}") from exc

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
        url = f"{self._settings.ollama_base_url.rstrip('/')}/api/chat"
        client_kwargs: dict[str, Any] = {"timeout": 60.0}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        try:
            async with httpx.AsyncClient(**client_kwargs) as client:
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
            # /api/chat returns message.content
            if "message" in data and "content" in data["message"]:
                return str(data["message"]["content"])
            # Fallback for /api/generate compatibility
            if "response" in data:
                return str(data["response"])
            raise KeyError("Neither 'message.content' nor 'response' found in Ollama output")
        except (KeyError, json.JSONDecodeError) as exc:
            raise ProviderError(f"Unexpected response structure from Ollama: {exc}") from exc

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
