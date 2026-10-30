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
