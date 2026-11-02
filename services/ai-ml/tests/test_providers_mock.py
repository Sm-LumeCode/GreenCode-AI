"""
Mock transport tests for Groq, Ollama, and Provider Chain.

Uses httpx.MockTransport to test all network behaviors deterministically
without real API keys or external services.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import pytest
import httpx

_SERVICE_DIR = Path(__file__).resolve().parent.parent
if str(_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(_SERVICE_DIR))

from app.config import Settings
from app.schemas.models import GenerateRequest
from generation.providers.base import ProviderError
from generation.providers.chain import ProviderChain
from generation.providers.groq import GroqProvider
from generation.providers.ollama import OllamaProvider
from generation.providers.rate_limiter import TokenBucketLimiter


@pytest.fixture
def mock_settings() -> Settings:
    return Settings(
        _env_file=None,
        GREENCODE_MODE="live",
        LLM_PROVIDER="groq",
        GROQ_API_KEY="gsk_mock_test_key_12345",
        GROQ_MODEL="llama3-8b-8192",
        GROQ_BASE_URL="https://api.groq.com/openai/v1",
        GROQ_TPM=8000,
        OLLAMA_BASE_URL="http://localhost:11434",
        OLLAMA_MODEL="codellama",
        GREENCODE_PROVIDER_CHAIN="groq,ollama,demo",
        GREENCODE_GENERATION_FALLBACK_ENABLED=True,
    )


@pytest.fixture
def sample_request() -> GenerateRequest:
    return GenerateRequest(
        opportunity_id="opp-test-1",
        original_code="for x in items:\n    if x in targets:\n        pass\n",
        language="python",
        pattern="PY-MEM-001",
    )


class TestGroqProviderMock:
    @pytest.mark.asyncio
    async def test_groq_successful_json_schema_response(self, mock_settings, sample_request):
        """Groq returns successful response with structured output."""
        def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            system = payload["messages"][0]["content"]
            prompt = payload["messages"][1]["content"]
            assert "Preserve program behavior" in system
            assert "candidate_code" in system
            assert "PY-MEM-001 (MEMORY) in python" in prompt
            assert "Target Code to Optimize" in prompt
            assert "Required Candidate JSON Schema" in prompt
            assert '"candidate_code"' in prompt
            assert "Respond ONLY" in prompt
            assert "response_format" in payload
            assert payload["response_format"]["type"] == "json_schema"
            assert payload["reasoning_effort"] == "low"
            assert payload["max_tokens"] == 2048

            resp_content = {
                "candidate_code": "targets_set = set(targets)\nfor x in items:\n    if x in targets_set:\n        pass\n",
                "explanation": "Converted list to set for O(1) membership lookups.",
            }
            body = {
                "choices": [{"message": {"content": json.dumps(resp_content)}}]
            }
            return httpx.Response(200, json=body)

        transport = httpx.MockTransport(handler)
        provider = GroqProvider(mock_settings, transport=transport)
        response = await provider.generate(sample_request)

        assert response.origin in ("llm", "groq")
        assert response.provider == "groq"
        assert response.status == "ok"
        assert "targets_set = set(targets)" in response.optimized_code
        assert "Converted list to set" in response.explanation

    def test_demo_fallback_requires_explicit_configuration(self, mock_settings):
        mock_settings.generation_fallback_enabled = False
        chain = ProviderChain(mock_settings, providers=[], provider_names=[])
        assert "demo" not in chain._resolve_chain_names()
        mock_settings.generation_fallback_enabled = True
        assert "demo" in chain._resolve_chain_names()

    @pytest.mark.asyncio
    async def test_groq_fallback_to_json_object_when_schema_unsupported(self, mock_settings, sample_request):
        """When model rejects json_schema (HTTP 400), provider falls back to json_object."""
        call_count = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal call_count
            call_count += 1
            payload = json.loads(request.content)
            system = payload["messages"][0]["content"]
            prompt = payload["messages"][1]["content"]
            assert "Preserve program behavior" in system
            assert "candidate_code" in system
            assert "PY-MEM-001 (MEMORY) in python" in prompt
            assert "Required Candidate JSON Schema" in prompt
            assert '"candidate_code"' in prompt
            if payload.get("response_format", {}).get("type") == "json_schema":
                # Simulate Groq 400 for models lacking json_schema support
                return httpx.Response(
                    400,
                    json={"error": {"message": "json_schema is not supported for this model"}},
                )

            # Fallback attempt uses json_object
            assert payload["response_format"]["type"] == "json_object"
            resp_content = {
                "candidate_code": "opt_code = 1",
                "explanation": "Fallback json_object used",
            }
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(resp_content)}}]})

        transport = httpx.MockTransport(handler)
        provider = GroqProvider(mock_settings, transport=transport)
        response = await provider.generate(sample_request)

        assert call_count == 2
        assert response.optimized_code == "opt_code = 1"
        assert response.origin in ("llm", "groq")

    @pytest.mark.asyncio
    async def test_groq_http_401_fails_fast(self, mock_settings, sample_request):
        """Groq HTTP 401 raises ProviderError with 401 message."""
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"error": "Invalid API key"})

        transport = httpx.MockTransport(handler)
        provider = GroqProvider(mock_settings, transport=transport)

        with pytest.raises(ProviderError, match="401 Unauthorized"):
            await provider.generate(sample_request)

    @pytest.mark.asyncio
    async def test_groq_refusal_is_returned_as_refusal_not_candidate(self, mock_settings, sample_request):
        def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            assert "Preserve program behavior" in payload["messages"][0]["content"]
            refusal = {
                "candidate_code": "",
                "explanation": "Refused because of unsafe side effects.",
            }
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(refusal)}}]})

        provider = GroqProvider(mock_settings, transport=httpx.MockTransport(handler))
        response = await provider.generate(sample_request)
        assert response.status == "refused"
        assert response.optimized_code == ""
        assert "unsafe side effects" in (response.refusal or "")

    @pytest.mark.asyncio
    async def test_groq_http_429_rate_limited(self, mock_settings, sample_request):
        """Groq HTTP 429 raises ProviderError with Retry-After info."""
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, headers={"Retry-After": "2"}, json={"error": "Rate limit reached"})

        transport = httpx.MockTransport(handler)
        provider = GroqProvider(mock_settings, transport=transport)

        with pytest.raises(ProviderError, match="429 Rate Limited"):
            await provider.generate(sample_request)

    @pytest.mark.asyncio
    async def test_groq_tpm_limiter(self, mock_settings, sample_request):
        """Token-per-minute limiter blocks when token budget is exhausted."""
        limiter = TokenBucketLimiter(tpm=50, window_seconds=60.0)

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"candidate_code": "x=1", "explanation": "ok"})}}]})

        transport = httpx.MockTransport(handler)
        provider = GroqProvider(mock_settings, transport=transport, limiter=limiter)

        # Acquire 40 tokens (succeeds)
        await limiter.acquire(40)
        assert limiter.current_tokens_used() == 40

        # Attempting to acquire more than remaining capacity with very short max_wait times out
        with pytest.raises(TimeoutError):
            await limiter.acquire(20, max_wait=0.05)


class TestOllamaProviderMock:
    @pytest.mark.asyncio
    async def test_ollama_chat_success(self, mock_settings, sample_request):
        """Ollama calls /api/chat with Candidate schema format and temperature 0."""
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.path.endswith("/api/chat")
            payload = json.loads(request.content)
            assert payload["options"]["temperature"] == 0
            assert "format" in payload

            resp_content = {
                "candidate_code": "target_set = set(target)\nfor x in items: pass",
                "explanation": "Optimized membership with Ollama",
            }
            return httpx.Response(200, json={"message": {"content": json.dumps(resp_content)}})

        transport = httpx.MockTransport(handler)
        provider = OllamaProvider(mock_settings, transport=transport)
        response = await provider.generate(sample_request)

        assert response.origin in ("llm", "ollama")
        assert response.provider == "ollama"
        assert "target_set" in response.optimized_code

    @pytest.mark.asyncio
    async def test_target_range_and_surrounding_context_reach_ollama(self, mock_settings):
        source = "header = 1\nfor x in items:\n    pass\nfooter = 2"

        def handler(request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            prompt = payload["messages"][1]["content"]
            assert "header = 1" in prompt
            assert "footer = 2" in prompt
            assert "for x in items:" in prompt
            assert "category-X" in prompt
            return httpx.Response(200, json={"message": {"content": json.dumps({"candidate_code": "pass", "explanation": "ok"})}})

        request = GenerateRequest(
            opportunity_id="range-test", original_code=source, language="python",
            pattern="PY-MEM-001", category="category-X", target_start_line=2, target_end_line=3,
        )
        provider = OllamaProvider(mock_settings, transport=httpx.MockTransport(handler))
        await provider.generate(request)

    @pytest.mark.asyncio
    async def test_ollama_model_404_error(self, mock_settings, sample_request):
        """Ollama model not found returns ProviderError suggesting ollama pull."""
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(404, json={"error": "model 'codellama' not found"})

        transport = httpx.MockTransport(handler)
        provider = OllamaProvider(mock_settings, transport=transport)

        with pytest.raises(ProviderError, match="ollama pull"):
            await provider.generate(sample_request)


class TestProviderChainMock:
    @pytest.mark.asyncio
    async def test_primary_refusal_is_preserved_without_fallback(self, mock_settings, sample_request):
        from app.schemas.models import CandidateResponse
        from generation.providers.base import AIProvider

        class Refuser(AIProvider):
            PROVIDER_NAME = "groq"
            async def generate(self, request: GenerateRequest) -> CandidateResponse:
                return CandidateResponse(
                    opportunity_id=request.opportunity_id, optimized_code="",
                    explanation="unsafe", origin="llm", provider="groq",
                    refusal="unsafe target", status="refused",
                )

        class MustNotRun(AIProvider):
            PROVIDER_NAME = "ollama"
            async def generate(self, request: GenerateRequest) -> CandidateResponse:
                raise AssertionError("fallback must not run after refusal")

        response = await ProviderChain(mock_settings, providers=[Refuser(), MustNotRun()]).generate(sample_request)
        assert response.refusal == "unsafe target"
        assert response.status == "refused"

    @pytest.mark.asyncio
    async def test_fallback_refusal_remains_refusal(self, mock_settings, sample_request):
        from app.schemas.models import CandidateResponse
        from generation.providers.base import AIProvider, ProviderError

        class Failing(AIProvider):
            PROVIDER_NAME = "groq"
            async def generate(self, request: GenerateRequest) -> CandidateResponse:
                raise ProviderError("503 server error")

        class Refuser(AIProvider):
            PROVIDER_NAME = "ollama"
            async def generate(self, request: GenerateRequest) -> CandidateResponse:
                return CandidateResponse(
                    opportunity_id=request.opportunity_id, optimized_code="",
                    explanation="unsafe", origin="llm", provider="ollama",
                    refusal="unsafe target", status="refused",
                )

        response = await ProviderChain(
            mock_settings, providers=[Failing(), Refuser()], max_retries_per_provider=0,
        ).generate(sample_request)
        assert response.refusal == "unsafe target"
        assert response.status == "refused"

    @pytest.mark.asyncio
    async def test_malformed_primary_then_fallback_success(self, mock_settings, sample_request):
        from app.schemas.models import CandidateResponse
        from generation.providers.base import AIProvider, ProviderError

        class Malformed(AIProvider):
            PROVIDER_NAME = "groq"
            async def generate(self, request: GenerateRequest) -> CandidateResponse:
                raise ProviderError("non-JSON response")

        class Good(AIProvider):
            PROVIDER_NAME = "ollama"
            async def generate(self, request: GenerateRequest) -> CandidateResponse:
                return CandidateResponse(
                    opportunity_id=request.opportunity_id, optimized_code="x = 1",
                    explanation="ok", origin="llm", provider="ollama",
                )

        response = await ProviderChain(
            mock_settings, providers=[Malformed(), Good()], max_retries_per_provider=0,
        ).generate(sample_request)
        assert response.optimized_code == "x = 1"
        assert response.status.startswith("fallback:")

    @pytest.mark.asyncio
    async def test_chain_success_on_primary_groq(self, mock_settings, sample_request):
        """Chain returns 'ok' status when primary provider (Groq) succeeds."""
        def groq_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"candidate_code": "res = 1", "explanation": "groq success"})}}]})

        groq = GroqProvider(mock_settings, transport=httpx.MockTransport(groq_handler))
        chain = ProviderChain(mock_settings, providers=[groq])
        response = await chain.generate(sample_request)

        assert response.provider == "groq"
        assert response.origin == "llm"
        assert response.status == "ok"
        assert response.optimized_code == "res = 1"

    @pytest.mark.asyncio
    async def test_chain_fallback_on_groq_429_to_ollama(self, mock_settings, sample_request):
        """When Groq fails with 429 rate limit, chain falls back to Ollama and marks fallback status."""
        def groq_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, headers={"Retry-After": "0.1"}, json={"error": "Rate limit"})

        def ollama_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"message": {"content": json.dumps({"candidate_code": "res = 2", "explanation": "ollama fallback"})}})

        groq = GroqProvider(mock_settings, transport=httpx.MockTransport(groq_handler))
        ollama = OllamaProvider(mock_settings, transport=httpx.MockTransport(ollama_handler))

        chain = ProviderChain(
            mock_settings,
            providers=[groq, ollama],
            max_retries_per_provider=1,
            base_backoff_seconds=0.01,
        )
        response = await chain.generate(sample_request)

        assert response.provider == "ollama"
        assert response.origin == "llm"
        assert response.status == "fallback:groq_rate_limited"
        assert response.optimized_code == "res = 2"

    @pytest.mark.asyncio
    async def test_live_chain_does_not_fallback_to_demo_on_401(self, mock_settings, sample_request):
        """A live chain reports Groq auth failure instead of silently returning demo code."""
        groq_calls = 0

        def groq_handler(request: httpx.Request) -> httpx.Response:
            nonlocal groq_calls
            groq_calls += 1
            return httpx.Response(401, json={"error": "Invalid API key"})

        groq = GroqProvider(mock_settings, transport=httpx.MockTransport(groq_handler))
        from generation.providers.demo import DemoProvider
        demo = DemoProvider()

        chain = ProviderChain(
            mock_settings,
            providers=[groq, demo],
            max_retries_per_provider=3,
        )
        with pytest.raises(ProviderError, match="All providers in chain failed"):
            await chain.generate(sample_request)

        assert groq_calls == 1

    @pytest.mark.asyncio
    async def test_chain_repair_retry_on_malformed_json(self, mock_settings, sample_request):
        """When model outputs malformed JSON on attempt 1, chain requests repair retry with error."""
        attempts = 0

        def groq_handler(request: httpx.Request) -> httpx.Response:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                return httpx.Response(200, json={"choices": [{"message": {"content": "INVALID NOT JSON {"}}]})
            # Attempt 2: Repaired response
            return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"candidate_code": "repaired = True", "explanation": "fixed"})}}]})

        groq = GroqProvider(mock_settings, transport=httpx.MockTransport(groq_handler))
        chain = ProviderChain(mock_settings, providers=[groq])
        response = await chain.generate(sample_request)

        assert attempts == 2
        assert response.optimized_code == "repaired = True"
        assert response.origin == "llm"

    @pytest.mark.asyncio
    async def test_chain_all_providers_fail_raises_provider_error(self, mock_settings, sample_request):
        """When all configured providers fail, ProviderError is raised summarizing all failures."""
        def groq_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": "Internal error"})

        def ollama_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(500, json={"error": "Ollama crashed"})

        groq = GroqProvider(mock_settings, transport=httpx.MockTransport(groq_handler))
        ollama = OllamaProvider(mock_settings, transport=httpx.MockTransport(ollama_handler))

        chain = ProviderChain(
            mock_settings,
            providers=[groq, ollama],
            max_retries_per_provider=0,
        )
        with pytest.raises(ProviderError, match="All providers in chain failed"):
            await chain.generate(sample_request)
