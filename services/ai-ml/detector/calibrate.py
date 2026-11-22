"""
GreenCode AI - Empirical Micro-Benchmarking Calibration for Cost Model.

Measures hardware-specific coefficients:
- c_l: per-element linear scan cost (missing-item scan of 1000-int list)
- c_b: per-element set construction cost (set(1000-int list))
- c_h: net set hash lookup cost
- w  : bare loop iteration overhead

All measurements use time.perf_counter(), with at least 9 repeats taking the median.
Also records and reports measurement dispersion (IQR, standard deviation, and CV%).
Never hard-codes constants. Saves machine info and timestamp to calibration.json.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import platform
import statistics
import time
from pathlib import Path
from typing import Any, Literal, Optional, Union, overload


def _compute_stats(samples: list[float]) -> dict[str, float]:
    """Compute distribution statistics for benchmark repetitions."""
    if not samples:
        return {}
    med = statistics.median(samples)
    mean = statistics.mean(samples)
    mn = min(samples)
    mx = max(samples)
    sd = statistics.stdev(samples) if len(samples) > 1 else 0.0
    cv = (sd / mean * 100.0) if mean > 0.0 else 0.0
    if len(samples) >= 4:
        q1, _, q3 = statistics.quantiles(samples, n=4)
        iqr = q3 - q1
    else:
        iqr = mx - mn

    return {
        "median": med,
        "mean": mean,
        "stdev": sd,
        "min": mn,
        "max": mx,
        "iqr": iqr,
        "cv_percent": cv,
    }


@overload
def measure_bare_loop_overhead(
    repeats: int = 11,
    inner_iters: int = 200_000,
    return_stats: Literal[False] = False,
) -> float: ...


@overload
def measure_bare_loop_overhead(
    repeats: int = 11,
    inner_iters: int = 200_000,
    *,
    return_stats: Literal[True],
) -> tuple[float, dict[str, float]]: ...


def measure_bare_loop_overhead(
    repeats: int = 11,
    inner_iters: int = 200_000,
    return_stats: bool = False,
) -> Union[float, tuple[float, dict[str, float]]]:
    """
    Measure w: bare loop iteration overhead.
    """
    # Warmup
    for _ in range(inner_iters // 2):
        pass

    samples: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        for _ in range(inner_iters):
            pass
        t1 = time.perf_counter()
        samples.append((t1 - t0) / inner_iters)

    med = statistics.median(samples)
    if return_stats:
        return med, _compute_stats(samples)
    return med


@overload
def measure_linear_scan_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 2_000,
    return_stats: Literal[False] = False,
) -> float: ...


@overload
def measure_linear_scan_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 2_000,
    *,
    return_stats: Literal[True],
) -> tuple[float, dict[str, float]]: ...


def measure_linear_scan_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 2_000,
    return_stats: bool = False,
) -> Union[float, tuple[float, dict[str, float]]]:
    """
    Measure c_l: per-element linear scan cost for a missing item in a list of size n.
    Because target is absent, each search visits all n elements.
    """
    lst = list(range(n))
    target = -1  # Guaranteed missing

    # Warmup
    for _ in range(inner_iters // 4):
        _ = target in lst

    samples: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        for _ in range(inner_iters):
            _ = target in lst
        t1 = time.perf_counter()
        time_per_scan = (t1 - t0) / inner_iters
        # Time per scan is c_l * n + w
        c_l = max(1e-12, (time_per_scan - w) / n)
        samples.append(c_l)

    med = statistics.median(samples)
    if return_stats:
        return med, _compute_stats(samples)
    return med


@overload
def measure_set_build_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 500,
    return_stats: Literal[False] = False,
) -> float: ...


@overload
def measure_set_build_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 500,
    *,
    return_stats: Literal[True],
) -> tuple[float, dict[str, float]]: ...


def measure_set_build_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 500,
    return_stats: bool = False,
) -> Union[float, tuple[float, dict[str, float]]]:
    """
    Measure c_b: per-element set construction cost from a list of size n.
    """
    lst = list(range(n))

    # Warmup
    for _ in range(inner_iters // 4):
        _ = set(lst)

    samples: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        for _ in range(inner_iters):
            _ = set(lst)
        t1 = time.perf_counter()
        time_per_build = (t1 - t0) / inner_iters
        # Time per build is c_b * n + w
        c_b = max(1e-12, (time_per_build - w) / n)
        samples.append(c_b)

    med = statistics.median(samples)
    if return_stats:
        return med, _compute_stats(samples)
    return med


@overload
def measure_set_lookup_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 100_000,
    return_stats: Literal[False] = False,
) -> float: ...


@overload
def measure_set_lookup_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 100_000,
    *,
    return_stats: Literal[True],
) -> tuple[float, dict[str, float]]: ...


def measure_set_lookup_cost(
    n: int = 1000,
    w: float = 0.0,
    repeats: int = 11,
    inner_iters: int = 100_000,
    return_stats: bool = False,
) -> Union[float, tuple[float, dict[str, float]]]:
    """
    Measure c_h: net set hash lookup cost.
    """
    st = set(range(n))
    target = -1  # Hash lookup is O(1)

    # Warmup
    for _ in range(inner_iters // 4):
        _ = target in st

    samples: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        for _ in range(inner_iters):
            _ = target in st
        t1 = time.perf_counter()
        time_per_lookup = (t1 - t0) / inner_iters
        c_h = max(1e-12, time_per_lookup - w)
        samples.append(c_h)

    med = statistics.median(samples)
    if return_stats:
        return med, _compute_stats(samples)
    return med


def get_machine_info() -> dict[str, Any]:
    """
    Capture system hardware and runtime platform details.
    """
    return {
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "processor": platform.processor() or "unknown",
        "machine": platform.machine(),
        "cpu_count": os.cpu_count() or 1,
    }


def run_calibration(
    n: int = 1000,
    repeats: int = 11,
    output_path: Optional[Union[str, Path]] = None,
) -> dict[str, Any]:
    """
    Run empirical micro-benchmarks to calibrate cost model parameters.

    Args:
        n: Container size for calibration (default 1000).
        repeats: Number of measurement repeats (minimum 9, default 11).
        output_path: Where to save calibration.json (defaults to detector/calibration.json).

    Returns:
        Dictionary containing parameters, variability stats, machine info, and timestamp.
    """
    if repeats < 9:
        repeats = 9

    # 1. Bare loop iteration overhead
    w, w_stats = measure_bare_loop_overhead(repeats=repeats, return_stats=True)

    # 2. Linear scan per-element cost
    c_l, cl_stats = measure_linear_scan_cost(n=n, w=w, repeats=repeats, return_stats=True)

    # 3. Set construction per-element cost
    c_b, cb_stats = measure_set_build_cost(n=n, w=w, repeats=repeats, return_stats=True)

    # 4. Set lookup net cost
    c_h, ch_stats = measure_set_lookup_cost(n=n, w=w, repeats=repeats, return_stats=True)

    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    machine_info = get_machine_info()

    data: dict[str, Any] = {
        "timestamp": now,
        "calibration_settings": {
            "calibration_n": n,
            "repeats": repeats,
            "timing_primitive": "time.perf_counter",
            "aggregation": "median",
        },
        "machine_info": machine_info,
        "parameters": {
            "c_l": c_l,
            "c_b": c_b,
            "c_h": c_h,
            "w": w,
        },
        "variability": {
            "w": w_stats,
            "c_l": cl_stats,
            "c_b": cb_stats,
            "c_h": ch_stats,
        },
    }

    if output_path is None:
        output_path = Path(__file__).parent / "calibration.json"
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="Calibrate GreenCode AI Cost Model parameters.")
    parser.add_argument("--n", type=int, default=1000, help="Container size for calibration (default 1000)")
    parser.add_argument("--repeats", type=int, default=11, help="Measurement repeats (min 9, default 11)")
    parser.add_argument("--out", type=str, default=None, help="Output calibration.json path")
    args = parser.parse_args()

    print(f"Running calibration (n={args.n}, repeats={args.repeats})...")
    result = run_calibration(n=args.n, repeats=args.repeats, output_path=args.out)
    params = result["parameters"]
    var = result["variability"]
    print("\nCalibration Results (Median ± Variability):")
    print(f"  w   (bare loop)   : {params['w'] * 1e9:7.3f} ns/iter (IQR: {var['w']['iqr']*1e9:5.3f} ns, CV: {var['w']['cv_percent']:4.1f}%)")
    print(f"  c_l (linear scan) : {params['c_l'] * 1e9:7.3f} ns/elem (IQR: {var['c_l']['iqr']*1e9:5.3f} ns, CV: {var['c_l']['cv_percent']:4.1f}%)")
    print(f"  c_b (set build)   : {params['c_b'] * 1e9:7.3f} ns/elem (IQR: {var['c_b']['iqr']*1e9:5.3f} ns, CV: {var['c_b']['cv_percent']:4.1f}%)")
    print(f"  c_h (set lookup)  : {params['c_h'] * 1e9:7.3f} ns/look (IQR: {var['c_h']['iqr']*1e9:5.3f} ns, CV: {var['c_h']['cv_percent']:4.1f}%)")
    print("\nSaved calibration with variability metrics to JSON.")


if __name__ == "__main__":
    main()
