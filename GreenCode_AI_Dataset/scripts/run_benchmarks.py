"""Paired benchmarking of candidates that passed correctness verification (with resume support)."""
import copy
import datetime
import gc
import json
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import time

from common import (ROOT, cpu_information, function_name, load, metadata, read_csv,
                    sha256, write_csv)
from specs import SPECS

CONFIG = dict(seed=20261228, warmup=3, repetitions=20, target_batch_ns=5_000_000,
              max_batch=100_000, bootstrap=10_000, confidence=0.95, improved_above=1.05,
              regressed_below=0.95, max_relative_iqr=0.30, timeout_s=300)
# Functions whose arguments must be copied afresh for every call.
MUTATORS = {"LTS_009", "RL_006"}
FIELDS = """experiment_id function_id category candidate_source candidate_id transformation original_code_path
candidate_code_path correctness_status input_size workload_description warmup_count
measured_repetitions batch_calls original_median_runtime_ms candidate_median_runtime_ms
original_mean_runtime_ms candidate_mean_runtime_ms original_stddev_ms candidate_stddev_ms
original_iqr_ms candidate_iqr_ms speedup median_paired_speedup runtime_improvement_pct
confidence_interval_lower confidence_interval_upper benchmark_status failure_detail energy_status
energy_joules Python_version operating_system CPU_information random_seed
experiment_timestamp""".split()


def timed_batch(function, args, calls, mutates):
    inputs = [copy.deepcopy(args) for _ in range(calls)] if mutates else [args] * calls
    start = time.perf_counter_ns()
    for current in inputs:
        function(*current)
    return time.perf_counter_ns() - start


def worker(job):
    spec = SPECS[job["function_id"]]
    name = function_name(job["original"])
    functions = {"original": load(job["original"], name, "original_impl"),
                 "candidate": load(job["candidate"], name, "candidate_impl")}
    size, _ = spec["workloads"][job["workload"]]
    args = spec["build"](size, random.Random(job["input_seed"]))
    mutates = job["function_id"] in MUTATORS
    # Both implementations must agree on the exact benchmark input.
    first, second = copy.deepcopy(args), copy.deepcopy(args)
    if functions["original"](*first) != functions["candidate"](*second) or first != second:
        raise RuntimeError("outputs differ on the benchmark input")
    gc.disable()
    batch = 1
    while batch < CONFIG["max_batch"] and min(
            timed_batch(f, args, batch, mutates) for f in functions.values()) < CONFIG["target_batch_ns"]:
        batch = min(batch * 2, CONFIG["max_batch"])
    rng = random.Random(job["input_seed"] + 1)
    half = CONFIG["repetitions"] // 2
    firsts = ["original"] * half + ["candidate"] * (CONFIG["repetitions"] - half)
    rng.shuffle(firsts)
    plan = [("warmup", i, "original" if i % 2 else "candidate") for i in range(CONFIG["warmup"])]
    plan += [("measured", i, first) for i, first in enumerate(firsts)]
    observations = []
    for phase, index, leader in plan:
        order = [leader, "candidate" if leader == "original" else "original"]
        for position, implementation in enumerate(order):
            gc.collect()
            elapsed = timed_batch(functions[implementation], args, batch, mutates)
            observations.append(dict(phase=phase, pair=index, implementation=implementation,
                                     order=position, batch_calls=batch, elapsed_ns=elapsed))
    return observations


def quartile_range(values):
    q = statistics.quantiles(values, n=4, method="inclusive")
    return q[2] - q[0]


def analyse(observations, seed):
    series = {}
    for name in ("original", "candidate"):
        chosen = sorted((o for o in observations
                         if o["phase"] == "measured" and o["implementation"] == name),
                        key=lambda o: o["pair"])
        series[name] = [o["elapsed_ns"] / o["batch_calls"] / 1e6 for o in chosen]
    ratios = [a / b for a, b in zip(series["original"], series["candidate"])]
    rng = random.Random(seed)
    medians = sorted(statistics.median(rng.choices(ratios, k=len(ratios)))
                     for _ in range(CONFIG["bootstrap"]))
    tail = (1 - CONFIG["confidence"]) / 2
    low = medians[int(tail * len(medians))]
    high = medians[int((1 - tail) * len(medians)) - 1]
    row, noisy = {}, False
    for name, values in series.items():
        median = statistics.median(values)
        row[f"{name}_median_runtime_ms"] = median
        row[f"{name}_mean_runtime_ms"] = statistics.mean(values)
        row[f"{name}_stddev_ms"] = statistics.stdev(values)
        row[f"{name}_iqr_ms"] = quartile_range(values)
        noisy |= quartile_range(values) / median > CONFIG["max_relative_iqr"]
    a, b = row["original_median_runtime_ms"], row["candidate_median_runtime_ms"]
    row.update(speedup=a / b, median_paired_speedup=statistics.median(ratios),
               runtime_improvement_pct=(a - b) / a * 100,
               confidence_interval_lower=low, confidence_interval_upper=high)
    if noisy:
        row.update(benchmark_status="INCONCLUSIVE", failure_detail="relative IQR above limit")
    elif low > CONFIG["improved_above"]:
        row["benchmark_status"] = "IMPROVED"
    elif high < CONFIG["regressed_below"]:
        row["benchmark_status"] = "REGRESSED"
    else:
        row["benchmark_status"] = "INCONCLUSIVE"
    return row


def measure(job):
    with tempfile.TemporaryDirectory() as temp:
        done = subprocess.run([sys.executable, "-B", __file__, "--worker", json.dumps(job)],
                              capture_output=True, text=True, timeout=CONFIG["timeout_s"], cwd=temp)
    if done.returncode:
        raise RuntimeError(done.stderr[-600:])
    return json.loads(done.stdout)


def run(out, control=False, source=None, resume=False):
    """control=True benchmarks each original against itself (A/A check)."""
    meta = metadata()
    checks = read_csv((source or out) / "correctness_results.csv")
    out.mkdir(parents=True, exist_ok=True)
    name = "aa_control.csv" if control else "measurement_experiments_v2.csv"
    out_csv = out / name
    raw_path = out / "raw_timings.jsonl"

    rows = read_csv(out_csv) if (resume and out_csv.exists()) else []
    done_exp_ids = {r["experiment_id"] for r in rows}
    if not (resume and raw_path.exists()):
        raw_path.write_text("", encoding="utf-8")

    environment = dict(Python_version=platform.python_version(),
                       operating_system=platform.platform(), CPU_information=cpu_information())
    if control:
        seen = {c["function_id"]: c for c in checks if c["correctness_status"] == "CORRECTNESS_PASSED"}
        checks = [dict(c, candidate_source="aa_control", candidate_id="self", transformation="none",
                       candidate_code_path=meta[f]["filename"],
                       candidate_sha256=sha256(ROOT / meta[f]["filename"]))
                  for f, c in seen.items()]

    for check in checks:
        fid = check["function_id"]
        base = dict(function_id=fid, category=meta[fid]["category"],
                    candidate_source=check["candidate_source"],
                    candidate_id=check["candidate_id"],
                    transformation=check["transformation"],
                    original_code_path=meta[fid]["filename"],
                    candidate_code_path=check["candidate_code_path"],
                    correctness_status=check["correctness_status"],
                    energy_status="unavailable", energy_joules="",
                    random_seed=CONFIG["seed"], **environment)
        tag = f"{fid}-{check['candidate_source']}-{check['candidate_id']}"
        if check["correctness_status"] != "CORRECTNESS_PASSED":
            if tag not in done_exp_ids:
                rows.append(dict(base, experiment_id=tag, benchmark_status=check["correctness_status"],
                                 failure_detail=check["rejection_reason"]))
                write_csv(out_csv, rows, FIELDS)
            continue

        candidate = ROOT / check["candidate_code_path"]
        if sha256(candidate) != check["candidate_sha256"]:
            raise RuntimeError(f"{candidate} changed after verification")

        for number, (size, description) in enumerate(SPECS[fid]["workloads"]):
            experiment = f"{fid}-{check['candidate_source']}-{check['candidate_id']}-w{number}"
            if experiment in done_exp_ids:
                continue
            seed = CONFIG["seed"] + number
            row = dict(base, experiment_id=experiment, input_size=str(size), random_seed=seed,
                       workload_description=description, warmup_count=CONFIG["warmup"],
                       measured_repetitions=CONFIG["repetitions"],
                       experiment_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat())
            try:
                observations = measure(dict(function_id=fid, workload=number, input_seed=seed,
                                            original=str(ROOT / meta[fid]["filename"]),
                                            candidate=str(candidate)))
                with open(raw_path, "a", encoding="utf-8") as raw:
                    for observation in observations:
                        raw.write(json.dumps(dict(experiment_id=experiment, function_id=fid,
                                                  candidate_source=check["candidate_source"],
                                                  **observation)) + "\n")
                row["batch_calls"] = observations[0]["batch_calls"]
                row.update(analyse(observations, seed))
            except Exception as error:
                row.update(benchmark_status="EXECUTION_FAILED",
                           failure_detail=f"{type(error).__name__}: {error}"[:600])
            rows.append(row)
            done_exp_ids.add(experiment)
            write_csv(out_csv, rows, FIELDS)
    return rows


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        print(json.dumps(worker(json.loads(sys.argv[2]))))
