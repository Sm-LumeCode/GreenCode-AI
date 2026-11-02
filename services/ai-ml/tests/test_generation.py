"""Tests for LLM generation providers and error handling."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch
import httpx
import pytest
from pydantic import SecretStr

from app.config import Settings
from app.schemas.models import GenerateRequest
from generation.providers.base import ProviderError
from generation.providers.demo import DemoProvider
from generation.providers.factory import get_provider
from generation.providers.groq import GroqProvider
from generation.providers.ollama import OllamaProvider
from fastapi import HTTPException
from app.routers.generate import generate as generate_endpoint


class TestDemoProvider:
    @pytest.mark.asyncio
    async def test_returns_candidate_response(self):
        """For PY-MEM-001 pattern with a valid membership test, returns non-empty optimized_code."""
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="test-opp-001",
            original_code=(
                "allowed = [1, 2, 3]\n"
                "for i in items:\n"
                "    if i in allowed:\n"
                "        result.append(i)\n"
            ),
            language="python",
            pattern="PY-MEM-001",
            provider="demo",
        )
        response = await provider.generate(req)
        assert response.opportunity_id == "test-opp-001"
        assert response.optimized_code != ""
        assert response.explanation != ""

    @pytest.mark.asyncio
    async def test_origin_is_always_demo_template(self):
        """origin must be 'demo_template' and provider must be 'demo', set by our code."""
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="opp-002",
            original_code="allowed = [1, 2]\nfor x in items:\n    if x in allowed:\n        pass\n",
            language="python",
            pattern="PY-MEM-001",
            provider="demo",
        )
        response = await provider.generate(req)
        assert response.origin == "demo_template"
        assert response.provider == "demo"

    @pytest.mark.asyncio
    async def test_label_is_demo_candidate_on_success(self):
        """On successful rewrite, label must be 'Demo Candidate'."""
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="opp-003",
            original_code="allowed = [1, 2, 3]\nfor x in items:\n    if x in allowed:\n        pass\n",
            language="python",
            pattern="PY-MEM-001",
            provider="demo",
        )
        response = await provider.generate(req)
        assert response.label == "Demo Candidate"

    @pytest.mark.asyncio
    async def test_unsupported_pattern_returns_precondition_failed(self):
        """Non-PY-MEM-001 patterns return label 'Demo Candidate — Precondition Failed'."""
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="opp-003b",
            original_code="x = 1",
            language="python",
            pattern="R-REPEATED-CALL",
            provider="demo",
        )
        response = await provider.generate(req)
        assert "Precondition Failed" in (response.label or "")
        assert response.optimized_code == ""

    @pytest.mark.asyncio
    async def test_value_kind_is_unavailable(self):
        """value_kind must be 'unavailable' before benchmarking."""
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="opp-004",
            original_code="x = 1",
            language="python",
            pattern="R-LOOP-NESTED",
            provider="demo",
        )
        response = await provider.generate(req)
        assert response.value_kind == "unavailable"


class TestGenerateTargetRange:
    @pytest.mark.asyncio
    async def test_live_mode_rejects_explicit_demo_provider(self, monkeypatch):
        from app.schemas.models import CandidateResponse
        import app.routers.generate as generate_module
        monkeypatch.setattr(generate_module.settings, "greencode_mode", "live")
        monkeypatch.setattr(DemoProvider, "generate", AsyncMock(return_value=CandidateResponse(
            opportunity_id="opp-demo", optimized_code="allowed_set = set(allowed)",
            explanation="preflight", origin="demo_template", provider="demo",
        )))
        request = GenerateRequest(
            opportunity_id="opp-demo",
            original_code="allowed = [1, 2]\nfor item in items:\n    if 1 in allowed:\n        pass",
            pattern="PY-MEM-001",
            provider="demo",
        )
        with pytest.raises(HTTPException, match="only when GREENCODE_MODE=mock"):
            await generate_endpoint(request)

    @pytest.mark.asyncio
    async def test_provider_refusal_is_preserved_as_http_domain_response(self, monkeypatch):
        from app.schemas.models import CandidateResponse
        import app.routers.generate as generate_module

        refusal = CandidateResponse(
            opportunity_id="opp-refusal", optimized_code="unsafe code", explanation="Unsafe mutation",
            origin="groq", provider="groq", refusal="Container is mutated", status="refused",
        )
        monkeypatch.setattr(generate_module.settings, "greencode_mode", "live")
        monkeypatch.setattr(DemoProvider, "generate", AsyncMock(return_value=CandidateResponse(
            opportunity_id="opp-refusal", optimized_code="allowed = set(allowed)", explanation="preflight",
            origin="demo_template", provider="demo",
        )))
        from generation.providers import factory
        class RefusingProvider:
            async def generate(self, request):
                return refusal
        monkeypatch.setattr(factory, "get_provider", lambda *args, **kwargs: RefusingProvider())
        request = GenerateRequest(
            opportunity_id="opp-refusal",
            original_code="allowed = [1, 2]\nfor item in items:\n    if item in allowed:\n        pass",
            pattern="PY-MEM-001",
        )
        response = await generate_endpoint(request)
        assert response.status == "refused"
        assert response.refusal == "Container is mutated"
        assert response.optimized_code == ""

    @pytest.mark.asyncio
    async def test_generation_rejects_modified_code_outside_requested_range(self, monkeypatch):
        from app.schemas.models import CandidateResponse
        import app.routers.generate as generate_module

        class UnsafeProvider:
            async def generate(self, request):
                return CandidateResponse(
                    opportunity_id=request.opportunity_id,
                    optimized_code="header = 99\nallowed = set(allowed)",
                    explanation="changed outside target",
                    origin="llm", provider="test",
                )

        monkeypatch.setattr(generate_module.settings, "greencode_mode", "live")
        monkeypatch.setattr(DemoProvider, "generate", AsyncMock(return_value=CandidateResponse(
            opportunity_id="opp-range", optimized_code="allowed = [1, 2]\nfor item in items:\n    if item in allowed:\n        pass",
            explanation="preflight", origin="demo_template", provider="demo",
        )))
        from generation.providers import factory
        monkeypatch.setattr(factory, "get_provider", lambda *args, **kwargs: UnsafeProvider())
        request = GenerateRequest(
            opportunity_id="opp-range",
            original_code="allowed = [1, 2]\nfor item in items:\n    if item in allowed:\n        pass",
            pattern="PY-MEM-001", target_start_line=2, target_end_line=2,
        )
        with pytest.raises(HTTPException, match="Gate 1"):
            await generate_endpoint(request)


class TestGroqProviderErrors:
    def test_target_function_signature_uses_requested_range(self):
        request = GenerateRequest(
            opportunity_id="opp-signature",
            original_code="before = 1\ndef find_records(items):\n    return items\nafter = 2\n",
            pattern="PY-INDEX-001", target_start_line=2, target_end_line=3,
        )
        assert GroqProvider._target_function_signature(request) == "def find_records(items):"

    @pytest.mark.asyncio
    async def test_candidate_schema_rejects_extras_and_dedents_whole_candidate(self):
        settings = Settings(GREENCODE_MODE="live", GROQ_API_KEY=SecretStr("gsk_valid_key"), _env_file=None)
        provider = GroqProvider(settings)
        req = GenerateRequest(opportunity_id="opp-dedent", original_code="def f(): pass", pattern="R-LOOP-NESTED")
        content = json.dumps({
            "candidate_code": "    def f():\n        return True",
            "explanation": "Candidate",
        })
        response = httpx.Response(200, json={"choices": [{"message": {"content": content}}]}, request=httpx.Request("POST", "http://test"))
        with patch.object(httpx.AsyncClient, "post", return_value=response):
            result = await provider.generate(req)
        assert result.optimized_code == "def f():\n    return True"

    @pytest.mark.asyncio
    async def test_missing_api_key_raises_error(self):
        settings = Settings(GREENCODE_MODE="live", GROQ_API_KEY=SecretStr(""))
        provider = GroqProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-g1",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        with pytest.raises(ProviderError, match="GROQ_API_KEY is not configured"):
            await provider.generate(req)

    @pytest.mark.asyncio
    async def test_placeholder_api_key_raises_error(self):
        settings = Settings(GREENCODE_MODE="live", GROQ_API_KEY=SecretStr("your-groq-api-key-here"))
        provider = GroqProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-g2",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        with pytest.raises(ProviderError, match="placeholder value"):
            await provider.generate(req)

    @pytest.mark.asyncio
    async def test_connection_failure_raises_error(self):
        settings = Settings(GREENCODE_MODE="live", GROQ_API_KEY=SecretStr("gsk_actual_key_1234"))
        provider = GroqProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-g3",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        with patch.object(
            httpx.AsyncClient, "post", side_effect=httpx.ConnectError("Connection refused")
        ):
            with pytest.raises(ProviderError, match="Failed to connect to Groq"):
                await provider.generate(req)

    @pytest.mark.asyncio
    async def test_invalid_api_key_401_raises_error(self):
        settings = Settings(GREENCODE_MODE="live", GROQ_API_KEY=SecretStr("gsk_invalid_key"))
        provider = GroqProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-g4",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        mock_resp = httpx.Response(
            status_code=401,
            json={"error": {"message": "Invalid API Key"}},
            request=httpx.Request("POST", "http://test"),
        )
        with patch.object(httpx.AsyncClient, "post", return_value=mock_resp):
            with pytest.raises(ProviderError, match="401 Unauthorized"):
                await provider.generate(req)

    @pytest.mark.asyncio
    async def test_invalid_model_404_raises_error(self):
        settings = Settings(
            GREENCODE_MODE="live",
            GROQ_API_KEY=SecretStr("gsk_valid_key"),
            GROQ_MODEL="non-existent-model",
        )
        provider = GroqProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-g5",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        mock_resp = httpx.Response(
            status_code=404,
            json={"error": {"message": "Model not found"}},
            request=httpx.Request("POST", "http://test"),
        )
        with patch.object(httpx.AsyncClient, "post", return_value=mock_resp):
            with pytest.raises(ProviderError, match="not found \\(404\\)"):
                await provider.generate(req)

    @pytest.mark.asyncio
    async def test_valid_json_response_success(self):
        settings = Settings(GREENCODE_MODE="live", GROQ_API_KEY=SecretStr("gsk_valid_key"))
        provider = GroqProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-g6",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        payload_content = json.dumps({
            "candidate_code": "def f(): return True",
            "explanation": "Optimized by Groq LLM",
        })
        mock_resp = httpx.Response(
            status_code=200,
            json={"choices": [{"message": {"content": payload_content}}]},
            request=httpx.Request("POST", "http://test"),
        )
        with patch.object(httpx.AsyncClient, "post", return_value=mock_resp):
            resp = await provider.generate(req)
            assert resp.origin == "groq"
            assert resp.provider == "groq"
            assert resp.optimized_code == "def f(): return True"
            assert resp.explanation == "Optimized by Groq LLM"


class TestOllamaProviderErrors:
    @pytest.mark.asyncio
    async def test_connection_failure_raises_error(self):
        settings = Settings(GREENCODE_MODE="live", OLLAMA_BASE_URL="http://localhost:11434")
        provider = OllamaProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-o1",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        with patch.object(
            httpx.AsyncClient, "post", side_effect=httpx.ConnectError("Connection refused")
        ):
            with pytest.raises(ProviderError, match="Failed to connect to Ollama"):
                await provider.generate(req)

    @pytest.mark.asyncio
    async def test_invalid_model_404_raises_error(self):
        settings = Settings(
            GREENCODE_MODE="live",
            OLLAMA_MODEL="invalid-codellama-xyz",
        )
        provider = OllamaProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-o2",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        mock_resp = httpx.Response(
            status_code=404,
            json={"error": "model 'invalid-codellama-xyz' not found"},
            request=httpx.Request("POST", "http://test"),
        )
        with patch.object(httpx.AsyncClient, "post", return_value=mock_resp):
            with pytest.raises(ProviderError, match="not found \\(404\\)"):
                await provider.generate(req)

    @pytest.mark.asyncio
    async def test_ollama_independent_of_groq_key(self):
        """Ollama works even when GROQ_API_KEY is not set."""
        settings = Settings(GREENCODE_MODE="live", GROQ_API_KEY=SecretStr(""))
        provider = OllamaProvider(settings)
        req = GenerateRequest(
            opportunity_id="opp-o3",
            original_code="def f(): pass",
            pattern="R-LOOP-NESTED",
        )
        payload_content = json.dumps({
            "optimized_code": "def f(): return 42",
            "explanation": "Optimized by Ollama",
        })
        mock_resp = httpx.Response(
            status_code=200,
            json={"response": payload_content},
            request=httpx.Request("POST", "http://test"),
        )
        with patch.object(httpx.AsyncClient, "post", return_value=mock_resp):
            resp = await provider.generate(req)
            assert resp.origin == "ollama"
            assert resp.provider == "ollama"
            assert resp.optimized_code == "def f(): return 42"


class TestProviderFactory:
    def test_unknown_provider_raises_value_error(self):
        settings = Settings()
        with pytest.raises(ValueError, match="Unknown provider: 'unknown'"):
            get_provider("unknown", settings)

    def test_factory_returns_expected_instances(self):
        settings = Settings()
        assert isinstance(get_provider("demo", settings), DemoProvider)
        assert isinstance(get_provider("groq", settings), GroqProvider)
        assert isinstance(get_provider("ollama", settings), OllamaProvider)
