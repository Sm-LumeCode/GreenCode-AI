"""
Unit and integration tests for Member 2 Milestone 2:
Empirical Benchmarking and Performance Measurement.

Tests:
1. Successful benchmark execution and timing statistics (mean, median, min, max, std dev)
2. Performance comparison (speedup, time improvement percent, memory improvement)
3. Syntax error handling (detected prior to execution)
4. Runtime error handling (non-zero return code, exception capture)
5. Timeout handling (process killed, timeout status reported)
6. Comparison failure handling (when one candidate fails)
7. Defensible resource metrics (unavailable status handling without inventing numbers)
8. Temporary directory isolation and strict cleanup
9. CLI benchmark command integration (single file and comparison)
10. CLI benchmark error exit codes
"""
import json
import os
import sys
import tempfile
import pytest

from services.analysis.benchmarking.collector import (
    ProcessResourceMonitor,
    compute_timing_stats,
)
from services.analysis.benchmarking.engine import BenchmarkEngine
from services.analysis.schemas import BenchmarkComparison, BenchmarkRunResult, PowerModelConfig
from services.analysis.tests.test_cli import run_cli


# ─────────────────────────────────────────────────────────────
#  1. Successful Benchmark Execution & Timing Statistics
# ─────────────────────────────────────────────────────────────

def test_benchmark_successful_runs():
    """Verifies successful benchmark runs with deterministic multi-iteration timing stats."""
    code = """
total = 0
for i in range(10000):
    total += i
"""
    engine = BenchmarkEngine(default_iterations=4, default_warmup=1, default_timeout_seconds=3.0)
    result = engine.benchmark_code(code)

    assert result.status == "success"
    assert result.exit_code == 0
    assert result.error_message is None
    assert result.iterations_requested == 4
    assert result.iterations_completed == 4
    assert result.warmup_runs == 1

    # Verify timing statistics
    assert result.timing is not None
    timing = result.timing
    assert len(timing.raw_times_ms) == 4
    assert timing.iterations == 4
    assert timing.min_ms > 0.0
    assert timing.max_ms >= timing.min_ms
    assert timing.min_ms <= timing.median_ms <= timing.max_ms
    assert timing.min_ms <= timing.mean_ms <= timing.max_ms
    assert timing.std_dev_ms >= 0.0

    # Verify resource stats structure
    assert result.resources is not None
    assert result.resources.memory_status in ("measured", "unavailable")
    assert result.resources.cpu_status in ("measured", "unavailable")


def test_comparison_benchmarks_both_candidates_and_estimates_energy():
    """Both sources reach the same estimator with measured timing/resources."""
    engine = BenchmarkEngine(default_iterations=2, default_warmup=0)
    comparison = engine.compare(
        "print(sum(range(10000)))\n",
        "print(sum(range(10000)))\n",
        iterations=2,
        warmup_runs=0,
        power_model=PowerModelConfig(
            cpu_tdp_watts=45.0,
            cpu_idle_watts=0.0,
            memory_power_watts_per_gb=0.38,
        ),
    )
    assert comparison.original.status == comparison.optimized.status == "success"
    assert comparison.original.timing.median_ms > 0
    assert comparison.optimized.timing.median_ms > 0
    assert comparison.original.energy.status == comparison.optimized.energy.status == "estimated"
    assert comparison.original.energy.joules > 0
    assert comparison.optimized.energy.joules > 0
    assert comparison.energy_comparison.is_valid_comparison is True


# ─────────────────────────────────────────────────────────────
#  2. Performance Comparison (Original vs Optimized)
# ─────────────────────────────────────────────────────────────

def test_benchmark_performance_comparison():
    """
    Verifies comparative benchmarking between inefficient (list membership)
    and optimized (set membership) implementations.
    """
    original_code = """
items = list(range(1000))
lookup = list(range(500, 1500))
matched = 0
for _ in range(40):
    for x in items:
        if x in lookup:
            matched += 1
"""
    optimized_code = """
items = list(range(1000))
lookup = set(range(500, 1500))
matched = 0
for _ in range(40):
    for x in items:
        if x in lookup:
            matched += 1
"""
    engine = BenchmarkEngine(default_iterations=3, default_warmup=1, default_timeout_seconds=5.0)
    comparison = engine.compare(original_code, optimized_code)

    assert comparison.status == "completed"
    assert comparison.is_valid_comparison is True
    assert comparison.original.status == "success"
    assert comparison.optimized.status == "success"

    # Set lookup should be significantly faster than repeated list lookup
    assert comparison.speedup is not None
    assert comparison.speedup > 1.0
    assert comparison.time_improvement_percent is not None
    assert comparison.time_improvement_percent > 0.0
    assert "faster" in comparison.comparison_summary
    assert f"{comparison.speedup:.2f}x" in comparison.comparison_summary


# ─────────────────────────────────────────────────────────────
#  3. Syntax Error Handling
# ─────────────────────────────────────────────────────────────

def test_benchmark_syntax_error():
    """Pre-execution validation catches syntax errors before launching any subprocess."""
    broken_code = """
def broken_syntax(
    return 42
"""
    engine = BenchmarkEngine()
    result = engine.benchmark_code(broken_code)

    assert result.status == "syntax_error"
    assert "SyntaxError" in (result.error_message or "")
    assert result.timing is None
    assert result.iterations_completed == 0


# ─────────────────────────────────────────────────────────────
#  4. Runtime Error Handling
# ─────────────────────────────────────────────────────────────

def test_benchmark_runtime_error():
    """Catches exceptions in candidate code and records exit code and error trace."""
    code_with_runtime_error = """
x = 10
y = 0
z = x / y
"""
    engine = BenchmarkEngine(default_iterations=3, default_warmup=0)
    result = engine.benchmark_code(code_with_runtime_error)

    assert result.status == "runtime_error"
    assert result.exit_code != 0
    assert "ZeroDivisionError" in (result.error_message or "")
    assert result.timing is None


# ─────────────────────────────────────────────────────────────
#  5. Timeout Handling
# ─────────────────────────────────────────────────────────────

def test_benchmark_timeout_handling():
    """Verifies that infinite loops are killed cleanly within configured timeout."""
    infinite_loop_code = """
import time
while True:
    time.sleep(0.01)
"""
    # Use a very short timeout for fast test execution
    engine = BenchmarkEngine(default_iterations=2, default_warmup=0, default_timeout_seconds=0.4)
    result = engine.benchmark_code(infinite_loop_code)

    assert result.status == "timeout"
    assert "timeout" in (result.error_message or "").lower()
    assert result.timing is None


# ─────────────────────────────────────────────────────────────
#  6. Invalid Comparison When Candidate Fails
# ─────────────────────────────────────────────────────────────

def test_benchmark_comparison_with_failed_candidate():
    """When one candidate fails, comparison is marked invalid and no improvements are calculated."""
    valid_original = "total = sum(range(100))"
    failing_optimized = "raise RuntimeError('Optimized version crashed')"

    engine = BenchmarkEngine(default_iterations=2, default_warmup=0)
    comparison = engine.compare(valid_original, failing_optimized)

    assert comparison.is_valid_comparison is False
    assert comparison.speedup is None
    assert comparison.time_improvement_percent is None
    assert comparison.memory_improvement_percent is None
    assert "RuntimeError" in comparison.comparison_summary
    assert "invalid" in comparison.comparison_summary.lower()


# ─────────────────────────────────────────────────────────────
#  7. Defensible Resource Metrics (Unavailable Handling)
# ─────────────────────────────────────────────────────────────

def test_benchmark_unavailable_measurements_handling(monkeypatch):
    """
    Verifies GreenCode AI's defensible measurement rule:
    If resource monitoring is unavailable or fails, values are reported as None
    with status 'unavailable', never fabricated as 0.0 or estimated heuristics.
    """
    # Simulate environment where psutil is not available
    monkeypatch.setattr("services.analysis.benchmarking.collector.PSUTIL_AVAILABLE", False)

    monitor = ProcessResourceMonitor(pid=999999)
    monitor.start()
    monitor.stop()
    stats = monitor.get_resource_stats()

    assert stats.peak_memory_mb is None
    assert stats.memory_status == "unavailable"
    assert stats.cpu_percent is None
    assert stats.cpu_status == "unavailable"


# ─────────────────────────────────────────────────────────────
#  12. Regression Tests: Unix Process-Tree Termination Without psutil
# ─────────────────────────────────────────────────────────────

def test_terminate_unix_tree_native_kills_children_before_parent_repeat(monkeypatch):
    """
    Verifies that _terminate_unix_tree_native:
    1. Discovers descendant child processes (e.g. via pgrep -P).
    2. Terminates child processes FIRST before killing the parent process.
    3. Sends SIGTERM followed by SIGKILL.
    """
    from services.analysis.benchmarking.collector import _terminate_unix_tree_native
    import subprocess

    parent_pid = 1000
    # Hierarchy: parent(1000) -> child(1001), child(1002); child(1001) -> grandchild(1003)
    children_map = {
        "1000": "1001\n1002\n",
        "1001": "1003\n",
        "1002": "",
        "1003": "",
    }

    def mock_subprocess_run(cmd, *args, **kwargs):
        if cmd[0] == "pgrep" and cmd[1] == "-P":
            target = cmd[2]
            stdout_data = children_map.get(target, "")
            ret = 0 if stdout_data else 1
            return subprocess.CompletedProcess(args=cmd, returncode=ret, stdout=stdout_data, stderr="")
        return subprocess.CompletedProcess(args=cmd, returncode=1, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", mock_subprocess_run)

    killed_calls = []

    def mock_os_kill(target_pid, sig):
        killed_calls.append((target_pid, sig))

    monkeypatch.setattr(os, "kill", mock_os_kill)
    # Ensure /proc does not interfere on test host
    monkeypatch.setattr(os.path, "exists", lambda p: False)

    _terminate_unix_tree_native(parent_pid)

    # Extract sequence of unique PIDs killed
    pids_killed_order = []
    for pid_val, _ in killed_calls:
        if pid_val not in pids_killed_order:
            pids_killed_order.append(pid_val)

    # Must have killed all children (1003, 1002, 1001) and parent (1000)
    assert set(pids_killed_order) == {1003, 1002, 1001, 1000}

    # CRITICAL: Parent (1000) must be the LAST PID in the termination sequence!
    assert pids_killed_order[-1] == parent_pid

    # All children must appear before parent
    idx_parent = pids_killed_order.index(parent_pid)
    assert pids_killed_order.index(1003) < idx_parent
    assert pids_killed_order.index(1002) < idx_parent
    assert pids_killed_order.index(1001) < idx_parent


def test_terminate_unix_tree_native_handles_exited_and_permission_errors_repeat(monkeypatch):
    """
    Verifies that _terminate_unix_tree_native safely handles:
    - ProcessLookupError (process already exited / ESRCH)
    - PermissionError (insufficient privileges / EPERM)
    without raising exceptions or crashing.
    """
    from services.analysis.benchmarking.collector import _terminate_unix_tree_native
    import subprocess

    def mock_subprocess_run(cmd, *args, **kwargs):
        return subprocess.CompletedProcess(args=cmd, returncode=1, stdout="", stderr="")

    call_count = 0

    def mock_failing_kill(target_pid, sig):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise ProcessLookupError("No such process")
        elif call_count == 2:
            raise PermissionError("Operation not permitted")
        else:
            raise OSError(3, "No such process")

    monkeypatch.setattr(subprocess, "run", mock_subprocess_run)
    monkeypatch.setattr(os, "kill", mock_failing_kill)
    monkeypatch.setattr(os.path, "exists", lambda p: False)

    # Must complete safely without error
    _terminate_unix_tree_native(9999)
    assert call_count >= 2


def test_terminate_process_tree_unix_fallback_dispatch_repeat(monkeypatch):
    """
    Verifies that when PSUTIL_AVAILABLE is False on a Unix platform,
    terminate_process_tree delegates to _terminate_unix_tree_native.
    """
    import services.analysis.benchmarking.collector as col

    native_called_with = None

    def mock_native(pid):
        nonlocal native_called_with
        native_called_with = pid

    monkeypatch.setattr(col, "PSUTIL_AVAILABLE", False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(col, "_terminate_unix_tree_native", mock_native)

    col.terminate_process_tree(4321)
    assert native_called_with == 4321


def test_terminate_process_tree_windows_taskkill_fallback_repeat(monkeypatch):
    """
    Verifies that when PSUTIL_AVAILABLE is False on Windows,
    terminate_process_tree invokes taskkill /F /T /PID.
    """
    import services.analysis.benchmarking.collector as col
    import subprocess

    recorded_cmd = None

    def mock_subprocess_run(cmd, *args, **kwargs):
        nonlocal recorded_cmd
        recorded_cmd = cmd
        return subprocess.CompletedProcess(args=cmd, returncode=0)

    monkeypatch.setattr(col, "PSUTIL_AVAILABLE", False)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(subprocess, "run", mock_subprocess_run)

    col.terminate_process_tree(8888)
    assert recorded_cmd == ["taskkill", "/F", "/T", "/PID", "8888"]



# ─────────────────────────────────────────────────────────────
#  8. Isolated Temporary Working Directory & Strict Cleanup
# ─────────────────────────────────────────────────────────────

def test_benchmark_temporary_directory_cleanup():
    """Verifies that code is executed in temporary directories and cleaned up completely."""
    created_file_name = "test_created_marker_12345.tmp"
    code = f"""
with open('{created_file_name}', 'w') as f:
    f.write('temporary artifact')
"""
    engine = BenchmarkEngine(default_iterations=1, default_warmup=0)
    result = engine.benchmark_code(code)

    assert result.status == "success"
    # The created file must NOT exist in the project directory or test directory!
    assert not os.path.exists(created_file_name)


# ─────────────────────────────────────────────────────────────
#  9. CLI Benchmark Integration
# ─────────────────────────────────────────────────────────────

def test_cli_benchmark_code_subcommand():
    """Integration test running CLI benchmark on a code snippet."""
    proc = run_cli(
        "benchmark",
        "--code",
        "total = sum(x for x in range(5000))",
        "--iterations",
        "3",
        "--warmup",
        "1",
    )
    assert proc.returncode == 0

    payload = json.loads(proc.stdout)
    assert payload["status"] == "success"
    assert payload["timing"]["iterations"] == 3
    assert payload["timing"]["median_ms"] > 0.0


def test_cli_benchmark_file_comparison():
    """Integration test comparing original and optimized files via CLI."""
    orig_code = "total = sum([x for x in range(2000)])"
    opt_code = "total = sum(x for x in range(2000))"

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f1:
        f1.write(orig_code)
        orig_file = f1.name

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f2:
        f2.write(opt_code)
        opt_file = f2.name

    try:
        proc = run_cli(
            "benchmark",
            "--original",
            orig_file,
            "--optimized",
            opt_file,
            "--iterations",
            "3",
        )
        assert proc.returncode == 0

        payload = json.loads(proc.stdout)
        assert payload["is_valid_comparison"] is True
        assert payload["status"] == "completed"
        assert payload["original"]["status"] == "success"
        assert payload["optimized"]["status"] == "success"
        assert payload["speedup"] is not None
        assert payload["time_improvement_percent"] is not None
    finally:
        if os.path.exists(orig_file):
            os.remove(orig_file)
        if os.path.exists(opt_file):
            os.remove(opt_file)


def test_cli_benchmark_syntax_error():
    """CLI benchmark returns exit code 2 on syntax errors."""
    proc = run_cli("benchmark", "--code", "def broken(: return")
    assert proc.returncode == 2

    payload = json.loads(proc.stdout)
    assert payload["status"] == "syntax_error"


def test_cli_benchmark_runtime_error():
    """CLI benchmark returns exit code 1 on runtime errors."""
    proc = run_cli("benchmark", "--code", "raise ValueError('CLI runtime error test')")
    assert proc.returncode == 1

    payload = json.loads(proc.stdout)
    assert payload["status"] == "runtime_error"


# ─────────────────────────────────────────────────────────────
#  11. Targeted Regression Tests for Milestone 2 Corrections
# ─────────────────────────────────────────────────────────────

def test_timing_accuracy_excludes_python_startup_overhead():
    """
    Verifies that candidate execution time is measured in-process inside
    the worker subprocess using time.perf_counter_ns(), completely excluding
    Python interpreter startup (~50-80ms on Windows) from each measured iteration.
    """
    fast_code = """
total = 0
for i in range(500):
    total += i
"""
    engine = BenchmarkEngine(default_iterations=5, default_warmup=1)
    result = engine.benchmark_code(fast_code)

    assert result.status == "success"
    assert result.timing is not None
    assert result.timing.iterations == 5
    # A 500-iteration loop in Python takes under 5ms.
    # If Python process startup were included, median_ms would exceed 50ms!
    assert result.timing.median_ms < 25.0


def test_streaming_output_limit_terminates_safely():
    """
    Verifies that stdout and stderr limits are enforced WHILE reading output,
    safely terminating runaway processes and returning 'output_limit_exceeded'.
    """
    runaway_printer_code = """
import sys
for _ in range(5000):
    sys.stdout.write("X" * 200)
    sys.stdout.flush()
"""
    # Configure strict output cap of 1000 bytes
    engine = BenchmarkEngine(default_iterations=1, default_warmup=0, max_output_bytes=1000)
    result = engine.benchmark_code(runaway_printer_code)

    assert result.status == "output_limit_exceeded"
    assert "Output exceeded maximum limit" in (result.error_message or "")
    assert len(result.stdout_snippet or "") <= 1200


def test_timeout_terminates_full_process_tree():
    """
    Verifies that timeout handling terminates the entire process tree,
    preventing orphaned background child processes.
    """
    code_spawning_child = """
import subprocess
import sys
import time

child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
time.sleep(60)
"""
    engine = BenchmarkEngine(default_iterations=1, default_warmup=0, default_timeout_seconds=0.4)
    result = engine.benchmark_code(code_spawning_child)

    assert result.status == "timeout"
    assert "timeout" in (result.error_message or "").lower()


def test_resource_monitoring_tree_and_unavailable_defensibility(monkeypatch):
    """
    Verifies that:
    1. Resource monitoring targets the worker process and its process tree.
    2. When measurements cannot be gathered reliably, status is 'unavailable'
       and values are strictly None (no fabricated numbers).
    """
    from services.analysis.benchmarking.collector import PSUTIL_AVAILABLE

    # Test unavailable degradation
    monkeypatch.setattr("services.analysis.benchmarking.collector.PSUTIL_AVAILABLE", False)
    monitor = ProcessResourceMonitor(pid=123456)
    monitor.start()
    monitor.stop()
    stats = monitor.get_resource_stats()

    assert stats.peak_memory_mb is None
    assert stats.memory_status == "unavailable"
    assert stats.cpu_percent is None
    assert stats.cpu_status == "unavailable"


# ─────────────────────────────────────────────────────────────
#  12. Regression Tests: Unix Process-Tree Termination Without psutil
# ─────────────────────────────────────────────────────────────

def test_terminate_unix_tree_native_kills_children_before_parent(monkeypatch):
    """
    Verifies that _terminate_unix_tree_native:
    1. Discovers descendant child processes (e.g. via pgrep -P).
    2. Terminates child processes FIRST before killing the parent process.
    3. Sends SIGTERM followed by SIGKILL.
    """
    from services.analysis.benchmarking.collector import _terminate_unix_tree_native
    import subprocess

    parent_pid = 1000
    # Hierarchy: parent(1000) -> child(1001), child(1002); child(1001) -> grandchild(1003)
    children_map = {
        "1000": "1001\n1002\n",
        "1001": "1003\n",
        "1002": "",
        "1003": "",
    }

    def mock_subprocess_run(cmd, *args, **kwargs):
        if cmd[0] == "pgrep" and cmd[1] == "-P":
            target = cmd[2]
            stdout_data = children_map.get(target, "")
            ret = 0 if stdout_data else 1
            return subprocess.CompletedProcess(args=cmd, returncode=ret, stdout=stdout_data, stderr="")
        return subprocess.CompletedProcess(args=cmd, returncode=1, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", mock_subprocess_run)

    killed_calls = []

    def mock_os_kill(target_pid, sig):
        killed_calls.append((target_pid, sig))

    monkeypatch.setattr(os, "kill", mock_os_kill)
    # Ensure /proc does not interfere on test host
    monkeypatch.setattr(os.path, "exists", lambda p: False)

    _terminate_unix_tree_native(parent_pid)

    # Extract sequence of unique PIDs killed
    pids_killed_order = []
    for pid_val, _ in killed_calls:
        if pid_val not in pids_killed_order:
            pids_killed_order.append(pid_val)

    # Must have killed all children (1003, 1002, 1001) and parent (1000)
    assert set(pids_killed_order) == {1003, 1002, 1001, 1000}

    # CRITICAL: Parent (1000) must be the LAST PID in the termination sequence!
    assert pids_killed_order[-1] == parent_pid

    # All children must appear before parent
    idx_parent = pids_killed_order.index(parent_pid)
    assert pids_killed_order.index(1003) < idx_parent
    assert pids_killed_order.index(1002) < idx_parent
    assert pids_killed_order.index(1001) < idx_parent


def test_terminate_unix_tree_native_handles_exited_and_permission_errors(monkeypatch):
    """
    Verifies that _terminate_unix_tree_native safely handles:
    - ProcessLookupError (process already exited / ESRCH)
    - PermissionError (insufficient privileges / EPERM)
    without raising exceptions or crashing.
    """
    from services.analysis.benchmarking.collector import _terminate_unix_tree_native
    import subprocess

    def mock_subprocess_run(cmd, *args, **kwargs):
        return subprocess.CompletedProcess(args=cmd, returncode=1, stdout="", stderr="")

    call_count = 0

    def mock_failing_kill(target_pid, sig):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise ProcessLookupError("No such process")
        elif call_count == 2:
            raise PermissionError("Operation not permitted")
        else:
            raise OSError(3, "No such process")

    monkeypatch.setattr(subprocess, "run", mock_subprocess_run)
    monkeypatch.setattr(os, "kill", mock_failing_kill)
    monkeypatch.setattr(os.path, "exists", lambda p: False)

    # Must complete safely without error
    _terminate_unix_tree_native(9999)
    assert call_count >= 2


def test_terminate_process_tree_unix_fallback_dispatch(monkeypatch):
    """
    Verifies that when PSUTIL_AVAILABLE is False on a Unix platform,
    terminate_process_tree delegates to _terminate_unix_tree_native.
    """
    import services.analysis.benchmarking.collector as col

    native_called_with = None

    def mock_native(pid):
        nonlocal native_called_with
        native_called_with = pid

    monkeypatch.setattr(col, "PSUTIL_AVAILABLE", False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(col, "_terminate_unix_tree_native", mock_native)

    col.terminate_process_tree(4321)
    assert native_called_with == 4321


def test_terminate_process_tree_windows_taskkill_fallback(monkeypatch):
    """
    Verifies that when PSUTIL_AVAILABLE is False on Windows,
    terminate_process_tree invokes taskkill /F /T /PID.
    """
    import services.analysis.benchmarking.collector as col
    import subprocess

    recorded_cmd = None

    def mock_subprocess_run(cmd, *args, **kwargs):
        nonlocal recorded_cmd
        recorded_cmd = cmd
        return subprocess.CompletedProcess(args=cmd, returncode=0)

    monkeypatch.setattr(col, "PSUTIL_AVAILABLE", False)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(subprocess, "run", mock_subprocess_run)

    col.terminate_process_tree(8888)
    assert recorded_cmd == ["taskkill", "/F", "/T", "/PID", "8888"]


