"""
Integration tests for CLI interface (services.analysis.cli).
"""
import json
import os
import subprocess
import sys
import tempfile
import pytest


def run_cli(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    # __file__ is in GreenCode-AI/services/analysis/tests/test_cli.py
    # Three levels up (..) gets to GreenCode-AI root
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    cmd = [sys.executable, "-m", "services.analysis.cli"] + list(args)
    env = os.environ.copy()
    env["PYTHONPATH"] = repo_root + os.pathsep + env.get("PYTHONPATH", "")

    return subprocess.run(
        cmd,
        input=stdin,
        text=True,
        capture_output=True,
        cwd=repo_root,
        env=env,
    )


def test_cli_analyze_valid_file(sample_safe_code):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(sample_safe_code)
        temp_file = f.name

    try:
        proc = run_cli("analyze", "--file", temp_file)
        assert proc.returncode == 0

        # Stdout must be valid JSON conforming to FileAnalysisResponse
        payload = json.loads(proc.stdout)
        assert payload["status"] == "success"
        assert payload["summary"]["opportunities_found"] == 1
        assert payload["summary"]["safe_opportunities"] == 1
        assert len(payload["findings"]) == 1
        assert payload["findings"][0]["safety"]["status"] == "safe"
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)


def test_cli_analyze_syntax_error():
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write("def broken(\n   return\n")
        temp_file = f.name

    try:
        proc = run_cli("analyze", "--file", temp_file)
        assert proc.returncode == 2

        payload = json.loads(proc.stdout)
        assert payload["status"] == "syntax_error"
        assert "SyntaxError" in payload["error_message"]
    finally:
        if os.path.exists(temp_file):
            os.remove(temp_file)


def test_cli_missing_file():
    proc = run_cli("analyze", "--file", "non_existent_file_12345.py")
    assert proc.returncode == 1

    payload = json.loads(proc.stdout)
    assert payload["status"] == "error"
    assert "does not exist" in payload["error_message"]


def test_cli_analyze_stdin():
    code = """def search(items):
    allowed = [10, 20, 30, 40, 50, 60]
    for x in items:
        if 10 in allowed:
            pass
"""
    proc = run_cli("analyze", "--file", "virtual.py", "--stdin", stdin=code)
    assert proc.returncode == 0

    payload = json.loads(proc.stdout)
    assert payload["status"] == "success"
    assert payload["summary"]["opportunities_found"] == 1
    assert payload["findings"][0]["safety"]["status"] == "safe"


def test_extension_bridge_benchmark_uses_canonical_analysis_cli():
    """Exercise the actual extension bridge -> canonical CLI -> BenchmarkEngine path."""
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    bridge = os.path.join(repo_root, "extension", "python", "bridge.py")
    payload = json.dumps({
        "original_source": "sum(range(1000))\n",
        "optimized_source": "sum(range(100))\n",
        "iterations": 2,
        "warmup_runs": 0,
    })
    proc = subprocess.run(
        [sys.executable, bridge, "--backend-path", repo_root, "benchmark-candidates", "--stdin"],
        input=payload, text=True, capture_output=True, cwd=repo_root,
    )
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["original"]["status"] == "success"
    assert result["optimized"]["status"] == "success"
    assert result["original"]["iterations_requested"] == result["optimized"]["iterations_requested"] == 2
    assert result["energy_comparison"]["is_valid_comparison"] is False
    assert result["energy_comparison"]["original_energy"]["status"] == "unavailable"
    assert "No hardware power model" in result["energy_comparison"]["original_energy"]["explanation"]


def test_extension_bridge_benchmark_estimates_both_candidates_with_configured_power():
    """Configured TDP and documented RAM factor survive bridge/CLI JSON path."""
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    bridge = os.path.join(repo_root, "extension", "python", "bridge.py")
    source = '''\
def find_requested_records():
    records = [{"id": i, "name": f"Learner {i:04d}"} for i in range(100)]
    requested_ids = [i for i in range(0, 100, 3)] + [99, 0]
    found = []
    for requested_id in requested_ids:
        for record in records:
            if record["id"] == requested_id:
                found.append(record["name"])
                break
    return found
    print(len(find_requested_records()))
'''
    optimized = source.replace(
        "    found = []\n    for requested_id in requested_ids:\n        for record in records:\n            if record[\"id\"] == requested_id:\n                found.append(record[\"name\"])\n                break",
        "    records_by_id = {record[\"id\"]: record[\"name\"] for record in records}\n    found = [records_by_id[requested_id] for requested_id in requested_ids if requested_id in records_by_id]",
    )
    payload = json.dumps({
        "original_source": source,
        "optimized_source": optimized,
        "iterations": 2,
        "warmup_runs": 0,
        "cpu_tdp_watts": 45.0,
        "cpu_idle_watts": 0.0,
        "memory_power_watts_per_gb": 0.38,
    })
    proc = subprocess.run(
        [sys.executable, bridge, "--backend-path", repo_root, "benchmark-candidates", "--stdin"],
        input=payload, text=True, capture_output=True, cwd=repo_root,
    )
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["original"]["status"] == result["optimized"]["status"] == "success"
    assert result["original"]["iterations_requested"] == result["optimized"]["iterations_requested"] == 2
    assert result["original"]["warmup_runs"] == result["optimized"]["warmup_runs"] == 0
    assert result["original"]["energy"]["status"] == result["optimized"]["energy"]["status"] == "estimated"
    assert isinstance(result["original"]["energy"]["joules"], (int, float))
    assert isinstance(result["optimized"]["energy"]["joules"], (int, float))
    assert result["energy_comparison"]["is_valid_comparison"] is True


def test_extension_bridge_verification_uses_canonical_analysis_cli():
    """Exercise verification from the extension bridge through the analysis CLI."""
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    bridge = os.path.join(repo_root, "extension", "python", "bridge.py")
    payload = json.dumps({
        "original_source": "def f(x):\n    return x + 1\n",
        "optimized_snippet": "def f(x):\n    return x + 2\n",
        "start_line": 1,
        "end_line": 2,
        "candidate_id": "bridge-test",
        "opportunity_id": "bridge-test",
    })
    proc = subprocess.run(
        [sys.executable, bridge, "--backend-path", repo_root, "verify-candidate", "--file", "candidate.py", "--stdin"],
        input=payload, text=True, capture_output=True, cwd=repo_root,
    )
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout)
    assert result["verification_passed"] is True
