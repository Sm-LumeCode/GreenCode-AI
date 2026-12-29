"""Independent audit of v10 benchmark summaries from raw observations."""
from __future__ import annotations

import hashlib
import json
import math
import random
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
phase = ROOT.parent
raw_path = ROOT / "raw_timing_observations_v10.jsonl"
summary_path = ROOT / "benchmark_results_v10.jsonl"
pre = json.loads((ROOT / "prebenchmark_validation_v10.json").read_text(encoding="utf-8"))
raw = [json.loads(line) for line in raw_path.read_text(encoding="utf-8").splitlines() if line]
summaries = [json.loads(line) for line in summary_path.read_text(encoding="utf-8").splitlines() if line]
attempts = [json.loads(line) for line in (phase / "v10_pilot_001" / "attempt_ledger.jsonl").read_text(encoding="utf-8").splitlines() if line]
attempt_by_family = {item["family_id"]: item for item in attempts}
groups: dict[str, list[dict]] = {}
for item in raw:
    groups.setdefault(item["experiment_id"], []).append(item)

checks: list[dict] = []
audits: list[dict] = []
seen_raw_keys = set()
for item in raw:
    key = (item["experiment_id"], item["phase"], item["pair"], item["implementation"])
    checks.append({"check": f"raw_key_unique:{key}", "passed": key not in seen_raw_keys})
    seen_raw_keys.add(key)

checks.append({"check": "exactly_six_summary_experiments", "passed": len(summaries) == 6, "actual": len(summaries)})
checks.append({"check": "only_two_approved_families_in_raw_and_summaries",
               "passed": {x["family_id"] for x in raw} == {"P9_NL_001", "P9_RL_001"}
                         and {x["family_id"] for x in summaries} == {"P9_NL_001", "P9_RL_001"}})
checks.append({"check": "LI_excluded_from_all_benchmark_records",
               "passed": all(x["family_id"] != "P9_LI_001" for x in raw + summaries)})

close = lambda actual, expected: math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-15)
for row in summaries:
    obs = groups.get(row["experiment_id"], [])
    measured = [x for x in obs if x["phase"] == "measured"]
    warmups = [x for x in obs if x["phase"] == "warmup"]
    checks.append({"check": f"raw_count_46:{row['experiment_id']}", "passed": len(obs) == 46, "actual": len(obs)})
    checks.append({"check": f"warmup_3_pairs:{row['experiment_id']}",
                   "passed": len(warmups) == 6 and {x["pair"] for x in warmups} == {0, 1, 2}})
    checks.append({"check": f"measured_20_pairs:{row['experiment_id']}",
                   "passed": len(measured) == 40 and {x["pair"] for x in measured} == set(range(20))})
    pairs: dict[int, dict[str, dict]] = {}
    for item in measured:
        pairs.setdefault(item["pair"], {})[item["implementation"]] = item
    complete = len(pairs) == 20 and all(set(value) == {"original", "candidate"} for value in pairs.values())
    checks.append({"check": f"pair_integrity:{row['experiment_id']}", "passed": complete})
    original_first = sum(value["original"]["order"] == 0 for value in pairs.values()) if complete else -1
    candidate_first = sum(value["candidate"]["order"] == 0 for value in pairs.values()) if complete else -1
    checks.append({"check": f"balanced_measured_order_10_10:{row['experiment_id']}",
                   "passed": original_first == 10 and candidate_first == 10,
                   "original_first": original_first, "candidate_first": candidate_first})
    batch_match = complete and all(value["original"]["batch_calls"] == value["candidate"]["batch_calls"] for value in pairs.values())
    checks.append({"check": f"matched_pair_batch_calls:{row['experiment_id']}", "passed": batch_match})
    ordered_pairs = [pairs[index] for index in sorted(pairs)] if complete else []
    ratios = [p["original"]["elapsed_ns"] / p["candidate"]["elapsed_ns"] for p in ordered_pairs]
    med_ratio = statistics.median(ratios) if ratios else float("nan")
    bootstrap_seed = row["bootstrap_seed"]
    rng = random.Random(bootstrap_seed)
    draws = sorted(statistics.median(rng.choices(ratios, k=len(ratios))) for _ in range(10000)) if ratios else []
    ci_low, ci_high = (draws[250], draws[9749]) if draws else (float("nan"), float("nan"))
    per_impl = {name: [pair[name]["elapsed_ns"] / pair[name]["batch_calls"] / 1e6 for pair in ordered_pairs]
                for name in ("original", "candidate")}
    medians = {name: statistics.median(values) for name, values in per_impl.items()} if ratios else {}
    iqrs = {name: (statistics.quantiles(values, n=4, method="inclusive")[2] - statistics.quantiles(values, n=4, method="inclusive")[0])
            for name, values in per_impl.items()} if ratios else {}
    min_batch = min(x["elapsed_ns"] / 1e6 for x in measured) if measured else float("nan")
    max_relative_iqr = max(iqrs[name] / medians[name] for name in iqrs) if iqrs else float("nan")
    reliable = min_batch >= 5.0 and max_relative_iqr <= 0.30
    label = ("IMPROVED" if ci_low > 1.05 else "REGRESSED" if ci_high < 0.95 else "UNCERTAIN") if reliable else "UNCERTAIN"
    checks.extend([
        {"check": f"median_paired_speedup:{row['experiment_id']}", "passed": close(row["median_paired_speedup"], med_ratio), "recomputed": med_ratio},
        {"check": f"bootstrap_ci_95_10000:{row['experiment_id']}", "passed": close(row["confidence_interval_lower"], ci_low) and close(row["confidence_interval_upper"], ci_high), "recomputed": [ci_low, ci_high]},
        {"check": f"runtime_medians_and_iqrs:{row['experiment_id']}", "passed": all(close(row[f"{name}_median_runtime_ms"], medians[name]) and close(row[f"{name}_iqr_ms"], iqrs[name]) for name in medians)},
        {"check": f"reliability_values:{row['experiment_id']}", "passed": close(row["min_measured_batch_ms"], min_batch) and close(row["max_relative_iqr"], max_relative_iqr)},
        {"check": f"reliability_gate:{row['experiment_id']}", "passed": row["reliability_pass"] == reliable},
        {"check": f"final_label:{row['experiment_id']}", "passed": row["label"] == label},
    ])
    attempt = attempt_by_family[row["family_id"]]
    checks.extend([
        {"check": f"family_candidate_identity:{row['experiment_id']}", "passed": row["candidate_id"] == attempt["candidate_id"] and row["candidate_sha256"] == attempt["candidate_file_sha256"]},
        {"check": f"family_source_identity:{row['experiment_id']}", "passed": row["source_sha256"] == attempt["source_sha256"]},
        {"check": f"contract_and_pattern_identity:{row['experiment_id']}",
         "passed": row["pattern_id"] == attempt["pattern_id"] and row["pattern_version"] == attempt["pattern_version"] and row["contract_version"] == attempt["contract_version"]},
        {"check": f"normalized_candidate_hash_identity:{row['experiment_id']}",
         "passed": row["candidate_response_text_sha256"] == attempt["candidate_response_text_sha256"]},
        {"check": f"workload_identity:{row['experiment_id']}", "passed": row["workload_size"] == [8, 80, 400][row["workload_index"]] if row["family_id"] == "P9_NL_001" else row["workload_size"] == [8, 200, 2000][row["workload_index"]]},
    ])
    audits.append({"experiment_id": row["experiment_id"], "family_id": row["family_id"],
                   "workload_index": row["workload_index"], "workload_size": row["workload_size"],
                   "raw_records": len(obs), "warmup_pairs": len(warmups) // 2, "measured_pairs": len(pairs),
                   "order_balance": {"original_first": original_first, "candidate_first": candidate_first},
                   "median_paired_speedup_recomputed": med_ratio, "confidence_interval_95_recomputed": [ci_low, ci_high],
                   "minimum_measured_batch_ms_recomputed": min_batch, "max_relative_iqr_recomputed": max_relative_iqr,
                   "reliability_pass": reliable, "label_recomputed": label})

raw_count = len(raw)
checks.append({"check": "raw_total_276_records", "passed": raw_count == 276, "actual": raw_count})
report = {"status": "PASSED" if all(item["passed"] for item in checks) else "FAILED",
          "raw_record_count": raw_count, "summary_count": len(summaries),
          "checks_passed": sum(item["passed"] for item in checks),
          "checks_failed": [item for item in checks if not item["passed"]], "experiments": audits}
(ROOT / "benchmark_validation_v10.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print(json.dumps(report, indent=2))
