"""Phase 5 Step 2 & 3: Build consolidated ML dataset under GreenCode_AI_Dataset/ml_training_v2/.

Consolidates:
  - full_run_001/measurement_experiments_v2.csv (40 original families)
  - phase_4/noisy_remeasure_v1.csv (Task 2 re-measurements of 87 noisy rows)
  - phase_4/benchmark_results/measurement_experiments_phase4.csv (40 new families)
  - full_run_001/correctness_results.csv + phase_4/correctness_results.csv (for provenance/exclusions)

Strict reliability rules:
  1. Only CORRECTNESS_PASSED candidates are eligible for performance training.
  2. Deduplicate by experiment_id: Task 2 re-measurement supersedes the noisy full_run_001 row.
  3. Reliable observation requires:
       - benchmark_status in {'IMPROVED', 'REGRESSED', 'INCONCLUSIVE'}
       - max(original_rel_iqr, candidate_rel_iqr) <= 0.30
       - min_measured_batch_ms >= 5.0 (explicitly excludes <5 ms rows)
  4. Never treat unavailable energy as 0 or use energy as ground-truth target.
  5. Pure static AST features + input_size + category + source; zero target leakage.
"""
import ast
import collections
import csv
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset")
FR_DIR = ROOT / "benchmark_results" / "full_run_001"
P4_DIR = ROOT / "benchmark_results" / "phase_4"
OUT_DIR = ROOT / "ml_training_v2"
OUT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, r"D:\GreenCode-AI\services\ai-ml")
from features.runtime_features import extract_ast_metrics

FEATURE_COLUMNS = [
    "orig_cyclomatic_complexity",
    "orig_loop_depth",
    "orig_loop_count",
    "orig_has_nested_loops",
    "orig_repeated_calls_in_loop",
    "orig_large_alloc_in_loop",
    "orig_has_unsafe_eval",
    "orig_has_side_effects",
    "orig_loc",
    "orig_has_membership_test",
    "orig_has_container_conversion",
    "cand_loc",
    "cand_cyclomatic_complexity",
    "cand_loop_depth",
    "cand_has_container_conversion",
    "delta_loc",
    "delta_complexity",
    "delta_loop_depth",
    "input_size_log1p",
    "category_list_to_set",
    "category_nested_loops",
    "category_loop_invariant",
    "category_repeated_lookup",
    "source_is_llm",
]


def count_loops(code: str) -> int:
    tree = ast.parse(code)
    return sum(1 for n in ast.walk(tree) if isinstance(n, (ast.For, ast.AsyncFor, ast.While)))


def parse_input_size(raw: str) -> int:
    raw = (raw or "").strip()
    if raw.isdigit():
        return int(raw)
    nums = [int(x) for x in re.findall(r"\d+", raw)]
    if not nums:
        raise ValueError(f"Cannot parse input_size: {raw!r}")
    # For tuple sizes like '(100, 200)', use the larger dimension / product proxy
    return max(nums) if len(nums) == 1 else sum(nums)


def resolve_code_path(dataset_batch: str, rel_path: str) -> pathlib.Path:
    if dataset_batch == "phase4_new":
        return P4_DIR / rel_path
    return ROOT / rel_path


def extract_pair_features(orig_path: pathlib.Path, cand_path: pathlib.Path, raw_input_size: str, category: str, source: str) -> dict:
    orig_code = orig_path.read_text(encoding="utf-8")
    cand_code = cand_path.read_text(encoding="utf-8")
    om = extract_ast_metrics(orig_code)
    cm = extract_ast_metrics(cand_code)
    orig_loops = count_loops(orig_code)
    n_size = parse_input_size(raw_input_size)
    return {
        "orig_cyclomatic_complexity": int(om.cyclomatic_complexity),
        "orig_loop_depth": int(om.loop_depth),
        "orig_loop_count": int(orig_loops),
        "orig_has_nested_loops": int(om.has_nested_loops),
        "orig_repeated_calls_in_loop": int(om.repeated_calls_in_loop),
        "orig_large_alloc_in_loop": int(om.large_alloc_in_loop),
        "orig_has_unsafe_eval": int(om.has_unsafe_eval),
        "orig_has_side_effects": int(om.has_side_effects),
        "orig_loc": int(om.loc),
        "orig_has_membership_test": int(om.has_membership_test),
        "orig_has_container_conversion": int(om.has_container_conversion),
        "cand_loc": int(cm.loc),
        "cand_cyclomatic_complexity": int(cm.cyclomatic_complexity),
        "cand_loop_depth": int(cm.loop_depth),
        "cand_has_container_conversion": int(cm.has_container_conversion),
        "delta_loc": int(cm.loc - om.loc),
        "delta_complexity": int(cm.cyclomatic_complexity - om.cyclomatic_complexity),
        "delta_loop_depth": int(cm.loop_depth - om.loop_depth),
        "input_size_log1p": round(math.log1p(n_size), 6),
        "category_list_to_set": int(category == "list_to_set"),
        "category_nested_loops": int(category == "nested_loops"),
        "category_loop_invariant": int(category == "loop_invariant"),
        "category_repeated_lookup": int(category == "repeated_lookup"),
        "source_is_llm": int(source == "greencode_llm"),
    }


def read_csv(path: pathlib.Path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: pathlib.Path, rows: list, fieldnames: list):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})


def main():
    fr_rows = read_csv(FR_DIR / "measurement_experiments_v2.csv")
    re_rows = read_csv(P4_DIR / "noisy_remeasure_v1.csv")
    p4_rows = read_csv(P4_DIR / "benchmark_results" / "measurement_experiments_phase4.csv")

    re_by_id = {r["experiment_id"]: r for r in re_rows}

    # Build unified timed candidate pool (zero duplicates)
    unified = []
    for r in fr_rows:
        if r["correctness_status"] != "CORRECTNESS_PASSED":
            unified.append(("full_run_001_non_passed", r))
            continue
        eid = r["experiment_id"]
        if eid in re_by_id:
            unified.append(("phase4_remeasure", re_by_id[eid]))
        else:
            unified.append(("full_run_001", r))

    for r in p4_rows:
        unified.append(("phase4_new", r))

    # Also collect Phase 4 rejected candidates (never timed)
    p4_rejected = read_csv(P4_DIR / "rejected_candidates.csv")
    for r in p4_rejected:
        unified.append(("phase4_new_non_passed", r))

    reliable_rows = []
    excluded_rows = []

    for origin, r in unified:
        eid = r.get("experiment_id") or f"{r['function_id']}-{r['candidate_source']}-{r['candidate_id']}"
        fid = r["function_id"]
        cat = r.get("category", "")
        src = r["candidate_source"]
        cid = r["candidate_id"]
        corr = r["correctness_status"]
        bstatus = r.get("benchmark_status", corr)

        # Exclusion checks
        if corr != "CORRECTNESS_PASSED":
            excluded_rows.append(dict(
                experiment_id=eid, function_id=fid, category=cat, candidate_source=src,
                provenance=origin, correctness_status=corr, benchmark_status=bstatus,
                min_measured_batch_ms="", max_rel_iqr="",
                exclusion_reason=f"non_passed_correctness:{corr}",
            ))
            continue

        if bstatus == "EXECUTION_FAILED":
            excluded_rows.append(dict(
                experiment_id=eid, function_id=fid, category=cat, candidate_source=src,
                provenance=origin, correctness_status=corr, benchmark_status=bstatus,
                min_measured_batch_ms="", max_rel_iqr="",
                exclusion_reason="benchmark_execution_failed",
            ))
            continue

        om = float(r["original_median_runtime_ms"])
        cm = float(r["candidate_median_runtime_ms"])
        oi = float(r["original_iqr_ms"])
        ci = float(r["candidate_iqr_ms"])
        ro = float(r["original_rel_iqr"]) if r.get("original_rel_iqr") else (oi / om)
        rc = float(r["candidate_rel_iqr"]) if r.get("candidate_rel_iqr") else (ci / cm)
        max_rel_iqr = max(ro, rc)
        batch_calls = int(r["batch_calls"])
        min_batch_ms = float(r["min_measured_batch_ms"]) if r.get("min_measured_batch_ms") else (min(om, cm) * batch_calls)

        if bstatus == "UNRESOLVED_NOISY" or max_rel_iqr > 0.30 or r.get("failure_detail") == "relative IQR above limit":
            excluded_rows.append(dict(
                experiment_id=eid, function_id=fid, category=cat, candidate_source=src,
                provenance=origin, correctness_status=corr, benchmark_status=bstatus,
                min_measured_batch_ms=round(min_batch_ms, 3), max_rel_iqr=round(max_rel_iqr, 4),
                exclusion_reason="noisy_rel_iqr_above_0.30",
            ))
            continue

        if min_batch_ms < 5.0:
            excluded_rows.append(dict(
                experiment_id=eid, function_id=fid, category=cat, candidate_source=src,
                provenance=origin, correctness_status=corr, benchmark_status=bstatus,
                min_measured_batch_ms=round(min_batch_ms, 3), max_rel_iqr=round(max_rel_iqr, 4),
                exclusion_reason="min_batch_below_5ms",
            ))
            continue

        # Eligible, reliable observation!
        orig_p = resolve_code_path(origin, r["original_code_path"])
        cand_p = resolve_code_path(origin, r["candidate_code_path"])
        feats = extract_pair_features(orig_p, cand_p, r["input_size"], cat, src)

        med_spd = float(r["median_paired_speedup"])
        log2_spd = math.log2(med_spd)
        rt_imp_pct = float(r["runtime_improvement_pct"])
        # Target 1: reliable runtime improvement (IMPROVED = 1, REGRESSED or clean INCONCLUSIVE = 0)
        is_improved = int(bstatus == "IMPROVED")

        reliable_rows.append({
            "experiment_id": eid,
            "function_id": fid,
            "dataset_cohort": "phase4_new" if origin == "phase4_new" else "original_40",
            "measurement_provenance": origin,
            "category": cat,
            "candidate_source": src,
            "candidate_id": cid,
            "transformation": r["transformation"],
            "input_size": r["input_size"],
            "batch_calls": batch_calls,
            "min_measured_batch_ms": round(min_batch_ms, 3),
            "max_rel_iqr": round(max_rel_iqr, 4),
            "correctness_status": corr,
            "benchmark_status": bstatus,
            "energy_status": "unavailable",
            "original_median_runtime_ms": round(om, 6),
            "candidate_median_runtime_ms": round(cm, 6),
            "median_paired_speedup": round(med_spd, 6),
            "log2_speedup": round(log2_spd, 6),
            "runtime_improvement_pct": round(rt_imp_pct, 4),
            "is_reliable_improvement": is_improved,
            **feats,
        })

    # Verify zero duplicate experiment_ids in reliable_rows
    rel_ids = [r["experiment_id"] for r in reliable_rows]
    assert len(rel_ids) == len(set(rel_ids)), "Duplicate experiment_id in reliable_rows!"

    train_fields = list(reliable_rows[0].keys())
    write_csv(OUT_DIR / "consolidated_training_v2.csv", reliable_rows, train_fields)
    write_csv(OUT_DIR / "excluded_observations_v2.csv", excluded_rows, list(excluded_rows[0].keys()))

    # Documentation files
    schema_doc = {
        "schema_version": "phase5-v2",
        "feature_count": len(FEATURE_COLUMNS),
        "features": FEATURE_COLUMNS,
        "targets": {
            "classification": "is_reliable_improvement (1 if benchmark_status == 'IMPROVED' else 0)",
            "regression": "log2_speedup (log2(median_paired_speedup))",
        },
        "grouping_column": "function_id",
        "leakage_policy": "No post-execution metrics, function_id, or candidate_id in features; no energy targets.",
    }
    (OUT_DIR / "feature_schema_v2.json").write_text(json.dumps(schema_doc, indent=2), encoding="utf-8")

    excl_counts = collections.Counter(r["exclusion_reason"] for r in excluded_rows)
    rel_status = collections.Counter(r["benchmark_status"] for r in reliable_rows)
    rel_fams = len({r["function_id"] for r in reliable_rows})
    reg_fams = len({r["function_id"] for r in reliable_rows if r["benchmark_status"] == "REGRESSED"})

    (OUT_DIR / "label_definitions.md").write_text(
        "# Label Definitions (ml_training_v2)\n\n"
        "- `is_reliable_improvement`: `1` iff `correctness_status == 'CORRECTNESS_PASSED'`, "
        "`max_rel_iqr <= 0.30`, `min_measured_batch_ms >= 5.0`, and `benchmark_status == 'IMPROVED'`; "
        "`0` for reliable `REGRESSED` or reliable `INCONCLUSIVE`.\n"
        "- `log2_speedup`: `log2(median_paired_speedup)` computed strictly from paired reliable measurements.\n"
        "- `energy_status`: `unavailable` across all rows (never treated as 0 or used as ML target).\n",
        encoding="utf-8",
    )

    prov_counts = collections.Counter(r["measurement_provenance"] for r in reliable_rows)
    (OUT_DIR / "provenance_and_quality_report.md").write_text(
        f"# Dataset Provenance & Quality Report (ml_training_v2)\n\n"
        f"- **Reliable training rows:** {len(reliable_rows)} across **{rel_fams}** independent function families\n"
        f"- **Provenance:** {dict(sorted(prov_counts.items()))}\n"
        f"- **Reliable label distribution:** {dict(sorted(rel_status.items()))} (confirmed regressions across **{reg_fams}** independent families)\n"
        f"- **Excluded observations:** {len(excluded_rows)}\n"
        f"- **Exclusion breakdown:** {dict(sorted(excl_counts.items()))}\n",
        encoding="utf-8",
    )

    print("=== CONSOLIDATED DATASET BUILT ===")
    print(f"Reliable training rows: {len(reliable_rows)} across {rel_fams} independent families")
    print(f"Provenance: {dict(sorted(prov_counts.items()))}")
    print(f"Reliable status breakdown: {dict(sorted(rel_status.items()))}")
    print(f"Regressed families: {reg_fams}")
    print(f"Excluded observations: {len(excluded_rows)}")
    print(f"Exclusion reasons: {dict(sorted(excl_counts.items()))}")


if __name__ == "__main__":
    main()
