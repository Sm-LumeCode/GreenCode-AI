"""
Empirical Benchmark Engine measuring runtime, CPU, and memory metrics
"""

import time
import subprocess
import statistics
import psutil
from typing import Optional
from greencode.core.interfaces import BenchmarkEngine
from greencode.core.types import BenchmarkMetrics


class EmpiricalBenchmarkEngine(BenchmarkEngine):
    """Measures actual execution performance across multiple iterations."""

    def benchmark(
        self,
        command_or_script: str,
        iterations: int = 5,
        cwd: Optional[str] = None,
    ) -> BenchmarkMetrics:
        runtimes_ms = []
        cpu_percents = []
        memory_mbs = []

        for _ in range(iterations):
            start_time = time.perf_counter_ns()

            proc = subprocess.Popen(
                command_or_script,
                shell=True,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            ps_proc = None
            try:
                ps_proc = psutil.Process(proc.pid)
            except (psutil.NoSuchProcess, Exception):
                pass

            cpu_samples = []
            mem_samples = []

            while proc.poll() is None:
                if ps_proc:
                    try:
                        cpu_samples.append(ps_proc.cpu_percent(interval=0.005))
                        mem_samples.append(ps_proc.memory_info().rss / (1024 * 1024))
                    except (psutil.NoSuchProcess, Exception):
                        pass
                time.sleep(0.002)

            proc.wait()
            end_time = time.perf_counter_ns()

            elapsed_ms = (end_time - start_time) / 1e6
            runtimes_ms.append(elapsed_ms)

            if cpu_samples:
                cpu_percents.append(statistics.mean(cpu_samples))
            if mem_samples:
                memory_mbs.append(max(mem_samples))

        median_time = statistics.median(runtimes_ms) if runtimes_ms else 0.0
        avg_cpu = statistics.mean(cpu_percents) if cpu_percents else 0.0
        peak_mem = max(memory_mbs) if memory_mbs else 0.0

        return BenchmarkMetrics(
            median_time_ms=median_time,
            cpu_percent=avg_cpu,
            peak_memory_mb=peak_mem,
            runs=iterations,
        )
