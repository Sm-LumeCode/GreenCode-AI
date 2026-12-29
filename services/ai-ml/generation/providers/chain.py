"""
Provider Chain — orchestrates failover across configured AI providers.

Features:
- Configured by GREENCODE_PROVIDER_CHAIN (default: "groq,ollama,demo").
- Per-provider timeouts and exponential backoff with jitter for HTTP 429 and 5xx.
- Honours Retry-After when supplied in HTTP 429 responses.
- Fails fast without retry on HTTP 401 Unauthorized or 403 Forbidden.
- Exactly one repair retry for invalid JSON/schema violations.
- Falls back to next configured provider upon failure.
- Accurately reports status (e.g. 'ok', 'fallback:groq_rate_limited').
- Sets origin='llm' ONLY when an LLM provider returns a validated response.
  Demo fallback strictly preserves origin='demo_template'.
"""
from __future__ import annotations

import asyncio
import logging
import random
import re
from typing import Any, List, Optional
from uuid import uuid4

from app.config import Settings
from app.schemas.models import CandidateResponse, GenerateRequest
from generation.providers.base import AIProvider, ProviderError, enforce_registered_request

logger = logging.getLogger(__name__)


class ProviderChain(AIProvider):
    PROVIDER_NAME = "chain"

    def __init__(
        self,
        settings: Settings,
        providers: Optional[List[AIProvider]] = None,
        provider_names: Optional[List[str]] = None,
        max_retries_per_provider: int = 2,
        base_backoff_seconds: float = 0.5,
    ) -> None:
        self._settings = settings
        self.max_retries = max_retries_per_provider
        self.base_backoff = base_backoff_seconds

        if providers is not None:
            self._providers = providers
        else:
            names = provider_names or self._resolve_chain_names()
            self._providers = self._build_providers(names)

    def _resolve_chain_names(self) -> List[str]:
        raw = getattr(self._settings, "provider_chain", "groq,ollama,demo")
        names = [p.strip().lower() for p in raw.split(",") if p.strip()]
        if "demo" in names and not getattr(self._settings, "generation_fallback_enabled", False):
            names = [name for name in names if name != "demo"]
        if getattr(self._settings, "generation_fallback_enabled", False) and "demo" not in names:
            names.append("demo")
        return names or ["groq", "ollama"]

    def _build_providers(self, names: List[str]) -> List[AIProvider]:
        from generation.providers.factory import get_provider
        instances: List[AIProvider] = []
        for name in names:
            if name == "chain":
                continue  # Avoid recursion
            if name == "demo" and self._settings.greencode_mode != "mock":
                continue
            instances.append(get_provider(name, self._settings))
        if not instances:
            raise ValueError("No eligible providers are configured for the selected mode.")
        return instances

    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        enforce_registered_request(self.PROVIDER_NAME, request)
        failures: list[tuple[str, str, str]] = []  # (provider_name, reason_tag, error_msg)

        for provider in self._providers:
            p_name = getattr(provider, "PROVIDER_NAME", provider.__class__.__name__.lower())
            if p_name == "demo" and self._settings.greencode_mode != "mock":
                continue
            logger.info("Attempting candidate generation via provider: %s", p_name)

            success_response = await self._try_provider_with_resilience(
                provider, p_name, request, failures
            )
            if success_response is not None:
                if success_response.refusal:
                    success_response.status = "refused"
                    success_response.origin = "llm" if p_name != "demo" else "demo_template"
                    success_response.provider = p_name
                    return success_response
                # Stamp status according to whether fallbacks occurred
                if not failures:
                    success_response.status = "ok"
                else:
                    first_failure = failures[0]
                    success_response.status = f"fallback:{first_failure[1]}"

                # Enforce origin rule:
                # Set origin='llm' only when provider returned a validated LLM response.
                # Demo provider MUST retain 'demo_template'.
                if p_name == "demo":
                    success_response.origin = "demo_template"
                    success_response.provider = "demo"
                else:
                    success_response.origin = "llm"
                    success_response.provider = p_name

                return success_response

        # All providers in chain failed
        # Provider exception messages can contain request metadata. Report only
        # stable provider/error classifications, never exception text or headers.
        failure_summary = "; ".join(f"{p}: {tag}" for p, tag, _ in failures)
        raise ProviderError(f"All providers in chain failed: {failure_summary}")

    async def _try_provider_with_resilience(
        self,
        provider: AIProvider,
        p_name: str,
        request: GenerateRequest,
        failures: list[tuple[str, str, str]],
    ) -> Optional[CandidateResponse]:
        """
        Attempts execution for a single provider handling backoff, Retry-After,
        repair retries, and non-retryable status codes.
        """
        attempt = 0
        repair_attempted = False

        while attempt <= self.max_retries:
            try:
                # Attempt generation
                response = await provider.generate(request)

                # A refusal is an intentional provider outcome. Preserve it and
                # stop the chain rather than retrying or treating it as a failure.
                if response.refusal:
                    return response

                # Check if response code is empty.
                if not response.optimized_code:
                    # Empty response might need a repair retry if not already done
                    if not repair_attempted and p_name != "demo":
                        repair_attempted = True
                        logger.warning("%s returned empty code; attempting repair retry.", p_name)
                        repair_req = self._build_repair_request(
                            request, "Returned empty code. Candidate code must be provided."
                        )
                        repaired = await provider.generate(repair_req)
                        return repaired

                return response

            except ProviderError as exc:
                err_text = str(exc)
                reason_tag = self._classify_error(p_name, err_text)

                # 1. Non-retryable errors: 401 Unauthorized, 403 Forbidden
                if "401" in err_text or "unauthorized" in err_text.lower():
                    logger.warning("%s auth failed (401); skipping provider.", p_name)
                    failures.append((p_name, f"{p_name}_auth_failed", err_text))
                    return None

                if "403" in err_text or "forbidden" in err_text.lower():
                    logger.warning("%s access forbidden (403); skipping provider.", p_name)
                    failures.append((p_name, f"{p_name}_forbidden", err_text))
                    return None

                # 2. Repair retry for invalid JSON / schema error (exactly once)
                if ("non-json" in err_text.lower() or "schema" in err_text.lower() or "validation failed" in err_text.lower()) and not repair_attempted:
                    repair_attempted = True
                    logger.warning("%s returned invalid schema/JSON; attempting repair retry.", p_name)
                    repair_req = self._build_repair_request(request, err_text)
                    try:
                        repaired = await provider.generate(repair_req)
                        return repaired
                    except Exception as rep_exc:
                        failures.append((p_name, f"{p_name}_repair_failed", "redacted"))
                        return None

                # 3. Rate limiting (429) & Server Errors (5xx) -> Backoff with jitter
                if "429" in err_text or "rate limit" in err_text.lower():
                    attempt += 1
                    if attempt > self.max_retries:
                        failures.append((p_name, f"{p_name}_rate_limited", err_text))
                        return None

                    delay = self._extract_retry_after(err_text)
                    if delay is None:
                        delay = self._calculate_backoff(attempt)

                    logger.warning("%s rate limited (429); waiting %.2fs before retry %d.", p_name, delay, attempt)
                    await asyncio.sleep(delay)
                    continue

                if "500" in err_text or "502" in err_text or "503" in err_text or "504" in err_text or "server error" in err_text.lower():
                    attempt += 1
                    if attempt > self.max_retries:
                        failures.append((p_name, f"{p_name}_server_error", err_text))
                        return None

                    delay = self._calculate_backoff(attempt)
                    logger.warning("%s server error; waiting %.2fs before retry %d.", p_name, delay, attempt)
                    await asyncio.sleep(delay)
                    continue

                # 4. Timeout or connection failure
                if "timeout" in err_text.lower() or "timed out" in err_text.lower():
                    failures.append((p_name, f"{p_name}_timeout", err_text))
                    return None

                # Other failures
                failures.append((p_name, reason_tag, err_text))
                return None

            except Exception as exc:
                failures.append((p_name, f"{p_name}_unexpected_error", "redacted"))
                return None

        return None

    def _calculate_backoff(self, attempt: int) -> float:
        backoff = self.base_backoff * (2 ** (attempt - 1))
        jitter = random.uniform(0.05, 0.2)
        return float(backoff + jitter)

    @staticmethod
    def _extract_retry_after(error_text: str) -> Optional[float]:
        match = re.search(r"Retry-After:\s*([0-9]+(?:\.[0-9]+)?)", error_text, re.IGNORECASE)
        if match:
            try:
                # Cap at 10.0s for responsiveness
                return min(10.0, float(match.group(1)))
            except ValueError:
                pass
        return None

    @staticmethod
    def _classify_error(provider_name: str, error_text: str) -> str:
        low = error_text.lower()
        if "429" in low or "rate limit" in low:
            return f"{provider_name}_rate_limited"
        if "401" in low or "unauthorized" in low:
            return f"{provider_name}_auth_failed"
        if "403" in low or "forbidden" in low:
            return f"{provider_name}_forbidden"
        if "timeout" in low or "timed out" in low:
            return f"{provider_name}_timeout"
        if "non-json" in low or "schema" in low:
            return f"{provider_name}_invalid_json"
        return f"{provider_name}_failed"

    @staticmethod
    def _build_repair_request(original_req: GenerateRequest, error_message: str) -> GenerateRequest:
        repair_msg = (
            f"{original_req.original_code}\n\n"
            f"# PREVIOUS ATTEMPT FAILED SCHEMA VALIDATION:\n"
            f"# Error: {error_message}\n"
            f"# Please output ONLY valid JSON matching the Candidate schema.\n"
        )
        return GenerateRequest(
            opportunity_id=original_req.opportunity_id,
            original_code=repair_msg,
            language=original_req.language,
            pattern=original_req.pattern,
            provider=original_req.provider,
            model=original_req.model,
            category=original_req.category,
            target_start_line=original_req.target_start_line,
            target_end_line=original_req.target_end_line,
        )

