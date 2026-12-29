"""Correctness and routing tests for the isolated Phase 9 v10 recipes."""
from __future__ import annotations

import ast
import hashlib

import pytest

from generation.pattern_registry import PATTERNS, RefusalReason, resolve
from generation.providers.demo import _detect_and_rewrite


@pytest.mark.parametrize("family,pattern,ns", [
    ("pair_route_windows", "PY-ORDERED-MULTI-MATCH-001", "P9_NL_001"),
    ("render_station_receipts", "PY-LAZY-JOIN-HOIST-001", "P9_LI_001"),
    ("resolve_archive_profiles", "PY-REPEATED-DICT-LOOKUP-001", "P9_RL_001"),
])
def test_v10_rewrite_preflight_matches_exact_family(family, pattern, ns):
    from GreenCode_AI_Dataset.phase_9.family_specs_v10 import FAMILIES
    spec = FAMILIES[ns]
    result = resolve(pattern, spec["source"], "demo", contract_version="v10.0", category=spec["category"])
    assert result.applicable
    rewritten, _ = _detect_and_rewrite(spec["source"], pattern)
    assert ast.parse(rewritten)
    assert family in rewritten
    assert "v10.0" == spec["contract_version"]


def _load(source: str, function: str):
    namespace = {}
    exec(compile(source, "<candidate-test>", "exec"), namespace)
    return namespace[function]


def test_ordered_route_index_preserves_all_pairs_duplicates_identity_and_empty_cases():
    from GreenCode_AI_Dataset.phase_9.family_specs_v10 import FAMILIES
    source = FAMILIES["P9_NL_001"]["source"]
    candidate = _load(_detect_and_rewrite(source, "PY-ORDERED-MULTI-MATCH-001")[0], "pair_route_windows")
    trip_a = {"route_key": "a"}
    trip_b = {"route_key": "b"}
    win_a1, win_a2, win_b = {"route_key": "a"}, {"route_key": "a"}, {"route_key": "b"}
    result = candidate([trip_a, trip_a, trip_b], [win_a1, win_a2, win_b])
    assert result == [(trip_a, win_a1), (trip_a, win_a2), (trip_a, win_a1), (trip_a, win_a2), (trip_b, win_b)]
    assert result[0][0] is trip_a and result[1][1] is win_a2
    assert candidate([], [{ }]) == []
    assert candidate([{}], []) == []
    with pytest.raises(KeyError):
        candidate([{}], [{"route_key": "x"}])


def test_lazy_tariff_join_is_lazy_for_empty_stations_and_matches_supported_values():
    from GreenCode_AI_Dataset.phase_9.family_specs_v10 import FAMILIES
    source = FAMILIES["P9_LI_001"]["source"]
    candidate = _load(_detect_and_rewrite(source, "PY-LAZY-JOIN-HOIST-001")[0], "render_station_receipts")
    assert candidate([], object()) == []
    assert candidate(["A", "A"], ["day", "night"]) == ["Aday / night", "Aday / night"]
    assert candidate(["A"], []) == ["A"]
    # A generator is outside the optimized profile; the source behavior is retained.
    assert candidate(["A", "B"], (part for part in ["x", "y"])) == ["Ax / y", "B"]


def test_repeated_lookup_cache_distinguishes_absent_and_present_none():
    from GreenCode_AI_Dataset.phase_9.family_specs_v10 import FAMILIES
    source = FAMILIES["P9_RL_001"]["source"]
    candidate = _load(_detect_and_rewrite(source, "PY-REPEATED-DICT-LOOKUP-001")[0], "resolve_archive_profiles")
    records = [{"archive_code": "present"}, {"archive_code": "absent"}, {"archive_code": "present"}]
    assert candidate(records, {"present": None}) == [None, None, None]
    assert candidate([{"archive_code": "x"}, {"archive_code": "x"}], {"x": "value"}) == ["value", "value"]
    with pytest.raises(KeyError):
        candidate([{}], {})


def test_registry_fails_closed_for_provider_contract_and_task_mismatch():
    from GreenCode_AI_Dataset.phase_9.family_specs_v10 import FAMILIES
    spec = FAMILIES["P9_NL_001"]
    assert resolve(spec["pattern"], spec["source"], "groq", contract_version="v10.0").reason is RefusalReason.UNSUPPORTED_PROVIDER
    assert resolve(spec["pattern"], spec["source"], "demo", contract_version="v9").reason is RefusalReason.CONTRACT_VERSION_MISMATCH
    assert resolve(spec["pattern"], "def unrelated(x):\n    return x\n", "demo", contract_version="v10.0").reason is RefusalReason.NOT_APPLICABLE
    assert PATTERNS[spec["pattern"]].providers == ("demo",)


def test_all_three_v10_routes_are_demo_only_in_registry():
    v10_ids = {"PY-ORDERED-MULTI-MATCH-001", "PY-LAZY-JOIN-HOIST-001", "PY-REPEATED-DICT-LOOKUP-001"}
    assert v10_ids.issubset(set(PATTERNS))
    for pattern in v10_ids:
        assert PATTERNS[pattern].providers == ("demo",)


@pytest.mark.asyncio
async def test_api_route_uses_registry_and_returns_lineage(monkeypatch):
    from app.routers import generate as generate_module
    from app.schemas.models import GenerateRequest

    family = __import__("GreenCode_AI_Dataset.phase_9.family_specs_v10", fromlist=["FAMILIES"]).FAMILIES["P9_NL_001"]
    monkeypatch.setattr(generate_module.settings, "greencode_mode", "mock")
    request = GenerateRequest(opportunity_id="pilot", original_code=family["source"], pattern=family["pattern"],
                              category=family["category"], provider="demo", pattern_version="1.0.0",
                              contract_version="v10.0")
    response = await generate_module.generate(request)
    assert response.pattern_id == family["pattern"]
    assert response.pattern_version == "1.0.0"
    assert response.contract_version == "v10.0"
    assert response.prompt_version == "phase9-demo-v10.0"
    assert response.candidate_sha256 == hashlib.sha256(response.optimized_code.encode("utf-8")).hexdigest()


@pytest.mark.asyncio
async def test_api_refuses_unregistered_provider_before_generation(monkeypatch):
    from fastapi import HTTPException
    from app.routers import generate as generate_module
    from app.schemas.models import GenerateRequest

    family = __import__("GreenCode_AI_Dataset.phase_9.family_specs_v10", fromlist=["FAMILIES"]).FAMILIES["P9_LI_001"]
    request = GenerateRequest(opportunity_id="pilot", original_code=family["source"], pattern=family["pattern"],
                              category=family["category"], provider="groq", contract_version="v10.0")
    with pytest.raises(HTTPException) as error:
        await generate_module.generate(request)
    assert error.value.status_code == 422
    assert error.value.detail["reason"] == "UNSUPPORTED_PROVIDER"


@pytest.mark.asyncio
async def test_provider_classes_enforce_registry_even_when_called_directly():
    from app.config import Settings
    from app.schemas.models import GenerateRequest
    from generation.providers.base import ProviderError
    from generation.providers.chain import ProviderChain
    from generation.providers.groq import GroqProvider
    from generation.providers.ollama import OllamaProvider

    family = __import__("GreenCode_AI_Dataset.phase_9.family_specs_v10", fromlist=["FAMILIES"]).FAMILIES["P9_RL_001"]
    request = GenerateRequest(opportunity_id="pilot", original_code=family["source"], pattern=family["pattern"],
                              category=family["category"], contract_version="v10.0")
    settings = Settings(_env_file=None)
    for provider in (GroqProvider(settings), OllamaProvider(settings), ProviderChain(settings, providers=[])):
        with pytest.raises(ProviderError, match="UNSUPPORTED_PROVIDER"):
            await provider.generate(request)
