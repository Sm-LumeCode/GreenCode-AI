"""Integration tests for live mode endpoints and error reporting."""
from __future__ import annotations

import json
from unittest.mock import patch
from httpx import ASGITransport, AsyncClient
import pytest
from pydantic import SecretStr

from app.config import settings
from app.main import app
from generation.providers.groq import GroqProvider


@pytest.fixture
async def live_client(monkeypatch):
    monkeypatch.setattr(settings, "greencode_mode", "live")
    monkeypatch.setattr(settings, "llm_provider", "groq")
    monkeypatch.setattr(settings, "groq_api_key", SecretStr("your-groq-api-key-here"))  # placeholder
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


class TestLiveModeEndpoints:
    @pytest.mark.asyncio
    async def test_generate_provider_refusal_remains_refusal_over_http(self, live_client, monkeypatch):
        from app.schemas.models import CandidateResponse
        from generation.providers import factory

        class RefusingProvider:
            async def generate(self, request):
                return CandidateResponse(
                    opportunity_id=request.opportunity_id,
                    optimized_code="unsafe candidate that must not escape",
                    explanation="Unsafe mutation detected",
                    origin="groq", provider="groq", status="refused",
                    refusal="Container mutation makes this transformation unsafe.",
                )

        monkeypatch.setattr(factory, "get_provider", lambda *args, **kwargs: RefusingProvider())
        response = await live_client.post("/generate", json={
            "opportunity_id": "opp-http-refusal",
            "original_code": "allowed = [1, 2]\nfor item in items:\n    if item in allowed:\n        pass\n",
            "language": "python",
            "pattern": "PY-MEM-001",
        })
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "refused"
        assert payload["refusal"] == "Container mutation makes this transformation unsafe."
        assert payload["optimized_code"] == ""

    @pytest.mark.asyncio
    async def test_health_reports_live_mode_and_model_unloaded(self, live_client):
        resp = await live_client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["mode"] == "live"
        assert data["ml_model_loaded"] is False

    @pytest.mark.asyncio
    async def test_generate_missing_key_returns_502_proper_error(self, live_client):
        """Calling /generate with placeholder/missing key returns 502 with clear error."""
        payload = {
            "opportunity_id": "opp-live-1",
            "original_code": "def fn(items, allowed):\n    for item in items:\n        if item in allowed:\n            pass\n",
            "language": "python",
            "pattern": "PY-MEM-001",
        }
        resp = await live_client.post("/generate", json=payload)
        assert resp.status_code == 502
        assert "GROQ_API_KEY is not configured" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_generate_invalid_provider_returns_400(self, live_client):
        payload = {
            "opportunity_id": "opp-live-2",
            "original_code": "def fn(): pass",
            "language": "python",
            "pattern": "R-LOOP-NESTED",
            "provider": "non-existent-provider",
        }
        resp = await live_client.post("/generate", json=payload)
        # Pydantic or endpoint validation catches invalid provider
        assert resp.status_code in (400, 422)

    @pytest.mark.asyncio
    async def test_generate_live_success_with_groq(self, live_client, monkeypatch):
        monkeypatch.setattr(settings, "groq_api_key", SecretStr("gsk_real_test_key_123"))
        payload = {
            "opportunity_id": "opp-live-3",
            "original_code": "def fn(items, allowed):\n    for item in items:\n        if item in allowed:\n            pass\n",
            "language": "python",
            "pattern": "PY-MEM-001",
        }
        groq_resp = json.dumps({
            "candidate_code": "def fn(): return 'optimized'",
            "explanation": "Optimized via Groq live provider",
        })
        with patch.object(GroqProvider, "_call_api", return_value=groq_resp):
            resp = await live_client.post("/generate", json=payload)
            assert resp.status_code == 200
            data = resp.json()
            assert data["origin"] == "groq"
            assert data["provider"] == "groq"
            assert "optimized" in data["optimized_code"]

    @pytest.mark.asyncio
    async def test_detect_live_mode_rule_baseline(self, live_client):
        payload = {
            "features": {
                "file_path": "src/example.py",
                "symbol": "process_batch",
                "language": "python",
                "cyclomatic_complexity": 14,
                "loop_depth": 3,
                "has_nested_loops": True,
                "repeated_calls_in_loop": False,
                "large_alloc_in_loop": False,
                "has_unsafe_eval": False,
                "has_side_effects": False,
                "loc": 45,
                "source_range": {"start_line": 10, "end_line": 55},
            }
        }
        resp = await live_client.post("/detect", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_opportunity"] is True
        assert data["confidence_kind"] == "rule_based"
