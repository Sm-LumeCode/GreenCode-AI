"""Tests for LLM generation providers."""
from __future__ import annotations

import pytest

from app.schemas.models import GenerateRequest
from generation.providers.demo import DemoProvider


class TestDemoProvider:
    @pytest.mark.asyncio
    async def test_returns_candidate_response(self):
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="test-opp-001",
            original_code="def fn(items):\n  result = []\n  for i in items:\n    result.append(i)\n  return result",
            language="python",
            pattern="R-LOOP-NESTED",
            provider="demo",
        )
        response = await provider.generate(req)
        assert response.opportunity_id == "test-opp-001"
        assert response.optimized_code != ""
        assert response.explanation != ""

    @pytest.mark.asyncio
    async def test_origin_is_always_demo(self):
        """origin and provider must be set by our code, never from model output."""
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="opp-002",
            original_code="x = 1",
            language="python",
            pattern="R-COMPLEXITY-HIGH",
            provider="demo",
        )
        response = await provider.generate(req)
        assert response.origin == "demo"
        assert response.provider == "demo"

    @pytest.mark.asyncio
    async def test_label_is_demo_candidate(self):
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="opp-003",
            original_code="x = 1",
            language="python",
            pattern="R-REPEATED-CALL",
            provider="demo",
        )
        response = await provider.generate(req)
        assert response.label == "Demo Candidate"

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
