"""
Comprehensive diagnostic script for GreenCode AI Cost Model Audit.
Covers:
1. Decision Agreement & Confusion Matrix
2. Timer resolution, sub-microsecond measurements, batching & variance
3. Break-even validation (analytical L* vs empirical crossover)
4. Calibration generalization across n in [10, 100, 1000, 10000]
"""
from __future__ import annotations
import json
import math
import statistics
import time
from pathlib import Path
from detector.cost_model import CostModel, CostParameters, evaluate_cost_model, calc_l_star, calc_n_eff
from detector.calibrate import measure_bare_loop_overhead

def run_diagnostics() -> None:
    print("=" * 70)
    print("GREENCODE AI COST MODEL EMPIRICAL AUDIT")
    print("=" * 70)

    # -------------------------------------------------------------
    # 1. Timer Resolution & Overhead Analysis
    # -------------------------------------------------------------
    print("\n--- 1. TIMER OVERHEAD & SUB-MICROSECOND MEASUREMENT ---")
    trials = 200_000
    t0 = time.perf_counter()
    for _ in range(trials):
        _ = time.perf_counter()
    t1 = time.perf_counter()
    timer_overhead_ns = ((t1 - t0) / trials) * 1e9
    print(f"Single time.perf_counter() call overhead: {timer_overhead_ns:.2f} ns")

    # Now let's compare unbatched vs batched measurement for small cell: n=10, L=1
    lst_10 = list(range(10))
    # Unbatched (current approach in benchmark_cell: timing 1 iteration)
    unbatched_times = []
    for _ in range(20):
        t_start = time.perf_counter()
        _ = -1 in lst_10
        t_end = time.perf_counter()
        unbatched_times.append((t_end - t_start) * 1e9)
    
    # Batched (timing 10,000 iterations to amortize timer overhead)
    batch_iters = 10_000
    batched_times = []
    for _ in range(20):
        t_start = time.perf_counter()
        for _ in range(batch_iters):
            _ = -1 in lst_10
        t_end = time.perf_counter()
        batched_times.append(((t_end - t_start) / batch_iters) * 1e9)

    print(f"n=10, L=1 Unbatched raw time: median={statistics.median(unbatched_times):.1f} ns, "
          f"min={min(unbatched_times):.1f} ns, max={max(unbatched_times):.1f} ns, "
          f"stdev={statistics.stdev(unbatched_times):.1f} ns")
    print(f"n=10, L=1 Batched (10k) time: median={statistics.median(batched_times):.1f} ns, "
          f"min={min(batched_times):.1f} ns, max={max(batched_times):.1f} ns, "
          f"stdev={statistics.stdev(batched_times):.1f} ns")
    print(f"Timer overhead percentage of unbatched measurement: "
          f"{(timer_overhead_ns * 2 / statistics.median(unbatched_times)) * 100:.1f}%")

    # -------------------------------------------------------------
    # 2. Calibration Generalization Across n
    # -------------------------------------------------------------
    print("\n--- 2. CALIBRATION GENERALIZATION ACROSS n ---")
    w = measure_bare_loop_overhead(repeats=11)
    print(f"Bare loop overhead w = {w * 1e9:.3f} ns")

    n_test_values = [10, 100, 1000, 5000, 10000]
    calib_by_n = {}

    for n in n_test_values:
        lst = list(range(n))
        target_absent = -1

        # c_l measurement (linear scan)
        inner_l = max(500, 2_000_000 // n)
        c_l_samples = []
        for _ in range(9):
            t0 = time.perf_counter()
            for _ in range(inner_l):
                _ = target_absent in lst
            t1 = time.perf_counter()
            c_l_samples.append(max(1e-12, ((t1 - t0) / inner_l - w) / n))
        c_l_med = statistics.median(c_l_samples)
        c_l_iqr = statistics.quantiles(c_l_samples, n=4)[2] - statistics.quantiles(c_l_samples, n=4)[0]

        # c_b measurement (set construction)
        inner_b = max(100, 500_000 // n)
        c_b_samples = []
        for _ in range(9):
            t0 = time.perf_counter()
            for _ in range(inner_b):
                _ = set(lst)
            t1 = time.perf_counter()
            c_b_samples.append(max(1e-12, ((t1 - t0) / inner_b - w) / n))
        c_b_med = statistics.median(c_b_samples)
        c_b_iqr = statistics.quantiles(c_b_samples, n=4)[2] - statistics.quantiles(c_b_samples, n=4)[0]

        # c_h measurement (set lookup)
        st = set(lst)
        inner_h = 100_000
        c_h_samples = []
        for _ in range(9):
            t0 = time.perf_counter()
            for _ in range(inner_h):
                _ = target_absent in st
            t1 = time.perf_counter()
            c_h_samples.append(max(1e-12, ((t1 - t0) / inner_h - w)))
        c_h_med = statistics.median(c_h_samples)

        calib_by_n[n] = {
            "c_l_ns": c_l_med * 1e9,
            "c_l_iqr_ns": c_l_iqr * 1e9,
            "c_b_ns": c_b_med * 1e9,
            "c_b_iqr_ns": c_b_iqr * 1e9,
            "c_h_ns": c_h_med * 1e9,
        }
        print(f"n={n:5d}: c_l = {c_l_med*1e9:6.3f} ns/elem (IQR {c_l_iqr*1e9:.3f}), "
              f"c_b = {c_b_med*1e9:6.3f} ns/elem (IQR {c_b_iqr*1e9:.3f}), "
              f"c_h = {c_h_med*1e9:6.3f} ns/lookup")

    # -------------------------------------------------------------
    # 3. Decision Agreement Audit & Confusion Matrix
    # -------------------------------------------------------------
    print("\n--- 3. DECISION AGREEMENT & CONFUSION MATRIX AUDIT ---")
    model = CostModel.default_calibrated()
    grid_n = [10, 100, 1000, 10000]
    grid_L = [1, 10, 100, 1000]
    grid_h = [0.0, 1.0]

    tp = tn = fp = fn = 0
    records = []

    for n in grid_n:
        for L in grid_L:
            for h in grid_h:
                lst = list(range(n))
                query = (n // 2) if h == 1.0 else -1

                # Benchmark with sufficient inner batching to keep timing > 0.5ms
                workload = n * L
                batch = max(1, int(100_000 / max(workload, 10)))
                # Cap batch to avoid excessive wait
                if n >= 10000 and L >= 1000:
                    batch = 1
                elif n >= 1000 and L >= 1000:
                    batch = 2
                else:
                    batch = min(batch, 500)

                # Original
                orig_runs = []
                for _ in range(5):
                    t0 = time.perf_counter()
                    for _ in range(batch):
                        for _ in range(L):
                            _ = query in lst
                    t1 = time.perf_counter()
                    orig_runs.append((t1 - t0) / batch)
                t_orig = statistics.median(orig_runs)

                # Candidate
                cand_runs = []
                for _ in range(5):
                    t0 = time.perf_counter()
                    for _ in range(batch):
                        st_cand = set(lst)
                        for _ in range(L):
                            _ = query in st_cand
                    t1 = time.perf_counter()
                    cand_runs.append((t1 - t0) / batch)
                t_cand = statistics.median(cand_runs)

                s_meas = t_orig / t_cand
                pred = model.evaluate(n, L, h)
                s_pred = pred.speedup

                dec_meas = s_meas >= 1.1
                dec_pred = s_pred >= 1.1

                if dec_meas and dec_pred:
                    tp += 1
                    status = "TP"
                elif (not dec_meas) and (not dec_pred):
                    tn += 1
                    status = "TN"
                elif (not dec_meas) and dec_pred:
                    fp += 1
                    status = "FP"
                else:
                    fn += 1
                    status = "FN"

                records.append({
                    "n": n, "L": L, "h": h,
                    "t_orig_ms": t_orig * 1000, "t_cand_ms": t_cand * 1000,
                    "s_meas": s_meas, "s_pred": s_pred,
                    "dec_meas": "OPTIMIZE" if dec_meas else "KEEP",
                    "dec_pred": "OPTIMIZE" if dec_pred else "KEEP",
                    "status": status,
                    "ratio": max(s_meas/s_pred, s_pred/s_meas)
                })

    print(f"Total Points: {len(records)}")
    print(f"Confusion Matrix (Decision Threshold = 1.1x speedup):")
    print(f"                  Measured: OPTIMIZE (S >= 1.1) | Measured: KEEP (S < 1.1)")
    print(f"Predicted: OPT   TP = {tp:2d}                             | FP = {fp:2d}")
    print(f"Predicted: KEEP  FN = {fn:2d}                             | TN = {tn:2d}")
    print(f"Decision Accuracy: {((tp + tn) / len(records)) * 100:.2f}%")
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 1.0
    print(f"Precision: {precision:.3f}, Recall: {recall:.3f}, Specificity: {specificity:.3f}")

    if fp > 0 or fn > 0:
        print("\nDisagreement Cases:")
        for r in records:
            if r["status"] in ("FP", "FN"):
                print(f"  n={r['n']}, L={r['L']}, h={r['h']}: S_meas={r['s_meas']:.3f} ({r['dec_meas']}), "
                      f"S_pred={r['s_pred']:.3f} ({r['dec_pred']}) -> {r['status']}")

    # -------------------------------------------------------------
    # 4. Break-Even Empirical Validation
    # -------------------------------------------------------------
    print("\n--- 4. BREAK-EVEN (L*) EMPIRICAL VALIDATION ---")
    # For various n and h, calculate predicted L* and find empirical break-even L_cross
    for n in [10, 50, 100, 500, 1000, 5000, 10000]:
        for h in [0.0, 1.0]:
            pred = model.evaluate(n=n, L=10, h=h)
            l_star = pred.l_star
            
            # Binary search or scan for empirical break-even where S_meas >= 1.0
            # Search around L in [1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30]
            lst = list(range(n))
            query = (n // 2) if h == 1.0 else -1
            
            # Test small grid around predicted L*
            test_L_list = sorted(list(set([1, 2, 3, 4, 5, int(l_star * 0.5), int(l_star), int(l_star * 1.5), int(l_star * 2), 10, 20])))
            test_L_list = [l for l in test_L_list if l >= 1]
            
            s_map = {}
            for l_cand in test_L_list:
                # Run quick measurement
                batch = max(5, min(200, int(50_000 / max(n * l_cand, 1))))
                
                # Orig
                t0 = time.perf_counter()
                for _ in range(batch):
                    for _ in range(l_cand):
                        _ = query in lst
                t_orig = (time.perf_counter() - t0) / batch

                # Cand
                t0 = time.perf_counter()
                for _ in range(batch):
                    st_c = set(lst)
                    for _ in range(l_cand):
                        _ = query in st_c
                t_cand = (time.perf_counter() - t0) / batch
                s_map[l_cand] = t_orig / t_cand

            # Find empirical crossover L where S >= 1.0
            l_emp = next((l for l in test_L_list if s_map[l] >= 1.0), None)
            print(f"n={n:5d}, h={h:.1f}: Predicted L* = {l_star:5.2f} | "
                  f"Empirical crossover L (S>=1.0): {l_emp} | "
                  f"Samples: {', '.join(f'L={k}:S={v:.2f}' for k, v in list(s_map.items())[:5])}")

if __name__ == "__main__":
    run_diagnostics()
