"""
GreenCode AI - Cost Model Validation & Empirical Verification.

Benchmarks an empirical grid:
- n in [10, 100, 1000, 10000]
- L in [1, 10, 100, 1000]
- h in [0, 1]  (0 = absent/worst-case, 1 = present/midpoint hit)

Compares predicted vs measured speedup, reporting:
- Median |log2 error|
- Share within 1.5x
- Share within 2.0x
- Agreement on the 1.1x optimization decision
Prints the real numbers directly to stdout.
"""
from __future__ import annotations

import argparse
import math
import statistics
import time
from dataclasses import dataclass
from typing import Any, Optional, Sequence

from detector.cost_model import CostModel, CostParameters, evaluate_cost_model


@dataclass(frozen=True)
class GridPointResult:
    n: int
    L: int
    h: float
    t_orig_measured: float
    t_cand_measured: float
    speedup_measured: float
    speedup_predicted: float
    log2_error: float
    within_1_5x: bool
    within_2_0x: bool
    decision_measured: bool
    decision_predicted: bool
    decision_agreed: bool


@dataclass(frozen=True)
class ValidationReport:
    total_points: int
    median_log2_error: float
    share_within_1_5x: float
    share_within_2_0x: float
    decision_agreement_rate: float
    results: list[GridPointResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_points": self.total_points,
            "median_log2_error": round(self.median_log2_error, 4),
            "share_within_1_5x": round(self.share_within_1_5x, 4),
            "share_within_2_0x": round(self.share_within_2_0x, 4),
            "decision_agreement_rate": round(self.decision_agreement_rate, 4),
        }


def benchmark_cell(
    n: int,
    L: int,
    h: float,
    repeats: int = 5,
) -> tuple[float, float]:
    """
    Measure actual execution time of original list scan vs candidate set conversion.
    """
    lst = list(range(n))
    query_item = (n // 2) if h == 1 else -1

    # Adapt repeats for large n * L to keep benchmarking snappy
    workload = n * L
    if workload > 2_000_000:
        actual_repeats = max(3, repeats // 2)
    else:
        actual_repeats = repeats

    # 1. Benchmark Original: L linear scans of lst
    orig_samples: list[float] = []
    # Warmup
    for _ in range(L):
        _ = query_item in lst

    for _ in range(actual_repeats):
        t0 = time.perf_counter()
        for _ in range(L):
            _ = query_item in lst
        t1 = time.perf_counter()
        orig_samples.append(t1 - t0)
    t_orig = statistics.median(orig_samples)

    # 2. Benchmark Candidate: set(lst) + L hash lookups
    cand_samples: list[float] = []
    # Warmup
    st = set(lst)
    for _ in range(L):
        _ = query_item in st

    for _ in range(actual_repeats):
        t0 = time.perf_counter()
        st_cand = set(lst)
        for _ in range(L):
            _ = query_item in st_cand
        t1 = time.perf_counter()
        cand_samples.append(t1 - t0)
    t_cand = statistics.median(cand_samples)

    return t_orig, t_cand


def run_grid_validation(
    cost_model: Optional[CostModel] = None,
    n_values: Sequence[int] = (10, 100, 1000, 10000),
    l_values: Sequence[int] = (1, 10, 100, 1000),
    h_values: Sequence[float] = (0.0, 1.0),
    repeats: int = 5,
) -> ValidationReport:
    """
    Run the full empirical benchmark grid and compare with analytical cost model.
    """
    if cost_model is None:
        cost_model = CostModel.default_calibrated()

    results: list[GridPointResult] = []

    for n in n_values:
        for L in l_values:
            for h in h_values:
                t_orig, t_cand = benchmark_cell(n=n, L=L, h=h, repeats=repeats)
                s_meas = (t_orig / t_cand) if t_cand > 0 else 0.0

                pred_res = cost_model.evaluate(n=n, L=L, h=h)
                s_pred = pred_res.speedup

                # Compute log2 error
                if s_meas > 0 and s_pred > 0:
                    log2_err = abs(math.log2(s_meas / s_pred))
                    ratio = max(s_meas / s_pred, s_pred / s_meas)
                else:
                    log2_err = 0.0
                    ratio = 1.0

                within_1_5x = ratio <= 1.5
                within_2_0x = ratio <= 2.0

                dec_meas = s_meas >= 1.1
                dec_pred = s_pred >= 1.1
                agreement = (dec_meas == dec_pred)

                results.append(
                    GridPointResult(
                        n=n,
                        L=L,
                        h=h,
                        t_orig_measured=t_orig,
                        t_cand_measured=t_cand,
                        speedup_measured=s_meas,
                        speedup_predicted=s_pred,
                        log2_error=log2_err,
                        within_1_5x=within_1_5x,
                        within_2_0x=within_2_0x,
                        decision_measured=dec_meas,
                        decision_predicted=dec_pred,
                        decision_agreed=agreement,
                    )
                )

    total = len(results)
    med_log2_err = statistics.median(r.log2_error for r in results) if results else 0.0
    share_1_5x = (sum(1 for r in results if r.within_1_5x) / total) * 100.0 if total else 0.0
    share_2_0x = (sum(1 for r in results if r.within_2_0x) / total) * 100.0 if total else 0.0
    agreement_rate = (sum(1 for r in results if r.decision_agreed) / total) * 100.0 if total else 0.0

    return ValidationReport(
        total_points=total,
        median_log2_error=med_log2_err,
        share_within_1_5x=share_1_5x,
        share_within_2_0x=share_2_0x,
        decision_agreement_rate=agreement_rate,
        results=results,
    )


def print_validation_report(report: ValidationReport) -> None:
    """
    Format and print grid validation results and summary metrics.
    """
    header = (
        f"{'n':>6} | {'L':>5} | {'h':>3} | "
        f"{'T_orig(ms)':>10} | {'T_cand(ms)':>10} | "
        f"{'S_meas':>8} | {'S_pred':>8} | "
        f"{'|log2 err|':>10} | {'1.5x?':>5} | {'2.0x?':>5} | {'Match?':>6}"
    )
    separator = "-" * len(header)
    print("\n" + separator)
    print("GreenCode AI - Cost Model Grid Validation (Predicted vs Measured)")
    print(separator)
    print(header)
    print(separator)

    for r in report.results:
        print(
            f"{r.n:6d} | {r.L:5d} | {r.h:3.1f} | "
            f"{r.t_orig_measured * 1000:10.4f} | {r.t_cand_measured * 1000:10.4f} | "
            f"{r.speedup_measured:8.3f} | {r.speedup_predicted:8.3f} | "
            f"{r.log2_error:10.4f} | "
            f"{'YES' if r.within_1_5x else 'NO':>5} | "
            f"{'YES' if r.within_2_0x else 'NO':>5} | "
            f"{'AGREE' if r.decision_agreed else 'DIFF':>6}"
        )

    print(separator)
    print("Summary Validation Metrics:")
    print(f"  • Total Grid Points Evaluated: {report.total_points}")
    print(f"  • Median |log2 error|        : {report.median_log2_error:.4f}")
    print(f"  • Share within 1.5x          : {report.share_within_1_5x:6.2f}%")
    print(f"  • Share within 2.0x          : {report.share_within_2_0x:6.2f}%")
    print(f"  • 1.1x Decision Agreement    : {report.decision_agreement_rate:6.2f}%")
    print(separator + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate GreenCode AI Cost Model on empirical grid.")
    parser.add_argument("--repeats", type=int, default=5, help="Number of benchmark repeats per cell")
    args = parser.parse_args()

    print("Running cost model empirical grid benchmark (n in [10, 100, 1000, 10000]; L in [1, 10, 100, 1000]; h in [0, 1])...")
    report = run_grid_validation(repeats=args.repeats)
    print_validation_report(report)


if __name__ == "__main__":
    main()
