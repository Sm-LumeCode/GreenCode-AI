"""Integration tests for the mock server — verifies Member 3 can integrate today."""
from __future__ import annotations

import pytest
from httpx import AsyncClient, ASGITransport

# Force mock mode before importing app
import os
os.environ["GREENCODE_MODE"] = "mock"

from app.main import app  # noqa: E402


@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c


class TestHealthEndpoint:
    @pytest.mark.asyncio
    async def test_health_returns_ok(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"

    @pytest.mark.asyncio
    async def test_health_reports_mock_mode(self, client):
        resp = await client.get("/health")
        assert resp.json()["mode"] == "mock"

    @pytest.mark.asyncio
    async def test_health_has_service_version(self, client):
        resp = await client.get("/health")
        assert "service_version" in resp.json()


class TestDetectEndpoint:
    @pytest.mark.asyncio
    async def test_detect_returns_shaped_response(self, client):
        payload = {
            "features": {
                "file_path": "src/example.py",
                "symbol": "process_batch",
                "language": "python",
                "cyclomatic_complexity": 12,
                "loop_depth": 3,
                "has_nested_loops": True,
                "repeated_calls_in_loop": True,
                "large_alloc_in_loop": False,
                "has_unsafe_eval": False,
                "has_side_effects": False,
                "loc": 45,
                "source_range": {"start_line": 10, "end_line": 55},
            }
        }
        resp = await client.post("/detect", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert "service_version" in data
        assert "opportunity_id" in data
        assert "confidence" in data
        assert "value_kind" in data["confidence"]
        assert "safety_vetoed" in data

    @pytest.mark.asyncio
    async def test_detect_confidence_has_value_kind(self, client):
        payload = {
            "features": {
                "file_path": "f.py", "symbol": "fn", "language": "python",
                "cyclomatic_complexity": 5, "loop_depth": 1,
                "has_nested_loops": False, "repeated_calls_in_loop": False,
                "large_alloc_in_loop": False, "has_unsafe_eval": False,
                "has_side_effects": False, "loc": 10,
                "source_range": {"start_line": 1, "end_line": 10},
            }
        }
        resp = await client.post("/detect", json=payload)
        conf = resp.json()["confidence"]
        assert conf["value_kind"] in ("measured", "estimated", "predicted", "unavailable")


class TestGenerateEndpoint:
    @pytest.mark.asyncio
    async def test_generate_rejects_unsupported_transformation(self, client):
        resp = await client.post("/generate", json={
            "opportunity_id": "opp-unsupported",
            "original_code": "x = 1",
            "language": "python",
            "pattern": "R-LOOP-NESTED",
            "provider": "demo",
        })
        assert resp.status_code == 422
        assert "supported actionable transformation" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_generate_rejects_safety_vetoed_source(self, client):
        resp = await client.post("/generate", json={
            "opportunity_id": "opp-unsafe",
            "original_code": (
                "def fn(items, allowed):\n"
                "    for item in items:\n"
                "        eval('item in allowed')\n"
            ),
            "language": "python",
            "pattern": "PY-MEM-001",
            "provider": "demo",
        })
        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_generate_returns_candidate(self, client):
        payload = {
            "opportunity_id": "00000000-0000-0000-0000-000000000001",
            "original_code": "def fn(items, allowed):\n    for item in items:\n        if item in allowed:\n            pass\n",
            "language": "python",
            "pattern": "PY-MEM-001",
            "provider": "demo",
        }
        resp = await client.post("/generate", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["origin"] == "demo_template"
        assert data["provider"] == "demo"
        assert data["label"] == "Demo Candidate"
        assert data["value_kind"] == "unavailable"

    @pytest.mark.asyncio
    async def test_generate_has_service_version(self, client):
        payload = {
            "opportunity_id": "opp-1",
            "original_code": "def fn(items, allowed):\n    for item in items:\n        if item in allowed:\n            pass\n",
            "language": "python",
            "pattern": "PY-MEM-001",
            "provider": "demo",
        }
        resp = await client.post("/generate", json=payload)
        assert "service_version" in resp.json()


class TestRankEndpoint:
    @pytest.mark.asyncio
    async def test_rank_returns_ranked_list(self, client):
        payload = {
            "candidates": [
                {
                    "candidate_id": "00000000-0000-0000-0000-000000000002",
                    "opportunity_id": "00000000-0000-0000-0000-000000000001",
                    "safety_vetoed": False,
                    "verification_passed": True,
                    "runtime_speedup": {"value": 1.8, "value_kind": "measured"},
                }
            ]
        }
        resp = await client.post("/rank", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert "service_version" in data
        assert isinstance(data["ranked"], list)
        ranked = data["ranked"][0]
        assert "score" in ranked
        assert ranked["status"] == "verified"
        assert ranked["rank"] == 1
        assert ranked["score"]["value_kind"] == "measured"
        assert 0.0 < ranked["score"]["value"] <= 1.0
        assert ranked["explanation"]

    @pytest.mark.asyncio
    async def test_rank_does_not_recommend_without_performance_evidence(self, client):
        payload = {
            "candidates": [{
                "candidate_id": "without-evidence",
                "opportunity_id": "opp",
                "verification_passed": True,
            }]
        }
        response = await client.post("/rank", json=payload)
        ranked = response.json()["ranked"][0]
        assert ranked["status"] == "not_recommended"
        assert ranked["score"] is None
        assert ranked["rank"] is None


class TestFeedbackEndpoint:
    @pytest.mark.asyncio
    async def test_feedback_returns_response(self, client):
        payload = {
            "candidate_id": "c1",
            "opportunity_id": "o1",
            "decision": "accept",
            "consent": True,
        }
        resp = await client.post("/feedback", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert "service_version" in data
        assert "logged" in data
