"""
Independent Ground-Truth Labeller for GreenCode AI (PY-MEM-001).

Computes empirical ground-truth labels for candidate transformations:
- y_safe: Differential testing across 200+ randomized inputs in a subprocess with timeout,
          comparing stdout/stderr/return values.
- y_worth: 15+ benchmark timing measurements comparing original vs patched, requiring
           median speedup >= 1.25 and bootstrap 95% CI lower bound > 1.05.
- y_opt: y_safe and y_worth.

CRITICAL RULE:
Labels are derived purely from empirical execution and differential testing.
Labels are NEVER derived from the opportunity scorer or cost model.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import logging
from pathlib import Path
import subprocess
import sys
from typing import Any, Dict, List, Optional
import pandas as pd

logger = logging.getLogger(__name__)


def run_differential_and_benchmark_subprocess(
    orig_code: str,
    patched_code: str,
    spec: dict[str, Any],
    timeout_sec: float = 5.0,
) -> dict[str, Any]:
    """
    Spawns an isolated subprocess running evaluation.dataset.eval_worker with a hard timeout.
    """
    payload = json.dumps({
        "original_code": orig_code,
        "patched_code": patched_code,
        "spec": spec,
    })

    cmd = [sys.executable, "-m", "evaluation.dataset.eval_worker"]
    try:
        proc = subprocess.run(
            cmd,
            input=payload,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "y_safe": False,
            "safe_reason": f"Execution timed out (> {timeout_sec}s)",
            "y_worth": False,
            "median_speedup": 0.0,
            "ci_lower": 0.0,
            "ci_upper": 0.0,
            "y_opt": False,
        }
    except Exception as exc:
        return {
            "y_safe": False,
            "safe_reason": f"Subprocess launch failed: {type(exc).__name__}: {exc}",
            "y_worth": False,
            "median_speedup": 0.0,
            "ci_lower": 0.0,
            "ci_upper": 0.0,
            "y_opt": False,
        }

    if proc.returncode != 0:
        err_msg = proc.stderr.strip() or f"Exited with code {proc.returncode}"
        return {
            "y_safe": False,
            "safe_reason": f"Worker crashed: {err_msg}",
            "y_worth": False,
            "median_speedup": 0.0,
            "ci_lower": 0.0,
            "ci_upper": 0.0,
            "y_opt": False,
        }

    try:
        result = json.loads(proc.stdout.strip())
        if not isinstance(result, dict):
            raise ValueError("Worker output must be a JSON object")
        return result
    except Exception as exc:
        return {
            "y_safe": False,
            "safe_reason": f"Failed to parse worker output: {proc.stdout[:200]!r}",
            "y_worth": False,
            "median_speedup": 0.0,
            "ci_lower": 0.0,
            "ci_upper": 0.0,
            "y_opt": False,
        }


def label_row(row_dict: dict[str, Any], timeout_sec: float = 5.0) -> dict[str, Any]:
    """Label a single dataset row."""
    orig_code = row_dict["original_code"]
    patched_code = row_dict["patched_code"]
    raw_spec = row_dict.get("test_input_spec")
    spec: dict[str, Any] = {}
    if isinstance(raw_spec, str):
        try:
            spec = json.loads(raw_spec)
        except Exception:
            pass
    elif isinstance(raw_spec, dict):
        spec = raw_spec

    # Supplement spec with row fields if missing
    if "n" not in spec:
        spec["n"] = int(row_dict.get("n", 100))
    if "L" not in spec:
        spec["L"] = int(row_dict.get("L", 20))
    if "hit_rate" not in spec:
        spec["hit_rate"] = float(row_dict.get("hit_rate", 0.5))
    if "element_type" not in spec:
        spec["element_type"] = str(row_dict.get("element_type", "int"))

    res = run_differential_and_benchmark_subprocess(
        orig_code=orig_code,
        patched_code=patched_code,
        spec=spec,
        timeout_sec=timeout_sec,
    )

    out = dict(row_dict)
    out["y_safe"] = res.get("y_safe", False)
    out["safe_reason"] = res.get("safe_reason", "")
    out["y_worth"] = res.get("y_worth", False)
    out["median_speedup"] = res.get("median_speedup", 0.0)
    out["ci_lower"] = res.get("ci_lower", 0.0)
    out["ci_upper"] = res.get("ci_upper", 0.0)
    out["y_opt"] = res.get("y_opt", False)
    return out


def label_dataset(
    df: pd.DataFrame,
    max_workers: int = 8,
    timeout_sec: float = 5.0,
) -> pd.DataFrame:
    """Label an entire dataset using parallel worker processes."""
    records = df.to_dict(orient="records")
    total = len(records)
    print(f"Labeling {total} snippets across {max_workers} worker processes...")

    labeled_records: list[dict[str, Any]] = [{} for _ in range(total)]
    completed = 0

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        future_to_idx = {
            executor.submit(label_row, rec, timeout_sec): idx
            for idx, rec in enumerate(records)
        }

        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            try:
                res = future.result()
            except Exception as exc:
                res = dict(records[idx])
                res["y_safe"] = False
                res["safe_reason"] = f"Uncaught exception: {exc}"
                res["y_worth"] = False
                res["median_speedup"] = 0.0
                res["ci_lower"] = 0.0
                res["ci_upper"] = 0.0
                res["y_opt"] = False

            labeled_records[idx] = res
            completed += 1
            if completed % 100 == 0 or completed == total:
                print(f"Progress: {completed}/{total} ({completed / total * 100:.1f}%) labeled.")

    result_df = pd.DataFrame(labeled_records)
    return result_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Empirical Ground-Truth Labeller for GreenCode AI")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path(__file__).parent / "synthetic_dataset.csv",
        help="Input synthetic CSV dataset",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).parent / "dataset_labeled.csv",
        help="Output labeled CSV dataset",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Number of parallel subprocess workers",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Subprocess timeout per snippet in seconds",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Input file not found: {args.input}. Please run generate_synthetic.py first.")
        sys.exit(1)

    df = pd.read_csv(args.input)
    print(f"Loaded {len(df)} rows from {args.input}")

    labeled_df = label_dataset(df, max_workers=args.workers, timeout_sec=args.timeout)

    # Save to labeled dataset and also canonical dataset.csv
    labeled_df.to_csv(args.output, index=False)
    canonical_output = args.output.parent / "dataset.csv"
    labeled_df.to_csv(canonical_output, index=False)

    print(f"\nLabeling Complete:")
    print(f"Total Rows: {len(labeled_df)}")
    print(f"y_safe == True: {labeled_df['y_safe'].sum()} ({labeled_df['y_safe'].mean() * 100:.1f}%)")
    print(f"y_worth == True: {labeled_df['y_worth'].sum()} ({labeled_df['y_worth'].mean() * 100:.1f}%)")
    print(f"y_opt == True: {labeled_df['y_opt'].sum()} ({labeled_df['y_opt'].mean() * 100:.1f}%)")
    print(f"Saved to: {args.output} and {canonical_output}")


if __name__ == "__main__":
    main()

