"""
Subprocess evaluation worker for GreenCode AI ground truth labeling.

Executes differential testing across 200+ randomized inputs and 15+ benchmark
measurements with bootstrap CI in an isolated subprocess.
Outputs JSON result to stdout.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from typing import Any, Dict, List, Tuple
import numpy as np


class Record:
    """User class test stub with standard equality and hashing."""
    def __init__(self, key: Any, val: Any) -> None:
        self.key = key
        self.val = val

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, Record) and self.key == other.key

    def __hash__(self) -> int:
        return hash(self.key)

    def __repr__(self) -> str:
        return f"Record({self.key!r})"


def _compile_functions(orig_code: str, patched_code: str) -> tuple[Any, Any]:
    """Compile and load run_test from both code snippets."""
    orig_ns: dict[str, Any] = {"Record": Record}
    patched_ns: dict[str, Any] = {"Record": Record}

    exec(orig_code, orig_ns)
    exec(patched_code, patched_ns)

    if "run_test" not in orig_ns or "run_test" not in patched_ns:
        raise ValueError("Code snippet must define 'run_test(queries, container=None)'")

    return orig_ns["run_test"], patched_ns["run_test"]


def _make_container(elem_type: str, n: int) -> list[Any]:
    if elem_type == "int":
        return list(range(n))
    elif elem_type == "str":
        return [f"item_{i}" for i in range(n)]
    elif elem_type == "tuple":
        return [(i, f"tok_{i}") for i in range(n)]
    elif elem_type == "mixed":
        return [i if i % 2 == 0 else f"tok_{i}" for i in range(n)]
    elif elem_type == "user_class":
        return [Record(i, f"val_{i}") for i in range(n)]
    return list(range(n))


def run_differential_testing(
    orig_fn: Any,
    patched_fn: Any,
    elem_type: str,
    n: int,
    L: int,
    num_tests: int = 200,
) -> tuple[bool, str]:
    """
    Run 200+ randomized inputs comparing return values and raised exceptions.
    """
    rng = random.Random(42)
    container = _make_container(elem_type, n)

    # Pre-generate 200 diverse query batches
    for test_idx in range(num_tests):
        # Edge cases for initial tests
        if test_idx == 0:
            queries: list[Any] = []
        elif test_idx == 1:
            queries = [container[0]] if container else [0]
        elif test_idx == 2:
            queries = [99999999]
        elif test_idx == 3:
            # Substring queries to catch string container mismatches
            queries = ["ab", "bc", "12", "nonexistent"] if elem_type == "str" else [0, 1]
        else:
            batch_size = max(1, min(L, rng.randint(1, 20)))
            queries = []
            for _ in range(batch_size):
                if container and rng.random() < 0.6:
                    queries.append(rng.choice(container))
                else:
                    if elem_type == "int":
                        queries.append(rng.randint(n + 100, n + 10000))
                    elif elem_type == "str":
                        queries.append(f"miss_{rng.randint(1000, 9999)}")
                    elif elem_type == "tuple":
                        queries.append((rng.randint(n + 100, n + 10000), "miss"))
                    elif elem_type == "user_class":
                        queries.append(Record(rng.randint(n + 100, n + 10000), "miss"))
                    else:
                        queries.append(rng.randint(n + 100, n + 10000))

        # Execute original
        orig_err: str | None = None
        orig_res: Any = None
        try:
            orig_res = orig_fn(queries, list(container) if container else None)
        except Exception as exc:
            orig_err = type(exc).__name__

        # Execute patched
        patched_err: str | None = None
        patched_res: Any = None
        try:
            patched_res = patched_fn(queries, list(container) if container else None)
        except Exception as exc:
            patched_err = type(exc).__name__

        # Check for exception discrepancy
        if orig_err != patched_err:
            return False, f"Exception mismatch on test {test_idx}: original={orig_err}, patched={patched_err}"

        # If both raised the same exception type, it's consistent
        if orig_err is not None:
            continue

        # Check return value equality
        if orig_res != patched_res:
            return False, f"Output mismatch on test {test_idx}: original={orig_res!r} != patched={patched_res!r}"

    return True, "Passed all differential tests"


def run_benchmark(
    orig_fn: Any,
    patched_fn: Any,
    elem_type: str,
    n: int,
    L: int,
    hit_rate: float,
    num_runs: int = 15,
) -> tuple[bool, float, float, float]:
    """
    Run 15+ benchmark runs on representative workload.
    Compute median speedup and bootstrap 95% CI lower bound.
    """
    container = _make_container(elem_type, n)
    
    # Size query batch appropriately to bound runtime while preserving algorithmic ratio
    bench_L = max(1, min(L, 100))
    n_hits = int(bench_L * hit_rate)
    n_misses = bench_L - n_hits

    queries: list[Any] = []
    if container:
        for i in range(n_hits):
            queries.append(container[i % len(container)])
    for i in range(n_misses):
        if elem_type == "int":
            queries.append(n + 1000 + i)
        elif elem_type == "str":
            queries.append(f"nonexistent_tok_{i}")
        elif elem_type == "tuple":
            queries.append((n + 1000 + i, f"nonexistent_{i}"))
        elif elem_type == "user_class":
            queries.append(Record(n + 1000 + i, f"nonexistent_{i}"))
        else:
            queries.append(n + 1000 + i)

    # Warmup
    try:
        orig_fn(queries, list(container))
        patched_fn(queries, list(container))
    except Exception:
        return False, 0.0, 0.0, 0.0

    orig_times: list[float] = []
    patched_times: list[float] = []

    # 15+ timing measurements
    for _ in range(num_runs):
        c_copy = list(container)
        t0 = time.perf_counter()
        orig_fn(queries, c_copy)
        t1 = time.perf_counter()
        orig_times.append(max(1e-9, t1 - t0))

        c_copy2 = list(container)
        t2 = time.perf_counter()
        patched_fn(queries, c_copy2)
        t3 = time.perf_counter()
        patched_times.append(max(1e-9, t3 - t2))

    orig_arr = np.array(orig_times)
    patched_arr = np.array(patched_times)

    med_orig = float(np.median(orig_arr))
    med_patched = float(np.median(patched_arr))
    median_speedup = med_orig / med_patched

    # Bootstrap 95% CI (1000 resamples)
    rng = np.random.default_rng(42)
    boot_speedups = []
    for _ in range(1000):
        sample_orig = rng.choice(orig_arr, size=len(orig_arr), replace=True)
        sample_patched = rng.choice(patched_arr, size=len(patched_arr), replace=True)
        boot_speedups.append(float(np.median(sample_orig) / np.median(sample_patched)))

    ci_lower = float(np.percentile(boot_speedups, 2.5))
    ci_upper = float(np.percentile(boot_speedups, 97.5))

    # Condition: median speedup >= 1.25 and bootstrap CI lower bound > 1.05
    y_worth = bool(median_speedup >= 1.25 and ci_lower > 1.05)
    return y_worth, median_speedup, ci_lower, ci_upper


def evaluate(
    orig_code: str,
    patched_code: str,
    spec: dict[str, Any],
) -> dict[str, Any]:
    elem_type = spec.get("element_type", "int")
    n = spec.get("n", 100)
    L = spec.get("L", 20)
    hit_rate = spec.get("hit_rate", 0.5)

    try:
        orig_fn, patched_fn = _compile_functions(orig_code, patched_code)
    except Exception as exc:
        return {
            "y_safe": False,
            "safe_reason": f"Compilation failed: {type(exc).__name__}: {exc}",
            "y_worth": False,
            "median_speedup": 0.0,
            "ci_lower": 0.0,
            "ci_upper": 0.0,
            "y_opt": False,
        }

    # 1. Differential testing
    is_safe, reason = run_differential_testing(
        orig_fn=orig_fn,
        patched_fn=patched_fn,
        elem_type=elem_type,
        n=n,
        L=L,
        num_tests=200,
    )

    if not is_safe:
        return {
            "y_safe": False,
            "safe_reason": reason,
            "y_worth": False,
            "median_speedup": 0.0,
            "ci_lower": 0.0,
            "ci_upper": 0.0,
            "y_opt": False,
        }

    # 2. Benchmarking (if safe)
    y_worth, speedup, ci_lower, ci_upper = run_benchmark(
        orig_fn=orig_fn,
        patched_fn=patched_fn,
        elem_type=elem_type,
        n=n,
        L=L,
        hit_rate=hit_rate,
        num_runs=15,
    )

    y_opt = bool(is_safe and y_worth)

    return {
        "y_safe": True,
        "safe_reason": reason,
        "y_worth": y_worth,
        "median_speedup": round(speedup, 4),
        "ci_lower": round(ci_lower, 4),
        "ci_upper": round(ci_upper, 4),
        "y_opt": y_opt,
    }


def main() -> None:
    raw_payload = sys.stdin.read()
    if not raw_payload:
        print(json.dumps({"error": "Empty input payload"}))
        sys.exit(1)

    data = json.loads(raw_payload)
    orig_code = data["original_code"]
    patched_code = data["patched_code"]
    spec = data.get("spec", {})

    result = evaluate(orig_code, patched_code, spec)
    print(json.dumps(result))


if __name__ == "__main__":
    main()

