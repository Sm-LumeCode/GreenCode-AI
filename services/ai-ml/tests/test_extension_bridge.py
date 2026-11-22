"""Regression coverage for the packaged extension's Python bridge."""
from __future__ import annotations

import contextlib
import io
import json
import sys
from typing import Callable, cast
from types import SimpleNamespace
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from extension.python.bridge import _analyze_code_content, _safe_error_message, resolve_greencode_path
import extension.python.bridge as bridge_module
from app.schemas.models import CandidateResponse
from services.analysis.benchmarking.engine import BenchmarkEngine
from app.routers.generate import _preserves_first_record_match


PARAMETER_SOURCE = '''\
def filter_authorized_users(login_attempts, authorized_ids):
    valid_count = 0
    for user_id in login_attempts:
        if user_id in authorized_ids:
            valid_count += 1
    return valid_count
'''

SAFE_LITERAL_SOURCE = '''\
def filter_authorized_users():
    attempts = [101, 102, 105, 999]
    authorized_ids = [101, 102, 103, 104, 105]
    valid_count = 0
    for user_id in attempts:
        if 101 in authorized_ids:
            valid_count += 1
    return valid_count
'''

NESTED_RECORD_SOURCE = '''\
def find_requested_records():
    records = [{"id": i, "name": f"Learner {i:04d}"} for i in range(1000)]
    requested_ids = [i for i in range(0, 1000, 3)]

    found = []

    for requested_id in requested_ids:
        for record in records:
            if record["id"] == requested_id:
                found.append(record["name"])
                break

    return found
'''

EVENT_MATCH_SOURCE = '''\
def matching_events():
    active_ids = [f"u{i}" for i in range(900)]
    events = [(f"u{i % 1100}", i) for i in range(2400)]
    matches = []
    for event in events:
        for active_id in active_ids:
            if event[0] == active_id:
                matches.append(event)
                break
    return matches
'''

SHIPPING_SOURCE = '''\
def invoice_totals():
    orders = [((i % 80) + 20) * 1.0 for i in range(1200)]
    totals = []
    for amount in orders:
        surcharge_rate = sum((part * 0.0001) for part in range(1, 501))
        tax_rate = 0.0825
        totals.append(round(amount * (1 + surcharge_rate + tax_rate), 2))
    return totals
'''

CATEGORY_SOURCE = '''\
def category_counts():
    products = [{"category": f"cat-{i % 80}"} for i in range(8000)]
    categories = [f"cat-{i}" for i in range(80)]
    counts = {}
    for category in categories:
        count = 0
        for product in products:
            if product["category"] == category:
                count += 1
        counts[category] = count
    return counts
'''


def _with_env(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    for name, value in values.items():
        monkeypatch.setenv(name, value)


def test_bridge_resolves_this_repository_and_selects_demo_only_in_mock(monkeypatch, tmp_path):
    _with_env(monkeypatch, GREENCODE_MODE="mock", LLM_PROVIDER="groq")
    assert resolve_greencode_path() == str(REPO_ROOT)
    result = _analyze_code_content(str(REPO_ROOT), "fixture.py", SAFE_LITERAL_SOURCE)
    assert result["status"] == "success"
    opportunity = result["opportunities"][0]
    assert opportunity["provider"] == "demo"
    assert opportunity["generation_status"] == "ok"
    assert opportunity["verification_passed"] is True
    assert opportunity["patch"]["optimized_code"] != SAFE_LITERAL_SOURCE
    original_ns: dict[str, object] = {}
    optimized_ns: dict[str, object] = {}
    exec(compile(SAFE_LITERAL_SOURCE, "original.py", "exec"), original_ns)
    exec(compile(opportunity["patch"]["optimized_code"], "optimized.py", "exec"), optimized_ns)
    original_fn = cast(Callable[[], int], original_ns["filter_authorized_users"])
    optimized_fn = cast(Callable[[], int], optimized_ns["filter_authorized_users"])
    assert original_fn() == optimized_fn() == 4

    original_path = tmp_path / "original.py"
    optimized_path = tmp_path / "optimized.py"
    original_path.write_text(SAFE_LITERAL_SOURCE, encoding="utf-8")
    optimized_path.write_text(opportunity["patch"]["optimized_code"], encoding="utf-8")
    comparison = BenchmarkEngine(default_iterations=2, default_warmup=1).compare(
        str(original_path), str(optimized_path), is_file_path=True
    )
    assert comparison.is_valid_comparison is True
    assert comparison.original.iterations_completed == 2
    assert comparison.optimized.iterations_completed == 2


def test_unknown_parameter_hashability_is_withheld(monkeypatch):
    _with_env(monkeypatch, GREENCODE_MODE="mock", LLM_PROVIDER="groq")
    result = _analyze_code_content(str(REPO_ROOT), "fixture.py", PARAMETER_SOURCE)
    assert result["status"] == "warning"
    assert "could not be proven" in result["message"]
    assert result["opportunities"] == []


def test_unhashable_literal_is_not_presented_as_optimization(monkeypatch):
    _with_env(monkeypatch, GREENCODE_MODE="mock", LLM_PROVIDER="groq")
    unsafe = '''\
def f():
    attempts = [[101]]
    authorized_ids = [[101]]
    for user_id in attempts:
        if user_id in authorized_ids:
            pass
'''
    result = _analyze_code_content(str(REPO_ROOT), "unsafe.py", unsafe)
    assert result["status"] == "warning"
    assert result["opportunities"] == []


def test_sample_program_output_is_three():
    source = (REPO_ROOT / "examples" / "python_sample" / "filter_authorized_users.py").read_text(encoding="utf-8")
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(source, "filter_authorized_users.py", "exec"), {"__name__": "__main__"})
    assert output.getvalue().strip() == "Valid logins: 3"


def test_provider_error_redacts_groq_secret(monkeypatch):
    secret = "gsk_123456789012345678901234567890"
    monkeypatch.setenv("GROQ_API_KEY", secret)
    assert secret not in _safe_error_message(RuntimeError(f"API rejected {secret}"))


@pytest.mark.parametrize(
    ("candidate", "expected"),
    [("def f():\n    return 2\n", True), ("def f():\n    return (\n", False)],
)
def test_accept_time_bridge_reverification(candidate, expected, monkeypatch, capsys):
    source = "def f():\n    return 1\n"
    monkeypatch.setattr(bridge_module.sys, "stdin", io.StringIO(json.dumps({
        "original_source": source,
        "optimized_snippet": candidate,
        "start_line": 1,
        "end_line": 2,
        "candidate_id": "candidate-test",
        "opportunity_id": "op-test",
    })))
    bridge_module.cmd_verify_candidate(SimpleNamespace(backend_path=str(REPO_ROOT), file="fixture.py"))
    response = json.loads(capsys.readouterr().out)
    assert response["verification_passed"] is expected


def test_live_bridge_selects_configured_groq_provider(monkeypatch):
    monkeypatch.setenv("GREENCODE_MODE", "live")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    import app.routers.generate as generate_module
    seen: list[str | None] = []

    async def fake_generate(request):
        seen.append(request.provider)
        return CandidateResponse(
            opportunity_id=request.opportunity_id,
            optimized_code=SAFE_LITERAL_SOURCE.replace("if 101 in authorized_ids:", "if 101 in authorized_ids_set:").replace(
                "    valid_count = 0", "    authorized_ids_set = set(authorized_ids)\n    valid_count = 0"
            ),
            explanation="Static fixture rewrite.",
            origin="groq", provider="groq", status="ok",
        )

    monkeypatch.setattr(generate_module, "generate", fake_generate)
    result = _analyze_code_content(str(REPO_ROOT), "fixture.py", SAFE_LITERAL_SOURCE)
    assert result["status"] == "success"
    assert seen == ["groq"]
    assert result["opportunities"][0]["patch"]["provider_mode"] == "live"


@pytest.mark.parametrize("candidate_code", ["", SAFE_LITERAL_SOURCE])
def test_empty_or_unchanged_candidate_is_not_success(monkeypatch, candidate_code):
    monkeypatch.setenv("GREENCODE_MODE", "mock")
    import app.routers.generate as generate_module

    async def fake_generate(request):
        return CandidateResponse(
            opportunity_id=request.opportunity_id,
            optimized_code=candidate_code,
            explanation="No change.", origin="demo_template", provider="demo",
        )

    monkeypatch.setattr(generate_module, "generate", fake_generate)
    if candidate_code:
        result = _analyze_code_content(str(REPO_ROOT), "fixture.py", SAFE_LITERAL_SOURCE)
        assert result["status"] == "warning"
        assert "unchanged" in result["message"]
    else:
        result = _analyze_code_content(str(REPO_ROOT), "fixture.py", SAFE_LITERAL_SOURCE)
        assert result["status"] == "warning"
        assert result["opportunities"] == []
        assert "empty candidate" in result["withheld_findings"][0]["reason"]


def test_exact_nested_record_example_generates_real_dictionary_candidate(monkeypatch, tmp_path):
    monkeypatch.setenv("GREENCODE_MODE", "mock")
    source_file = tmp_path / "records.py"
    source_file.write_text(NESTED_RECORD_SOURCE, encoding="utf-8")
    result = _analyze_code_content(str(REPO_ROOT), str(source_file), NESTED_RECORD_SOURCE)
    assert result["status"] == "success"
    opportunity = result["opportunities"][0]
    candidate = opportunity["patch"]["optimized_code"]
    assert candidate != NESTED_RECORD_SOURCE
    assert "records_by_id.setdefault" in candidate
    assert "requested_id in records_by_id" in candidate
    assert opportunity["verification_passed"] is True
    assert "+    records_by_id = {}" in opportunity["unified_diff"]
    assert "-        for record in records" in opportunity["unified_diff"]

    original_ns: dict[str, object] = {}
    optimized_ns: dict[str, object] = {}
    exec(compile(NESTED_RECORD_SOURCE, "original.py", "exec"), original_ns)
    exec(compile(candidate, "optimized.py", "exec"), optimized_ns)
    original_fn = cast(Callable[[], list[str]], original_ns["find_requested_records"])
    optimized_fn = cast(Callable[[], list[str]], optimized_ns["find_requested_records"])
    assert original_fn() == optimized_fn()
    assert source_file.read_text(encoding="utf-8") == NESTED_RECORD_SOURCE


def test_record_index_preserves_first_duplicate_and_omits_missing_ids(monkeypatch):
    monkeypatch.setenv("GREENCODE_MODE", "mock")
    source = NESTED_RECORD_SOURCE.replace(
        "range(1000)]", "range(4)]", 1
    ).replace(
        "{\"id\": i, \"name\": f\"Learner {i:04d}\"}",
        "{\"id\": i // 2, \"name\": f\"Learner {i:04d}\"}",
    ).replace("range(0, 1000, 3)", "range(0, 6)")
    result = _analyze_code_content(str(REPO_ROOT), "duplicates.py", source)
    assert result["status"] == "success"
    candidate = result["opportunities"][0]["patch"]["optimized_code"]
    original_ns: dict[str, object] = {}
    optimized_ns: dict[str, object] = {}
    exec(compile(source, "original.py", "exec"), original_ns)
    exec(compile(candidate, "optimized.py", "exec"), optimized_ns)
    original_fn = cast(Callable[[], list[str]], original_ns["find_requested_records"])
    optimized_fn = cast(Callable[[], list[str]], optimized_ns["find_requested_records"])
    assert original_fn() == ["Learner 0000", "Learner 0002"]
    assert optimized_fn() == original_fn()


def test_first_match_semantic_gate_accepts_setdefault_and_rejects_last_wins():
    assert _preserves_first_record_match('''\
def f(records, requested_ids):
    index = {}
    for record in records:
        index.setdefault(record["id"], record["name"])
    found = []
    for requested_id in requested_ids:
        if requested_id in index:
            found.append(index[requested_id])
    return found
''')
    assert not _preserves_first_record_match('''\
def f(records, requested_ids):
    index = {record["id"]: record["name"] for record in records}
    found = []
    for requested_id in requested_ids:
        if requested_id in index:
            found.append(index[requested_id])
    return found
''')


def test_workspace_scan_discovers_all_python_files_keeps_multiple_results_and_continues_errors(monkeypatch, tmp_path, capsys):
    root = tmp_path / "demo"
    root.mkdir()
    for index in range(12):
        # Include a test_ filename: supported Python source must not be silently filtered.
        name = "test_example.py" if index == 0 else f"example_{index}.py"
        (root / name).write_text("# fixture\n", encoding="utf-8")

    def fake_analyze(_repo, filepath, _code):
        name = Path(filepath).name
        if name == "example_1.py":
            raise RuntimeError("intentional per-file failure")
        if name == "example_2.py":
            return {"status": "success", "opportunities": [], "detected_findings": [], "summary": {}}
        if name == "example_3.py":
            opps = [
                {"id": "finding-a", "function_name": "f", "patch": {"line_start": 1, "line_end": 2}},
                {"id": "finding-b", "function_name": "g", "patch": {"line_start": 3, "line_end": 4}},
                {"id": "finding-a", "function_name": "f", "patch": {"line_start": 1, "line_end": 2}},
            ]
            findings = [
                {"id": "finding-a", "pattern": "P", "symbol": "f", "start_line": 1, "end_line": 2},
                {"id": "finding-a", "pattern": "P", "symbol": "f", "start_line": 1, "end_line": 2},
                {"id": "finding-b", "pattern": "P", "symbol": "g", "start_line": 3, "end_line": 4},
            ]
            return {"status": "success", "opportunities": opps, "detected_findings": findings, "summary": {}}
        return {"status": "success", "opportunities": [], "detected_findings": [], "summary": {}}

    monkeypatch.setattr(bridge_module, "_analyze_code_content", fake_analyze)
    bridge_module.cmd_scan_workspace(type("Args", (), {"backend_path": str(REPO_ROOT), "dir": str(root)})())
    response = __import__("json").loads(capsys.readouterr().out)
    assert response["summary"]["total_python_files_discovered"] == 12
    assert response["summary"]["total_files_analyzed"] == 12
    assert response["summary"]["files_with_errors"] == 1
    assert response["summary"]["files_with_no_findings"] == 10
    assert len(response["files"][str(root / "example_3.py")]["opportunities"]) == 2
    assert len(response["files"][str(root / "example_3.py")]["detected_findings"]) == 2
    assert response["files"][str(root / "example_1.py")]["analysis_status"] == "error"
    assert str(root / "test_example.py") in response["files"]


def _generated_candidate(monkeypatch, source: str, pattern: str, name: str = "demo.py"):
    monkeypatch.setenv("GREENCODE_MODE", "mock")
    result = _analyze_code_content(str(REPO_ROOT), name, source)
    assert result["status"] == "success", result.get("message")
    matches = [opp for opp in result["opportunities"] if opp["patch"].get("provider") == "demo"]
    assert len(matches) == 1
    opportunity = matches[0]
    assert opportunity["id"].endswith(pattern)
    assert opportunity["patch"]["optimized_code"] != source
    assert opportunity["verification_passed"] is True
    return opportunity["patch"]["optimized_code"]


def _call_function(source: str, function: str):
    namespace: dict[str, object] = {"__name__": "test_candidate"}
    exec(compile(source, f"{function}.py", "exec"), namespace)
    candidate = cast(Callable[[], object], namespace[function])
    return candidate()


def test_event_active_user_rule_preserves_order_duplicates_and_empty_inputs(monkeypatch):
    optimized = _generated_candidate(monkeypatch, EVENT_MATCH_SOURCE, "PY-EVENT-SET-001")
    original_result = cast(list[tuple[str, int]], _call_function(EVENT_MATCH_SOURCE, "matching_events"))
    candidate_result = cast(list[tuple[str, int]], _call_function(optimized, "matching_events"))
    assert candidate_result == original_result
    assert len(candidate_result) == 2000
    assert candidate_result[0] == ("u0", 0)
    # Repeated event IDs are distinct event values and must remain in their original order.
    assert candidate_result[0] != candidate_result[1100]

    empty_events = EVENT_MATCH_SOURCE.replace("range(2400)", "range(0)")
    optimized_empty = _generated_candidate(monkeypatch, empty_events, "PY-EVENT-SET-001", "empty_events.py")
    assert _call_function(empty_events, "matching_events") == []
    assert _call_function(optimized_empty, "matching_events") == []
    empty_active_ids = EVENT_MATCH_SOURCE.replace("range(900)", "range(0)")
    optimized_empty_ids = _generated_candidate(monkeypatch, empty_active_ids, "PY-EVENT-SET-001", "empty_active_ids.py")
    assert _call_function(empty_active_ids, "matching_events") == []
    assert _call_function(optimized_empty_ids, "matching_events") == []


def test_shipping_surcharge_rule_preserves_exact_float_rounding_and_empty_orders(monkeypatch):
    optimized = _generated_candidate(monkeypatch, SHIPPING_SOURCE, "PY-INVARIANT-HOIST-001")
    expected = cast(list[float], _call_function(SHIPPING_SOURCE, "invoice_totals"))
    actual = cast(list[float], _call_function(optimized, "invoice_totals"))
    assert actual == expected
    assert [repr(v) for v in actual] == [repr(v) for v in expected]

    empty_orders = SHIPPING_SOURCE.replace("range(1200)", "range(0)")
    optimized_empty = _generated_candidate(monkeypatch, empty_orders, "PY-INVARIANT-HOIST-001", "empty_orders.py")
    assert _call_function(empty_orders, "invoice_totals") == []
    assert _call_function(optimized_empty, "invoice_totals") == []


def test_category_count_rule_preserves_order_counts_missing_categories_and_empty_products(monkeypatch):
    optimized = _generated_candidate(monkeypatch, CATEGORY_SOURCE, "PY-CATEGORY-COUNT-001")
    expected = cast(dict[str, int], _call_function(CATEGORY_SOURCE, "category_counts"))
    actual = cast(dict[str, int], _call_function(optimized, "category_counts"))
    assert actual == expected
    assert list(actual) == list(expected)
    assert len(actual) == 80 and set(actual.values()) == {100}

    missing_category = CATEGORY_SOURCE.replace("range(80)]", "range(81)]", 1)
    optimized_missing = _generated_candidate(monkeypatch, missing_category, "PY-CATEGORY-COUNT-001", "missing_category.py")
    expected_missing = cast(dict[str, int], _call_function(missing_category, "category_counts"))
    actual_missing = cast(dict[str, int], _call_function(optimized_missing, "category_counts"))
    assert actual_missing == expected_missing
    assert list(actual_missing)[-1] == "cat-80" and actual_missing["cat-80"] == 0

    empty_products = CATEGORY_SOURCE.replace("range(8000)", "range(0)")
    optimized_empty = _generated_candidate(monkeypatch, empty_products, "PY-CATEGORY-COUNT-001", "empty_products.py")
    assert _call_function(empty_products, "category_counts") == _call_function(optimized_empty, "category_counts")


def test_unsafe_event_rule_is_reported_with_reason_and_no_candidate(monkeypatch):
    monkeypatch.setenv("GREENCODE_MODE", "mock")
    unsafe = '''\
def f(active_ids, events):
    matches = []
    for event in events:
        for active_id in active_ids:
            if event[0] == active_id:
                matches.append(event)
                break
    return matches
'''
    result = _analyze_code_content(str(REPO_ROOT), "unsafe_events.py", unsafe)
    finding = next(item for item in result["detected_findings"] if item["pattern"] == "PY-EVENT-SET-001")
    assert result["status"] == "warning"
    assert result["opportunities"] == []
    assert finding["safety_status"] == "uncertain"
    assert result["withheld_findings"]
    assert "local range-built strings" in result["withheld_findings"][0]["reason"]

