"""
Benchmarking Engine for GreenCode AI - Member 2 (Performance & Empirical Verification).

SAFETY AND RESTRICTED EXECUTION ENVIRONMENT NOTICE:
--------------------------------------------------
This engine runs code in an isolated temporary directory with process execution
timeouts, memory/CPU monitoring, and strict streaming output limits.
IMPORTANT: This is a restricted local test environment, NOT a secure security
sandbox against adversarial or malicious code (e.g. arbitrary syscalls, network access).
It is designed for controlled local benchmarking of developer code and generated
candidates.

TIMING PRECISION & SCOPE:
-------------------------
Measures in-process execution of the candidate script using Python's standard
time.perf_counter_ns() across repeated iterations inside a persistent worker subprocess.
This design explicitly separates candidate execution time from Python interpreter
startup and shutdown overhead, while preserving whole-script execution semantics
(including imports and top-level definitions). It does NOT claim isolated function-only
timing.

MONITORED PROCESSES:
--------------------
Monitors the candidate worker subprocess and its complete recursive process tree
(including any spawned child processes). Resources are sampled via psutil when available;
if reliable OS metrics cannot be gathered, values are strictly reported as 'unavailable'
rather than inventing synthetic or zero values.
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
import time
from typing import List, Optional, Tuple, Union

from services.analysis.benchmarking.collector import (
    ProcessResourceMonitor,
    StreamLimitReader,
    compute_timing_stats,
    terminate_process_tree,
)
from services.analysis.energy.estimator import EnergyEstimator
from services.analysis.schemas import (
    BenchmarkComparison,
    BenchmarkRunResult,
    BenchmarkStatus,
    CarbonIntensityConfig,
    ExecutionTimingStats,
    PowerModelConfig,
    ResourceUsageStats,
)

_HARNESS_TEMPLATE = """# GreenCode AI Persistent Benchmark Worker Harness
import sys
import time
import json
import traceback

def main():
    target_path = {target_path_repr}
    result_path = {result_path_repr}
    warmup_runs = {warmup_runs}
    measured_runs = {measured_runs}

    # 1. Read source code
    with open(target_path, "r", encoding="utf-8") as f:
        source_code = f.read()

    # 2. Compile source code once (compilation is excluded from iteration timing)
    try:
        compiled = compile(source_code, target_path, "exec")
    except SyntaxError as e:
        with open(result_path, "w", encoding="utf-8") as rf:
            json.dump({{
                "status": "syntax_error",
                "error_message": f"SyntaxError at line {{e.lineno}}, col {{e.offset}}: {{e.msg}}",
                "raw_times_ms": [],
            }}, rf)
        sys.exit(2)

    # 3. Warmup runs (unmeasured to prime caches and JIT/bytecode paths)
    for _ in range(warmup_runs):
        ns = {{
            "__name__": "__main__",
            "__file__": target_path,
            "__doc__": None,
            "__builtins__": __builtins__,
        }}
        try:
            exec(compiled, ns)
        except SystemExit as e:
            if e.code not in (0, None):
                with open(result_path, "w", encoding="utf-8") as rf:
                    json.dump({{
                        "status": "runtime_error",
                        "exit_code": e.code,
                        "error_message": f"Warmup exited with SystemExit code {{e.code}}",
                        "raw_times_ms": [],
                    }}, rf)
                sys.exit(1)
        except Exception:
            with open(result_path, "w", encoding="utf-8") as rf:
                json.dump({{
                    "status": "runtime_error",
                    "exit_code": 1,
                    "error_message": traceback.format_exc(),
                    "raw_times_ms": [],
                }}, rf)
            sys.exit(1)

    # 4. Measured iterations (strict in-process timing excluding process startup)
    raw_times_ms = []
    for _ in range(measured_runs):
        ns = {{
            "__name__": "__main__",
            "__file__": target_path,
            "__doc__": None,
            "__builtins__": __builtins__,
        }}
        t0 = time.perf_counter_ns()
        try:
            exec(compiled, ns)
            t1 = time.perf_counter_ns()
            raw_times_ms.append((t1 - t0) / 1_000_000.0)
        except SystemExit as e:
            t1 = time.perf_counter_ns()
            if e.code not in (0, None):
                with open(result_path, "w", encoding="utf-8") as rf:
                    json.dump({{
                        "status": "runtime_error",
                        "exit_code": e.code,
                        "error_message": f"Iteration exited with SystemExit code {{e.code}}",
                        "raw_times_ms": raw_times_ms,
                    }}, rf)
                sys.exit(1)
            raw_times_ms.append((t1 - t0) / 1_000_000.0)
        except Exception:
            with open(result_path, "w", encoding="utf-8") as rf:
                json.dump({{
                    "status": "runtime_error",
                    "exit_code": 1,
                    "error_message": traceback.format_exc(),
                    "raw_times_ms": raw_times_ms,
                }}, rf)
            sys.exit(1)

    # 5. Output timing measurements to result file
    with open(result_path, "w", encoding="utf-8") as rf:
        json.dump({{
            "status": "success",
            "exit_code": 0,
            "error_message": None,
            "raw_times_ms": raw_times_ms,
        }}, rf)

if __name__ == "__main__":
    main()
"""


class BenchmarkEngine:
    """
    Orchestrates empirical execution, timing, and resource benchmarking
    of original and optimized Python code candidates.
    """

    def __init__(
        self,
        default_iterations: int = 5,
        default_warmup: int = 1,
        default_timeout_seconds: float = 5.0,
        max_output_bytes: int = 4096,
        power_model: Optional[PowerModelConfig] = None,
        carbon_intensity: Optional[CarbonIntensityConfig] = None,
    ) -> None:
        self.default_iterations = max(1, default_iterations)
        self.default_warmup = max(0, default_warmup)
        self.default_timeout_seconds = max(0.1, default_timeout_seconds)
        self.max_output_bytes = max_output_bytes
        self.power_model = power_model
        self.carbon_intensity = carbon_intensity
        self.energy_estimator = EnergyEstimator(power_model=power_model, carbon_intensity=carbon_intensity)

    def benchmark_code(
        self,
        code_string: str,
        iterations: Optional[int] = None,
        warmup_runs: Optional[int] = None,
        timeout_seconds: Optional[float] = None,
        target_name: str = "candidate.py",
        power_model: Optional[PowerModelConfig] = None,
        carbon_intensity: Optional[CarbonIntensityConfig] = None,
        measured_joules: Optional[float] = None,
    ) -> BenchmarkRunResult:
        """
        Benchmarks a Python code snippet string in an isolated temporary directory.
        """
        if not code_string or not code_string.strip():
            return BenchmarkRunResult(
                status="failed",
                error_message="Cannot benchmark empty code string.",
                iterations_requested=iterations or self.default_iterations,
                iterations_completed=0,
            )

        # 1. Pre-execution static syntax validation
        try:
            ast.parse(code_string, filename=target_name)
        except SyntaxError as e:
            return BenchmarkRunResult(
                status="syntax_error",
                error_message=f"SyntaxError at line {e.lineno}, col {e.offset}: {e.msg}",
                iterations_requested=iterations or self.default_iterations,
                iterations_completed=0,
            )

        # 2. Run inside isolated temporary directory
        with tempfile.TemporaryDirectory(prefix="greencode_bench_") as temp_dir:
            script_path = os.path.join(temp_dir, target_name)
            with open(script_path, "w", encoding="utf-8") as f:
                f.write(code_string)

            run_result = self._execute_benchmark(
                script_path=script_path,
                working_dir=temp_dir,
                iterations=iterations or self.default_iterations,
                warmup_runs=warmup_runs if warmup_runs is not None else self.default_warmup,
                timeout_seconds=timeout_seconds or self.default_timeout_seconds,
            )

            # Attach energy and carbon if requested or configured
            active_power = power_model if power_model is not None else self.power_model
            active_carbon = carbon_intensity if carbon_intensity is not None else self.carbon_intensity
            if active_power is not None or active_carbon is not None or measured_joules is not None:
                estimator = EnergyEstimator(power_model=active_power, carbon_intensity=active_carbon)
                estimator.attach_to_result(run_result, measured_joules=measured_joules)

            return run_result

    def benchmark_file(
        self,
        file_path: str,
        iterations: Optional[int] = None,
        warmup_runs: Optional[int] = None,
        timeout_seconds: Optional[float] = None,
        power_model: Optional[PowerModelConfig] = None,
        carbon_intensity: Optional[CarbonIntensityConfig] = None,
        measured_joules: Optional[float] = None,
    ) -> BenchmarkRunResult:
        """
        Benchmarks an existing Python file by copying it to an isolated temporary
        directory. Never executes directly in the user's repository folder.
        """
        abs_path = os.path.abspath(file_path)
        if not os.path.isfile(abs_path):
            return BenchmarkRunResult(
                status="failed",
                error_message=f"Benchmark target file not found: {abs_path}",
                iterations_requested=iterations or self.default_iterations,
                iterations_completed=0,
            )

        try:
            with open(abs_path, "r", encoding="utf-8") as f:
                code_content = f.read()
        except Exception as e:
            return BenchmarkRunResult(
                status="failed",
                error_message=f"Failed to read file {abs_path}: {e}",
                iterations_requested=iterations or self.default_iterations,
                iterations_completed=0,
            )

        return self.benchmark_code(
            code_string=code_content,
            iterations=iterations,
            warmup_runs=warmup_runs,
            timeout_seconds=timeout_seconds,
            target_name=os.path.basename(abs_path),
            power_model=power_model,
            carbon_intensity=carbon_intensity,
            measured_joules=measured_joules,
        )

    def compare(
        self,
        original_source: Union[str, os.PathLike[str]],
        optimized_source: Union[str, os.PathLike[str]],
        iterations: Optional[int] = None,
        warmup_runs: Optional[int] = None,
        timeout_seconds: Optional[float] = None,
        is_file_path: bool = False,
        power_model: Optional[PowerModelConfig] = None,
        carbon_intensity: Optional[CarbonIntensityConfig] = None,
        orig_measured_joules: Optional[float] = None,
        opt_measured_joules: Optional[float] = None,
    ) -> BenchmarkComparison:
        """
        Benchmarks both original and optimized implementations separately,
        computing speedup and percentage performance improvements only when
        both runs complete successfully.
        """
        iters = iterations or self.default_iterations
        warmup = warmup_runs if warmup_runs is not None else self.default_warmup
        t_out = timeout_seconds or self.default_timeout_seconds
        active_power = power_model if power_model is not None else self.power_model
        active_carbon = carbon_intensity if carbon_intensity is not None else self.carbon_intensity

        # Run original benchmark
        if is_file_path or (isinstance(original_source, str) and os.path.isfile(original_source)):
            orig_result = self.benchmark_file(
                str(original_source),
                iterations=iters,
                warmup_runs=warmup,
                timeout_seconds=t_out,
                power_model=active_power,
                carbon_intensity=active_carbon,
                measured_joules=orig_measured_joules,
            )
        else:
            orig_result = self.benchmark_code(
                str(original_source),
                iterations=iters,
                warmup_runs=warmup,
                timeout_seconds=t_out,
                target_name="original.py",
                power_model=active_power,
                carbon_intensity=active_carbon,
                measured_joules=orig_measured_joules,
            )

        # Run optimized benchmark
        if is_file_path or (isinstance(optimized_source, str) and os.path.isfile(optimized_source)):
            opt_result = self.benchmark_file(
                str(optimized_source),
                iterations=iters,
                warmup_runs=warmup,
                timeout_seconds=t_out,
                power_model=active_power,
                carbon_intensity=active_carbon,
                measured_joules=opt_measured_joules,
            )
        else:
            opt_result = self.benchmark_code(
                str(optimized_source),
                iterations=iters,
                warmup_runs=warmup,
                timeout_seconds=t_out,
                target_name="optimized.py",
                power_model=active_power,
                carbon_intensity=active_carbon,
                measured_joules=opt_measured_joules,
            )

        # Evaluate comparison validity
        both_succeeded = (orig_result.status == "success" and opt_result.status == "success")

        if not both_succeeded:
            failures = []
            if orig_result.status != "success":
                failures.append(f"original ({orig_result.status}: {orig_result.error_message})")
            if opt_result.status != "success":
                failures.append(f"optimized ({opt_result.status}: {opt_result.error_message})")

            comp = BenchmarkComparison(
                status="failed" if (orig_result.status in ("syntax_error", "failed", "output_limit_exceeded") or opt_result.status in ("syntax_error", "failed", "output_limit_exceeded")) else "incomplete",
                is_valid_comparison=False,
                original=orig_result,
                optimized=opt_result,
                speedup=None,
                time_improvement_percent=None,
                memory_improvement_percent=None,
                comparison_summary=f"Benchmark comparison invalid due to execution failure in: {'; '.join(failures)}.",
            )
            if active_power is not None or active_carbon is not None or orig_measured_joules is not None or opt_measured_joules is not None:
                estimator = EnergyEstimator(power_model=active_power, carbon_intensity=active_carbon)
                estimator.attach_to_comparison(
                    comp,
                    orig_measured_joules=orig_measured_joules,
                    opt_measured_joules=opt_measured_joules,
                )
            return comp

        # Both runs succeeded: calculate metrics
        orig_med = orig_result.timing.median_ms if orig_result.timing else 0.0
        opt_med = opt_result.timing.median_ms if opt_result.timing else 0.0

        if opt_med > 0.0:
            speedup_val = round(orig_med / opt_med, 4)
        else:
            speedup_val = 1.0

        if orig_med > 0.0:
            time_imp_pct = round(((orig_med - opt_med) / orig_med) * 100.0, 2)
        else:
            time_imp_pct = 0.0

        # Memory comparison (only if both are measured and non-zero)
        mem_imp_pct: Optional[float] = None
        orig_mem = orig_result.resources.peak_memory_mb if orig_result.resources else None
        opt_mem = opt_result.resources.peak_memory_mb if opt_result.resources else None

        if orig_mem is not None and opt_mem is not None and orig_mem > 0.0:
            mem_imp_pct = round(((orig_mem - opt_mem) / orig_mem) * 100.0, 2)

        # Build summary narrative
        if speedup_val >= 1.0:
            time_summary = f"{speedup_val:.2f}x faster ({time_imp_pct:+.1f}% time: {orig_med:.4f}ms -> {opt_med:.4f}ms)"
        else:
            time_summary = f"{speedup_val:.2f}x slower ({time_imp_pct:+.1f}% time: {orig_med:.4f}ms -> {opt_med:.4f}ms)"

        mem_summary = ""
        if mem_imp_pct is not None and orig_mem is not None and opt_mem is not None:
            mem_summary = f" Peak memory: {mem_imp_pct:+.1f}% ({orig_mem:.2f}MB -> {opt_mem:.2f}MB)."

        comp = BenchmarkComparison(
            status="completed",
            is_valid_comparison=True,
            original=orig_result,
            optimized=opt_result,
            speedup=speedup_val,
            time_improvement_percent=time_imp_pct,
            memory_improvement_percent=mem_imp_pct,
            comparison_summary=f"Optimization is {time_summary}.{mem_summary}",
        )

        # Attach energy and carbon comparisons
        if active_power is not None or active_carbon is not None or orig_measured_joules is not None or opt_measured_joules is not None:
            estimator = EnergyEstimator(power_model=active_power, carbon_intensity=active_carbon)
            estimator.attach_to_comparison(
                comp,
                orig_measured_joules=orig_measured_joules,
                opt_measured_joules=opt_measured_joules,
            )
            if comp.energy_comparison and comp.energy_comparison.is_valid_comparison:
                comp.comparison_summary += f" {comp.energy_comparison.comparison_summary}"
            if comp.carbon_comparison and comp.carbon_comparison.is_valid_comparison:
                comp.comparison_summary += f" {comp.carbon_comparison.comparison_summary}"

        return comp

    def _execute_benchmark(
        self,
        script_path: str,
        working_dir: str,
        iterations: int,
        warmup_runs: int,
        timeout_seconds: float,
    ) -> BenchmarkRunResult:
        """
        Executes the candidate code inside a persistent worker subprocess with
        streaming output limits, timeout enforcement, and full process tree termination.
        """
        result_json_path = os.path.join(working_dir, "_benchmark_result.json")
        harness_path = os.path.join(working_dir, "_benchmark_harness.py")

        # Generate worker harness script
        harness_code = _HARNESS_TEMPLATE.format(
            target_path_repr=repr(os.path.basename(script_path)),
            result_path_repr=repr(os.path.basename(result_json_path)),
            warmup_runs=warmup_runs,
            measured_runs=iterations,
        )
        with open(harness_path, "w", encoding="utf-8") as f:
            f.write(harness_code)

        cmd = [sys.executable, "-u", os.path.basename(harness_path)]
        proc: Optional[subprocess.Popen[bytes]] = None
        monitor: Optional[ProcessResourceMonitor] = None
        output_limit_hit = False

        def on_output_limit() -> None:
            nonlocal output_limit_hit
            output_limit_hit = True
            if proc is not None:
                terminate_process_tree(proc.pid)

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=working_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            # Start streaming output readers with proactive limit enforcement
            stdout_reader = StreamLimitReader(
                proc.stdout,
                max_bytes=self.max_output_bytes,
                on_limit_exceeded=on_output_limit,
            )
            stderr_reader = StreamLimitReader(
                proc.stderr,
                max_bytes=self.max_output_bytes,
                on_limit_exceeded=on_output_limit,
            )
            stdout_reader.start()
            stderr_reader.start()

            # Start resource monitoring thread tracking the worker and its process tree
            monitor = ProcessResourceMonitor(proc.pid)
            monitor.start()

            # Wait for completion with timeout
            poll_interval = 0.01
            start_wall = time.perf_counter()
            timed_out = False

            while proc.poll() is None:
                if time.perf_counter() - start_wall > timeout_seconds:
                    timed_out = True
                    terminate_process_tree(proc.pid)
                    break
                if output_limit_hit:
                    break
                time.sleep(poll_interval)

            monitor.stop()
            stdout_reader.stop()
            stderr_reader.stop()
            stdout_reader.join(timeout=0.2)
            stderr_reader.join(timeout=0.2)

            stdout_text = stdout_reader.get_text()
            stderr_text = stderr_reader.get_text()
            res_stats = monitor.get_resource_stats()

            # Check if output limit was exceeded during reading
            if output_limit_hit:
                return BenchmarkRunResult(
                    status="output_limit_exceeded",
                    error_message=f"Process terminated safely: Output exceeded maximum limit of {self.max_output_bytes} bytes on stdout/stderr.",
                    exit_code=proc.returncode,
                    stdout_snippet=stdout_text,
                    stderr_snippet=stderr_text,
                    iterations_requested=iterations,
                    iterations_completed=0,
                    warmup_runs=warmup_runs,
                )

            # Check if execution timed out
            if timed_out:
                return BenchmarkRunResult(
                    status="timeout",
                    error_message=f"Execution exceeded timeout of {timeout_seconds} seconds.",
                    exit_code=None,
                    stdout_snippet=stdout_text,
                    stderr_snippet=stderr_text,
                    iterations_requested=iterations,
                    iterations_completed=0,
                    warmup_runs=warmup_runs,
                )

            # Read worker timing results from IPC result file
            if os.path.exists(result_json_path):
                try:
                    with open(result_json_path, "r", encoding="utf-8") as rf:
                        harness_data = json.load(rf)
                except Exception as e:
                    return BenchmarkRunResult(
                        status="failed",
                        error_message=f"Failed to parse harness output: {e}",
                        exit_code=proc.returncode,
                        stdout_snippet=stdout_text,
                        stderr_snippet=stderr_text,
                        iterations_requested=iterations,
                        iterations_completed=0,
                        warmup_runs=warmup_runs,
                    )

                if harness_data.get("status") == "success":
                    raw_times = harness_data.get("raw_times_ms", [])
                    timing_stats = compute_timing_stats(raw_times)
                    return BenchmarkRunResult(
                        status="success",
                        timing=timing_stats,
                        resources=res_stats,
                        iterations_requested=iterations,
                        iterations_completed=len(raw_times),
                        warmup_runs=warmup_runs,
                        exit_code=0,
                        stdout_snippet=stdout_text,
                        stderr_snippet=stderr_text,
                    )
                elif harness_data.get("status") == "syntax_error":
                    return BenchmarkRunResult(
                        status="syntax_error",
                        error_message=harness_data.get("error_message"),
                        iterations_requested=iterations,
                        iterations_completed=0,
                        warmup_runs=warmup_runs,
                    )
                else:
                    return BenchmarkRunResult(
                        status="runtime_error",
                        exit_code=harness_data.get("exit_code", proc.returncode),
                        error_message=harness_data.get("error_message") or stderr_text,
                        stdout_snippet=stdout_text,
                        stderr_snippet=stderr_text,
                        iterations_requested=iterations,
                        iterations_completed=len(harness_data.get("raw_times_ms", [])),
                        warmup_runs=warmup_runs,
                    )

            # If result file was not created and process failed
            if proc.returncode != 0:
                return BenchmarkRunResult(
                    status="runtime_error",
                    exit_code=proc.returncode,
                    error_message=stderr_text or f"Process failed with exit code {proc.returncode}",
                    stdout_snippet=stdout_text,
                    stderr_snippet=stderr_text,
                    iterations_requested=iterations,
                    iterations_completed=0,
                    warmup_runs=warmup_runs,
                )

            return BenchmarkRunResult(
                status="failed",
                error_message="Worker harness completed without producing result data.",
                exit_code=proc.returncode,
                stdout_snippet=stdout_text,
                stderr_snippet=stderr_text,
                iterations_requested=iterations,
                iterations_completed=0,
                warmup_runs=warmup_runs,
            )

        except Exception as e:
            if proc is not None:
                terminate_process_tree(proc.pid)
            if monitor is not None:
                monitor.stop()
            return BenchmarkRunResult(
                status="failed",
                error_message=f"Benchmark execution exception: {e}",
                iterations_requested=iterations,
                iterations_completed=0,
                warmup_runs=warmup_runs,
            )
