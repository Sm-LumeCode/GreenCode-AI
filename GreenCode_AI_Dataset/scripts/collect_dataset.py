"""One stage per call (with resume & full 40-function support).

    python scripts/collect_dataset.py --repo PATH --run full_run_001 --scope all --include-llm --stage verify|benchmark|control|summary [--resume]
"""
import argparse
import collections
import json
import platform
import statistics
import subprocess

import generate_candidates
import run_benchmarks
import verify_candidates
from common import PILOT, RESULTS, all_function_ids, cpu_information, read_csv, write_csv

parser = argparse.ArgumentParser()
parser.add_argument("--repo", required=True)
parser.add_argument("--run", required=True)
parser.add_argument("--stage", required=True, choices=["verify", "benchmark", "control", "summary"])
parser.add_argument("--scope", default="all", choices=["all", "pilot"])
parser.add_argument("--include-llm", action="store_true")
parser.add_argument("--resume", action="store_true")
args = parser.parse_args()

out = RESULTS / args.run
marker = {"verify": "correctness_results.csv", "benchmark": "measurement_experiments_v2.csv",
          "control": "aa_control/aa_control.csv", "summary": "benchmark_summary.csv"}[args.stage]
if (out / marker).exists() and not args.resume:
    parser.error(f"{out / marker} exists; pass --resume or choose a new --run name")
out.mkdir(parents=True, exist_ok=True)

target_ids = all_function_ids() if args.scope == "all" else PILOT

if args.stage == "verify":
    generate_candidates.run(args.repo, target_ids, out, include_llm=args.include_llm, resume=args.resume)
    verify_candidates.run(args.repo, out, resume=args.resume)
elif args.stage == "benchmark":
    run_benchmarks.run(out, resume=args.resume)
elif args.stage == "control":
    run_benchmarks.run(out / "aa_control", control=True, source=out, resume=args.resume)
else:
    rows = read_csv(out / "measurement_experiments_v2.csv")
    correctness_rows = read_csv(out / "correctness_results.csv")
    manifest_rows = read_csv(out / "candidates_manifest.csv")

    summary = collections.Counter((r["candidate_source"], r["benchmark_status"]) for r in rows)
    write_csv(out / "benchmark_summary.csv",
              [dict(candidate_source=s, status=b, count=n) for (s, b), n in sorted(summary.items())],
              ["candidate_source", "status", "count"])

    # candidate_source_summary.csv
    src_summary = []
    for src in sorted({r["candidate_source"] for r in manifest_rows}):
        m_cnt = sum(1 for r in manifest_rows if r["candidate_source"] == src)
        c_rows = [r for r in correctness_rows if r["candidate_source"] == src]
        b_rows = [r for r in rows if r["candidate_source"] == src and r["correctness_status"] == "CORRECTNESS_PASSED"]
        src_summary.append(dict(
            candidate_source=src,
            manifest_count=m_cnt,
            correctness_passed=sum(1 for r in c_rows if r["correctness_status"] == "CORRECTNESS_PASSED"),
            correctness_failed=sum(1 for r in c_rows if r["correctness_status"] == "CORRECTNESS_FAILED"),
            needs_review=sum(1 for r in c_rows if r["correctness_status"] == "NEEDS_REVIEW"),
            execution_failed=sum(1 for r in c_rows if r["correctness_status"] == "EXECUTION_FAILED"),
            generation_failed=sum(1 for r in c_rows if r["correctness_status"] == "GENERATION_FAILED"),
            benchmark_improved=sum(1 for r in b_rows if r["benchmark_status"] == "IMPROVED"),
            benchmark_regressed=sum(1 for r in b_rows if r["benchmark_status"] == "REGRESSED"),
            benchmark_inconclusive=sum(1 for r in b_rows if r["benchmark_status"] == "INCONCLUSIVE"),
            benchmark_exec_failed=sum(1 for r in b_rows if r["benchmark_status"] == "EXECUTION_FAILED"),
        ))
    write_csv(out / "candidate_source_summary.csv", src_summary, list(src_summary[0].keys()) if src_summary else ["candidate_source"])

    # rejected_candidates.csv
    rejected = [r for r in correctness_rows if r["correctness_status"] != "CORRECTNESS_PASSED"]
    write_csv(out / "rejected_candidates.csv", rejected, verify_candidates.FIELDS)

    commit = subprocess.run(["git", "-C", args.repo, "rev-parse", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    meta_dict = dict(
        configuration=run_benchmarks.CONFIG,
        scope=args.scope,
        functions=target_ids,
        repository_commit=commit,
        correctness_seed=verify_candidates.SEED,
        random_cases=verify_candidates.RANDOM_CASES,
        property_examples=verify_candidates.PROPERTY_EXAMPLES,
        Python_version=platform.python_version(),
        operating_system=platform.platform(),
        CPU_information=cpu_information(),
        timer="time.perf_counter_ns",
        energy="unavailable: neither measured nor estimated",
        greencode_llm="attempted" if args.include_llm else "not run",
        units="milliseconds per call",
    )
    (out / "experiment_metadata.json").write_text(json.dumps(meta_dict, indent=2), encoding="utf-8")

    # methodology_report.md
    bench_ok = [r for r in rows if r["benchmark_status"] in ("IMPROVED", "REGRESSED", "INCONCLUSIVE") and r["speedup"]]
    speedups = [float(r["median_paired_speedup"]) for r in bench_ok]
    report_lines = [
        f"# GreenCode AI — Full Benchmark Methodology & Summary ({args.run})",
        "",
        f"- **Scope:** {len(target_ids)} original functions ({args.scope})",
        f"- **Python:** {meta_dict['Python_version']} | **OS:** {meta_dict['operating_system']} | **CPU:** {meta_dict['CPU_information']}",
        f"- **Correctness:** {verify_candidates.RANDOM_CASES} seeded random cases + up to {verify_candidates.PROPERTY_EXAMPLES} Hypothesis property examples + deterministic edge cases per candidate",
        f"- **Timing:** `time.perf_counter_ns`, GC disabled, {run_benchmarks.CONFIG['warmup']} warm-up pairs, {run_benchmarks.CONFIG['repetitions']} balanced-random measured pairs, batched >= 5 ms (max 100,000 calls)",
        f"- **Energy:** {meta_dict['energy']}",
        "",
        "## Summary Counts",
        f"- Manifest entries: {len(manifest_rows)}",
        f"- Correctness passed: {sum(1 for r in correctness_rows if r['correctness_status'] == 'CORRECTNESS_PASSED')}",
        f"- Correctness failed: {sum(1 for r in correctness_rows if r['correctness_status'] == 'CORRECTNESS_FAILED')}",
        f"- Needs review: {sum(1 for r in correctness_rows if r['correctness_status'] == 'NEEDS_REVIEW')}",
        f"- Benchmark experiments (passed candidates): {len(bench_ok)}",
        f"- Median paired speedup: {statistics.median(speedups):.4f}x" if speedups else "- Median paired speedup: N/A",
    ]
    (out / "methodology_report.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")
