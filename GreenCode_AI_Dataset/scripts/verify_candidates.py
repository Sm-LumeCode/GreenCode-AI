"""Strict differential verification, one subprocess per candidate (with resume support)."""
import contextlib
import copy
import io
import json
import random
import subprocess
import sys
import tempfile

from hypothesis import HealthCheck, Phase, given, seed, settings

from common import ROOT, function_name, load, metadata, read_csv, sha256, write_csv
from contracts import EDGES, STRATEGIES, Callback, Gen
from specs import SPECS

SEED = 20261228
RANDOM_CASES = 500
PROPERTY_EXAMPLES = 1500
FIELDS = ["function_id", "candidate_source", "candidate_id", "transformation",
          "candidate_code_path", "candidate_sha256", "correctness_status", "deterministic_cases",
          "deterministic_failures", "review_only_differences", "property_result",
          "rejection_reason", "existing_static_validator"]


def canonical(value):
    kind = type(value).__name__
    if isinstance(value, dict):
        return (kind, [(canonical(k), canonical(v)) for k, v in value.items()])
    if isinstance(value, (list, tuple)):
        return (kind, [canonical(v) for v in value])
    if isinstance(value, (set, frozenset)):
        return (kind, sorted(map(repr, value)))
    return (kind, repr(value))


def build_callback(callback, args, log):
    values = args[0] if len(args) > 0 else []
    config = args[1] if len(args) > 1 else {}

    def on_reject(value):
        log.append(canonical(value))
        mode = callback.mode
        if mode == "raise" or (mode == "raise_second" and len(log) == 2):
            raise RuntimeError(f"callback failed on {value!r}")
        if mode == "raise_scale":
            config["scale"] += 1
        elif mode == "lower_max":
            config["limits"]["max"] -= 2
        elif mode == "break_config":
            config.pop("scale", None)
        elif mode == "append_value" and len(log) == 1:
            values.append(value + 1)
        elif mode == "print":
            print("rejected", value)

    return on_reject


def observe(function, case):
    """Outcome, arguments afterwards, aliasing, callback log and stdout."""
    case = copy.deepcopy(case)
    args = [iter(a.items) if isinstance(a, Gen) else a for a in case]
    log, out, aliases = [], io.StringIO(), []
    for index, arg in enumerate(args):
        if isinstance(arg, Callback):
            args[index] = build_callback(arg, args, log)
    with contextlib.redirect_stdout(out):
        try:
            result = function(*args)
            outcome = ("return", canonical(result))
            aliases = [i for i, a in enumerate(args) if result is a]
        except Exception as error:
            outcome = ("raise", type(error).__name__, str(error))
    state = [("iterator", canonical(list(a))) if isinstance(c, Gen) else
             ("callback",) if callable(a) else canonical(a) for c, a in zip(case, args)]
    return (outcome, repr((state, aliases, log, out.getvalue())))


def classify(a, b):
    """None if identical, 'review' if only an exception message differs, else 'fail'."""
    if a == b:
        return None, ""
    (x, effects_x), (y, effects_y) = a, b
    if effects_x == effects_y and x[0] == y[0] == "raise" and x[1] == y[1]:
        return "review", "same exception type, different message"
    if x[0] == "raise" and y[0] == "return":
        return "fail", f"original raises {x[1]}, candidate returns a value"
    if x[0] == "return" and y[0] == "raise":
        return "fail", f"original returns, candidate raises {y[1]}"
    if x[0] == y[0] == "raise" and x[1] != y[1]:
        return "fail", f"exception type changes from {x[1]} to {y[1]}"
    if x != y:
        return "fail", "different return value"
    return "fail", "different mutation, callback calls or output"


def worker(fid, original_path, candidate_path):
    name = function_name(original_path)
    original = load(original_path, name, "original_impl")
    candidate = load(candidate_path, name, "candidate_impl")
    rng = random.Random(SEED)
    cases = list(EDGES[fid])
    if fid in SPECS and "random" in SPECS[fid]:
        cases += SPECS[fid]["contract"] + [SPECS[fid]["random"](rng) for _ in range(RANDOM_CASES)]
    failures, reviews, total_failures, total_reviews = [], [], 0, 0
    for case in cases:
        a, b = observe(original, case), observe(candidate, case)
        kind, why = classify(a, b)
        if kind:
            record = dict(input=repr(case), why=why, original=repr(a)[:500], candidate=repr(b)[:500])
            bucket = failures if kind == "fail" else reviews
            if why not in {r["why"] for r in bucket} or len(bucket) < 10:
                bucket.append(record)
            total_failures += kind == "fail"
            total_reviews += kind == "review"

    last = {}

    @seed(SEED)
    @settings(max_examples=PROPERTY_EXAMPLES, database=None, deadline=None,
              suppress_health_check=list(HealthCheck), phases=[Phase.generate, Phase.shrink])
    @given(STRATEGIES[fid])
    def same_behaviour(case):
        a, b = observe(original, case), observe(candidate, case)
        kind, why = classify(a, b)
        if kind == "fail":
            last.update(input=repr(case), why=why, original=repr(a)[:500], candidate=repr(b)[:500])
        assert kind != "fail"

    try:
        same_behaviour()
        property_result = f"no failure in up to {PROPERTY_EXAMPLES} examples"
    except Exception as error:
        property_result = f"failed: {last.get('input')}" if last else f"error: {error!r}"[:300]
    return dict(deterministic_cases=len(cases), deterministic_failures=total_failures,
                review_only_differences=total_reviews, property_result=property_result[:500],
                failures=failures, reviews=reviews, property_failure=dict(last))


def static_check(repo, original, candidate):
    sys.path[:0] = [repo]
    try:
        from services.analysis.schemas import PatchCandidate
        from services.analysis.verification import verify_candidate_patch
        result = verify_candidate_patch(PatchCandidate(
            original_source=original, optimized_snippet=candidate, file_path="function.py",
            start_line=1, end_line=len(original.splitlines()),
            candidate_id="collector", opportunity_id="collector"))
        return "passed" if result.verification_passed else "failed"
    except Exception as error:
        return f"error: {type(error).__name__}: {error}"[:200]


def run(repo, out, timeout=120, resume=False):
    meta = metadata()
    out_csv = out / "correctness_results.csv"
    fail_jsonl = out / "failing_cases.jsonl"

    rows = read_csv(out_csv) if (resume and out_csv.exists()) else []
    done_keys = {(r["function_id"], r["candidate_source"], r["candidate_id"]) for r in rows}
    if not (resume and fail_jsonl.exists()):
        fail_jsonl.write_text("", encoding="utf-8")

    for item in read_csv(out / "candidates_manifest.csv"):
        fid = item["function_id"]
        key = (fid, item["candidate_source"], item["candidate_id"])
        if key in done_keys:
            continue

        row = {k: item[k] for k in ("function_id", "candidate_source", "candidate_id",
                                    "transformation", "candidate_code_path")}
        if item["candidate_source"] == "no_candidate":
            rows.append(dict(row, correctness_status="NO_CANDIDATE",
                             rejection_reason="demo provider produced no change"))
            write_csv(out_csv, rows, FIELDS)
            continue
        if not item["candidate_code_path"]:
            rows.append(dict(row, correctness_status="GENERATION_FAILED",
                             rejection_reason=f"{item['generation_status']}: {item['detail']}"))
            write_csv(out_csv, rows, FIELDS)
            continue

        original = ROOT / meta[fid]["filename"]
        candidate = ROOT / item["candidate_code_path"]
        row["candidate_sha256"] = sha256(candidate)
        kept = []
        with tempfile.TemporaryDirectory() as temp:
            try:
                done = subprocess.run(
                    [sys.executable, "-B", __file__, "--worker", fid, str(original), str(candidate)],
                    capture_output=True, text=True, timeout=timeout, cwd=temp)
                if done.returncode:
                    row.update(correctness_status="EXECUTION_FAILED",
                               rejection_reason=done.stderr[-600:])
                else:
                    report = json.loads(done.stdout)
                    row.update({k: report[k] for k in FIELDS if k in report})
                    reasons = sorted({f["why"] for f in report["failures"]})
                    if report["property_failure"]:
                        reasons = sorted(set(reasons) | {report["property_failure"]["why"]})
                    if reasons:
                        status = "CORRECTNESS_FAILED"
                    elif report["review_only_differences"]:
                        status, reasons = "NEEDS_REVIEW", ["exception message differs"]
                    elif report["property_result"].startswith("error"):
                        status, reasons = "EXECUTION_FAILED", [report["property_result"]]
                    else:
                        status = "CORRECTNESS_PASSED"
                    row.update(correctness_status=status, rejection_reason="; ".join(reasons))
                    for label, records in (("deterministic", report["failures"]),
                                           ("review", report["reviews"]),
                                           ("property", [report["property_failure"]])):
                        kept += [dict(function_id=fid, candidate_id=row["candidate_id"],
                                      candidate_source=row["candidate_source"],
                                      test=label, **r) for r in records if r]
            except subprocess.TimeoutExpired:
                row.update(correctness_status="EXECUTION_FAILED", rejection_reason="timeout")
        row["existing_static_validator"] = static_check(
            repo, original.read_text(encoding="utf-8"), candidate.read_text(encoding="utf-8"))
        rows.append(row)
        write_csv(out_csv, rows, FIELDS)
        if kept:
            with open(fail_jsonl, "a", encoding="utf-8") as handle:
                handle.writelines(json.dumps(k) + "\n" for k in kept)
    return rows


if __name__ == "__main__":
    if sys.argv[1] == "--worker":
        print(json.dumps(worker(*sys.argv[2:5])))
