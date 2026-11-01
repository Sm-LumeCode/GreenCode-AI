"""
GreenCode AI - Cost Model Validation & Empirical Verification.

Benchmarks an empirical grid:
- n in [10, 100, 1000, 10000]
- L in [1, 10, 100, 1000]
- h in [0, 1]  (0 = absent/worst-case, 1 = present/midpoint hit)

Compares predicted vs measured speedup, reporting:
- Median |log2 error|
- Share within 1.5x (Numerical accuracy: ratio <= 1.5)
- Share within 2.0x (Numerical accuracy: ratio <= 2.0)
- Independent Predicted and Measured decisions at 1.1x threshold
- Confusion matrix (TP, TN, FP, FN, precision, recall, specificity)
- Measurement variability (CV% and dispersion across repeats)
- Timer-overhead mitigation via adaptive batching
"""
from __future__ import annotations

import argparse
import math
import statistics
import time
from dataclasses import dataclass
from typing import Any, Iterator, Optional, Sequence, Union

from detector.cost_model import CostModel, CostParameters, evaluate_cost_model


@dataclass(frozen=True)
class BenchmarkCellResult:
    """
    Measurement result of a single grid cell benchmark.
    Supports unpacking as (t_orig, t_cand) for full backward compatibility.
    """
    t_orig: float
    t_cand: float
    t_orig_cv: float = 0.0
    t_cand_cv: float = 0.0
    batch_multiplier: int = 1

    def __iter__(self) -> Iterator[float]:
        return iter((self.t_orig, self.t_cand))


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
    t_orig_cv: float = 0.0
    t_cand_cv: float = 0.0
    batch_multiplier: int = 1


@dataclass(frozen=True)
class ValidationReport:
    total_points: int
    median_log2_error: float
    share_within_1_5x: float
    share_within_2_0x: float
    decision_agreement_rate: float
    results: list[GridPointResult]
    true_positives: int = 0
    true_negatives: int = 0
    false_positives: int = 0
    false_negatives: int = 0
    precision: float = 0.0
    recall: float = 0.0
    specificity: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_points": self.total_points,
            "median_log2_error": round(self.median_log2_error, 4),
            "share_within_1_5x": round(self.share_within_1_5x, 4),
            "share_within_2_0x": round(self.share_within_2_0x, 4),
            "decision_agreement_rate": round(self.decision_agreement_rate, 4),
            "true_positives": self.true_positives,
            "true_negatives": self.true_negatives,
            "false_positives": self.false_positives,
            "false_negatives": self.false_negatives,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "specificity": round(self.specificity, 4),
        }


def _calc_cv(samples: Sequence[float]) -> float:
    """Calculate coefficient of variation (CV%) = (stddev / mean) * 100."""
    if len(samples) < 2:
        return 0.0
    mean_val = statistics.mean(samples)
    if mean_val <= 0.0:
        return 0.0
    return (statistics.stdev(samples) / mean_val) * 100.0


def benchmark_cell(
    n: int,
    L: int,
    h: float,
    repeats: int = 5,
    mitigate_timer_overhead: bool = True,
) -> BenchmarkCellResult:
    """
    Measure actual execution time of original list scan vs candidate set conversion.

    Args:
        n: Container size.
        L: Number of lookup iterations.
        h: Hit rate indicator (1.0 = item present at midpoint, 0.0 = item missing).
        repeats: Number of timing repetitions.
        mitigate_timer_overhead: If True, batches short operations to ensure timed duration
                                exceeds the timer call overhead threshold (~100ns).
    """
    lst = list(range(n))
    query_item = (n // 2) if h == 1.0 else -1

    # Adapt repetitions for large workloads to keep runtime reasonable
    workload = n * L
    if workload > 2_000_000:
        actual_repeats = max(3, repeats // 2)
    else:
        actual_repeats = repeats

    # Calculate batch multiplier to avoid sub-microsecond timer quantization noise
    if mitigate_timer_overhead and workload < 100_000:
        # Target at least 0.5 ms per sample for reliable perf_counter resolution
        target_sample_sec = 0.0005
        rough_time_sec = max(1e-7, (1.5e-8 * n * (1.0 if h == 0.0 else 0.5) + 1.5e-8) * L)
        batch = max(1, min(10_000, int(target_sample_sec / rough_time_sec)))
    else:
        batch = 1

    # 1. Benchmark Original: L linear scans of lst
    orig_samples: list[float] = []
    # Warmup
    for _ in range(min(5, max(1, batch // 10))):
        for _ in range(L):
            _ = query_item in lst

    for _ in range(actual_repeats):
        t0 = time.perf_counter()
        for _ in range(batch):
            for _ in range(L):
                _ = query_item in lst
        t1 = time.perf_counter()
        orig_samples.append((t1 - t0) / batch)
    t_orig = statistics.median(orig_samples)
    t_orig_cv = _calc_cv(orig_samples)

    # 2. Benchmark Candidate: set(lst) + L hash lookups
    cand_samples: list[float] = []
    # Warmup
    st_warm = set(lst)
    for _ in range(min(5, max(1, batch // 10))):
        for _ in range(L):
            _ = query_item in st_warm

    for _ in range(actual_repeats):
        t0 = time.perf_counter()
        for _ in range(batch):
            st_cand = set(lst)
            for _ in range(L):
                _ = query_item in st_cand
        t1 = time.perf_counter()
        cand_samples.append((t1 - t0) / batch)
    t_cand = statistics.median(cand_samples)
    t_cand_cv = _calc_cv(cand_samples)

    return BenchmarkCellResult(
        t_orig=t_orig,
        t_cand=t_cand,
        t_orig_cv=t_orig_cv,
        t_cand_cv=t_cand_cv,
        batch_multiplier=batch,
    )


def run_grid_validation(
    cost_model: Optional[CostModel] = None,
    n_values: Sequence[int] = (10, 100, 1000, 10000),
    l_values: Sequence[int] = (1, 10, 100, 1000),
    h_values: Sequence[float] = (0.0, 1.0),
    repeats: int = 5,
    mitigate_timer_overhead: bool = True,
) -> ValidationReport:
    """
    Run empirical benchmark grid and compare with analytical cost model.
    """
    if cost_model is None:
        cost_model = CostModel.default_calibrated()

    results: list[GridPointResult] = []
    tp = tn = fp = fn = 0

    for n in n_values:
        for L in l_values:
            for h in h_values:
                res = benchmark_cell(
                    n=n,
                    L=L,
                    h=h,
                    repeats=repeats,
                    mitigate_timer_overhead=mitigate_timer_overhead,
                )
                t_orig, t_cand = res.t_orig, res.t_cand
                s_meas = (t_orig / t_cand) if t_cand > 0 else 0.0

                pred_res = cost_model.evaluate(n=n, L=L, h=h)
                s_pred = pred_res.speedup

                # Compute log2 error and ratio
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

                if dec_meas and dec_pred:
                    tp += 1
                elif (not dec_meas) and (not dec_pred):
                    tn += 1
                elif (not dec_meas) and dec_pred:
                    fp += 1
                else:
                    fn += 1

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
                        t_orig_cv=res.t_orig_cv,
                        t_cand_cv=res.t_cand_cv,
                        batch_multiplier=res.batch_multiplier,
                    )
                )

    total = len(results)
    med_log2_err = statistics.median(r.log2_error for r in results) if results else 0.0
    share_1_5x = (sum(1 for r in results if r.within_1_5x) / total) * 100.0 if total else 0.0
    share_2_0x = (sum(1 for r in results if r.within_2_0x) / total) * 100.0 if total else 0.0
    agreement_rate = (sum(1 for r in results if r.decision_agreed) / total) * 100.0 if total else 0.0

    precision = (tp / (tp + fp)) * 100.0 if (tp + fp) > 0 else 100.0
    recall = (tp / (tp + fn)) * 100.0 if (tp + fn) > 0 else 100.0
    specificity = (tn / (tn + fp)) * 100.0 if (tn + fp) > 0 else 100.0

    return ValidationReport(
        total_points=total,
        median_log2_error=med_log2_err,
        share_within_1_5x=share_1_5x,
        share_within_2_0x=share_2_0x,
        decision_agreement_rate=agreement_rate,
        results=results,
        true_positives=tp,
        true_negatives=tn,
        false_positives=fp,
        false_negatives=fn,
        precision=precision,
        recall=recall,
        specificity=specificity,
    )


def print_validation_report(report: ValidationReport, show_details: bool = True) -> None:
    """
    Format and print grid validation results, confusion matrix, and summary metrics.
    """
    if show_details:
        header = (
            f"{'n':>6} | {'L':>5} | {'h':>3} | "
            f"{'T_orig(ms)':>10} | {'T_cand(ms)':>10} | {'CV%':>5} | "
            f"{'S_meas':>8} | {'S_pred':>8} | "
            f"{'|log2 err|':>10} | {'<=1.5x?':>7} | {'<=2.0x?':>7} | "
            f"{'Pred_Dec':>8} | {'Meas_Dec':>8} | {'Match?':>6}"
        )
        separator = "-" * len(header)
        print("\n" + separator)
        print("GreenCode AI - Cost Model Grid Validation (Predicted vs Measured)")
        print(separator)
        print(header)
        print(separator)

        for r in report.results:
            p_dec = "OPTIMIZE" if r.decision_predicted else "REJECT"
            m_dec = "OPTIMIZE" if r.decision_measured else "REJECT"
            # Average CV of measurement
            avg_cv = (r.t_orig_cv + r.t_cand_cv) / 2.0
            print(
                f"{r.n:6d} | {r.L:5d} | {r.h:3.1f} | "
                f"{r.t_orig_measured * 1000:10.4f} | {r.t_cand_measured * 1000:10.4f} | {avg_cv:4.1f}% | "
                f"{r.speedup_measured:8.3f} | {r.speedup_predicted:8.3f} | "
                f"{r.log2_error:10.4f} | "
                f"{'YES' if r.within_1_5x else 'NO':>7} | "
                f"{'YES' if r.within_2_0x else 'NO':>7} | "
                f"{p_dec:>8} | {m_dec:>8} | "
                f"{'AGREE' if r.decision_agreed else 'DIFF':>6}"
            )
        print(separator)

    # Confusion matrix and metrics summary
    print("\nDecision Confusion Matrix (Threshold S >= 1.1x):")
    print("                      Measured: OPTIMIZE (S >= 1.1) | Measured: REJECT (S < 1.1)")
    print(f"  Predicted: OPT      TP = {report.true_positives:2d}                             | FP = {report.false_positives:2d}")
    print(f"  Predicted: REJECT   FN = {report.false_negatives:2d}                             | TN = {report.true_negatives:2d}")
    print()
    print("Performance & Diagnostic Metrics:")
    print(f"  • Total Grid Points Evaluated: {report.total_points}")
    print(f"  • Median |log2 error|        : {report.median_log2_error:.4f}")
    print(f"  • Numerical Accuracy <= 1.5x : {report.share_within_1_5x:6.2f}% (ratio max(S_meas/S_pred, S_pred/S_meas) <= 1.5)")
    print(f"  • Numerical Accuracy <= 2.0x : {report.share_within_2_0x:6.2f}% (ratio max(S_meas/S_pred, S_pred/S_meas) <= 2.0)")
    print(f"  • 1.1x Decision Agreement    : {report.decision_agreement_rate:6.2f}% (Predicted decision matches Measured)")
    print(f"  • Precision                  : {report.precision:6.2f}%")
    print(f"  • Recall (Sensitivity)       : {report.recall:6.2f}%")
    print(f"  • Specificity                : {report.specificity:6.2f}%")
    print("-" * 75 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate GreenCode AI Cost Model on empirical grid.")
    parser.add_argument("--repeats", type=int, default=5, help="Number of benchmark repeats per cell")
    parser.add_argument("--unbatched", action="store_true", help="Run without adaptive batching (legacy mode)")
    args = parser.parse_args()

    mode_str = "Legacy Unbatched" if args.unbatched else "Adaptive Batched (Timer-Overhead Mitigated)"
    print(f"Running cost model empirical grid benchmark [{mode_str}]...")
    report = run_grid_validation(repeats=args.repeats, mitigate_timer_overhead=not args.unbatched)
    print_validation_report(report)


if __name__ == "__main__":
    main()
