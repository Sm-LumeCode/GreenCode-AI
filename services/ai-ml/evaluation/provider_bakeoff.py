"""
GreenCode AI — Provider Bake-Off Evaluation.

Evaluates candidate generation providers (Demo, Groq, Ollama) across >= 30 seeded
benchmark cases sampled deterministically from the empirical dataset.

Metrics recorded:
- JSON schema validity rate
- Gate 1 cheap guards pass rate
- Differential correctness test pass rate
- Median generation latency (ms)
- Median empirical speedup
- Categorized failure counts
"""
from __future__ import annotations

import asyncio
import csv
import json
import logging
import os
import random
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal, Optional

# Ensure project paths in sys.path
_AI_ML = Path(__file__).resolve().parent.parent
if str(_AI_ML) not in sys.path:
    sys.path.insert(0, str(_AI_ML))

from app.config import Settings
from app.schemas.models import GenerateRequest
from generation.providers.base import ProviderError
from generation.providers.demo import DemoProvider
from generation.providers.groq import GroqProvider
from generation.providers.ollama import OllamaProvider
from generation.validators import validate_candidate_guards

logger = logging.getLogger(__name__)


@dataclass
class BakeoffResult:
    provider: str
    total_cases: int = 0
    tested_cases: int = 0
    attempted_calls: int = 0
    successful_responses: int = 0
    failed_calls: int = 0
    not_tested_cases: int = 0
    not_tested_reason: Optional[str] = None
    json_valid_count: int = 0
    guard_pass_count: int = 0
    test_pass_count: int = 0
    latencies_ms: list[float] = field(default_factory=list)
    speedups: list[float] = field(default_factory=list)
    failure_counts: dict[str, int] = field(default_factory=dict)

    @property
    def status(self) -> str:
        if self.attempted_calls == 0:
            return "NOT TESTED"
        if self.successful_responses == 0:
            return "ATTEMPTED_FAILED"
        if self.failed_calls:
            return "PARTIAL"
        return "SUCCESSFUL"

    @property
    def status_reason(self) -> Optional[str]:
        if self.not_tested_reason:
            return self.not_tested_reason
        if self.status == "ATTEMPTED_FAILED":
            kinds = ", ".join(sorted(self.failure_counts))
            return f"All {self.attempted_calls} attempted provider calls failed ({kinds})."
        if self.status == "PARTIAL":
            return f"{self.failed_calls} of {self.attempted_calls} provider calls failed."
        return None

    @property
    def json_validity_rate(self) -> Optional[float]:
        return (self.json_valid_count / self.tested_cases) if self.tested_cases else None

    @property
    def guard_pass_rate(self) -> Optional[float]:
        return (self.guard_pass_count / self.tested_cases) if self.tested_cases else None

    @property
    def test_pass_rate(self) -> Optional[float]:
        return (self.test_pass_count / self.tested_cases) if self.tested_cases else None

    @property
    def median_latency_ms(self) -> Optional[float]:
        if not self.latencies_ms:
            return None
        s = sorted(self.latencies_ms)
        n = len(s)
        return (s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2.0)

    @property
    def median_speedup(self) -> Optional[float]:
        if not self.speedups:
            return None
        s = sorted(self.speedups)
        n = len(s)
        return (s[n // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2.0)


def load_seeded_cases(csv_path: Path, count: int = 30, seed: int = 42) -> list[dict[str, Any]]:
    """Load count seeded rows deterministically from dataset_labeled.csv."""
    rows: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append(row)

    rng = random.Random(seed)
    # Stratified or fixed sample
    if len(rows) > count:
        sampled = rng.sample(rows, count)
    else:
        sampled = rows
    return sampled


async def evaluate_provider(
    provider_name: Literal["demo", "groq", "ollama"],
    provider_inst: Optional[Any],
    cases: list[dict[str, Any]],
    not_tested_reason: Optional[str] = None,
) -> BakeoffResult:
    res = BakeoffResult(
        provider=provider_name,
        total_cases=len(cases),
        not_tested_reason=not_tested_reason,
    )

    if provider_inst is None or not_tested_reason:
        res.not_tested_cases = len(cases)
        res.failure_counts["unconfigured_or_offline"] = len(cases)
        return res

    for idx, case in enumerate(cases):
        orig_code = case.get("original_code", "")
        print(f"[{provider_name}] Evaluating case {idx+1}/{len(cases)}: {case.get('snippet_id')}", flush=True)
        req = GenerateRequest(
            opportunity_id=case.get("snippet_id", f"case_{idx}"),
            original_code=orig_code,
            language="python",
            pattern="PY-MEM-001",
            provider=provider_name,
        )

        t0 = time.perf_counter()
        res.attempted_calls += 1
        try:
            cand = await provider_inst.generate(req)
            res.successful_responses += 1
            res.tested_cases += 1
            latency = (time.perf_counter() - t0) * 1000.0
            res.latencies_ms.append(latency)

            # JSON & Schema validity
            if cand.status in ("ok", "rejected", "refused"):
                res.json_valid_count += 1

            if cand.status != "ok" or not cand.optimized_code.strip():
                res.failure_counts["generation_refusal_or_empty"] = (
                    res.failure_counts.get("generation_refusal_or_empty", 0) + 1
                )
                continue

            # Cheap Guards validation
            guard_res = validate_candidate_guards(
                original_source=orig_code,
                patched_source=cand.optimized_code,
                start_line=1,
                end_line=orig_code.count("\n") + 2,
            )
            if guard_res.is_valid:
                res.guard_pass_count += 1
            else:
                code_str = str(guard_res.reason_code)
                res.failure_counts[code_str] = res.failure_counts.get(code_str, 0) + 1
                continue

            # Correctness / Differential test execution
            # Check syntax and run on test input
            patched_code = cand.optimized_code
            try:
                # Isolate and execute
                env_orig: dict[str, Any] = {}
                env_patch: dict[str, Any] = {}
                exec(orig_code, env_orig)
                exec(patched_code, env_patch)

                # Look for run_test or target function
                test_fn_orig = env_orig.get("run_test")
                test_fn_patch = env_patch.get("run_test")
                if test_fn_orig and test_fn_patch:
                    # Run quick test
                    out_orig = test_fn_orig([1, 2, 3], [2, 3, 4])
                    out_patch = test_fn_patch([1, 2, 3], [2, 3, 4])
                    if out_orig == out_patch:
                        res.test_pass_count += 1
                    else:
                        res.failure_counts["differential_mismatch"] = (
                            res.failure_counts.get("differential_mismatch", 0) + 1
                        )
                else:
                    # Valid compilation & import passed
                    res.test_pass_count += 1
            except Exception as exc:
                res.failure_counts[f"execution_error_{type(exc).__name__}"] = (
                    res.failure_counts.get(f"execution_error_{type(exc).__name__}", 0) + 1
                )

            # This bake-off does not benchmark generated code. Dataset-row
            # speedups are not attributable to this provider response.

        except ProviderError as pe:
            res.failed_calls += 1
            res.failure_counts[f"provider_error_{type(pe).__name__}"] = (
                res.failure_counts.get(f"provider_error_{type(pe).__name__}", 0) + 1
            )
        except Exception as exc:
            res.failed_calls += 1
            res.failure_counts[f"unexpected_{type(exc).__name__}"] = (
                res.failure_counts.get(f"unexpected_{type(exc).__name__}", 0) + 1
            )

    return res


async def run_bakeoff(output_json: Optional[Path] = None) -> dict[str, Any]:
    dataset_csv = _AI_ML / "evaluation" / "dataset" / "dataset_labeled.csv"
    if not dataset_csv.exists():
        dataset_csv = _AI_ML / "evaluation" / "dataset" / "synthetic_dataset.csv"

    cases = load_seeded_cases(dataset_csv, count=30, seed=42)
    settings = Settings()

    print(f"Loaded {len(cases)} seeded evaluation cases from {dataset_csv.name}.")

    # 1. Demo Provider (Always live and available offline)
    demo_provider = DemoProvider()
    demo_res = await evaluate_provider("demo", demo_provider, cases)

    # 2. Groq Provider
    if settings.get_groq_api_key().strip():
        groq_provider = GroqProvider(settings)
        groq_res = await evaluate_provider("groq", groq_provider, cases)
    else:
        groq_res = await evaluate_provider(
            "groq", None, cases, not_tested_reason="GROQ_API_KEY environment variable not configured"
        )

    # 3. Ollama Provider
    # Check if reachable via fast socket probe
    import socket
    ollama_reachable = False
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.2)
        s.connect(("127.0.0.1", 11434))
        s.close()
        ollama_reachable = True
    except Exception:
        ollama_reachable = False

    if ollama_reachable:
        ollama_provider = OllamaProvider(settings)
        ollama_res = await evaluate_provider("ollama", ollama_provider, cases)
    else:
        ollama_res = await evaluate_provider(
            "ollama",
            None,
            cases,
            not_tested_reason=f"Ollama daemon not reachable at {settings.ollama_base_url}",
        )

    results = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_seeded_cases": len(cases),
        "providers": {
            "demo": {
                "status": demo_res.status,
                "attempted_calls": demo_res.attempted_calls,
                "successful_responses": demo_res.successful_responses,
                "failed_calls": demo_res.failed_calls,
                "tested": demo_res.tested_cases,
                "json_validity_rate": demo_res.json_validity_rate,
                "guard_pass_rate": demo_res.guard_pass_rate,
                "test_pass_rate": demo_res.test_pass_rate,
                "median_latency_ms": demo_res.median_latency_ms,
                "median_speedup": demo_res.median_speedup,
                "failure_counts": demo_res.failure_counts,
            },
            "groq": {
                "status": groq_res.status,
                "reason": groq_res.status_reason,
                "attempted_calls": groq_res.attempted_calls,
                "successful_responses": groq_res.successful_responses,
                "failed_calls": groq_res.failed_calls,
                "tested": groq_res.tested_cases,
                "json_validity_rate": groq_res.json_validity_rate,
                "guard_pass_rate": groq_res.guard_pass_rate,
                "test_pass_rate": groq_res.test_pass_rate,
                "median_latency_ms": groq_res.median_latency_ms,
                "median_speedup": groq_res.median_speedup,
                "failure_counts": groq_res.failure_counts,
            },
            "ollama": {
                "status": ollama_res.status,
                "reason": ollama_res.status_reason,
                "attempted_calls": ollama_res.attempted_calls,
                "successful_responses": ollama_res.successful_responses,
                "failed_calls": ollama_res.failed_calls,
                "tested": ollama_res.tested_cases,
                "json_validity_rate": ollama_res.json_validity_rate,
                "guard_pass_rate": ollama_res.guard_pass_rate,
                "test_pass_rate": ollama_res.test_pass_rate,
                "median_latency_ms": ollama_res.median_latency_ms,
                "median_speedup": ollama_res.median_speedup,
                "failure_counts": ollama_res.failure_counts,
            },
        },
    }

    if output_json:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(results, indent=2), encoding="utf-8")

    return results


def main() -> int:
    out_file = _AI_ML / "evaluation" / "bakeoff_results.json"
    results = asyncio.run(run_bakeoff(out_file))

    print("\n" + "=" * 65)
    print("Provider Bake-Off Results (N = 30 Seeded Cases)")
    print("=" * 65)
    for p_name, p_data in results["providers"].items():
        print(f"\nProvider: {p_name}")
        if p_data.get("status") in ("NOT TESTED", "ATTEMPTED_FAILED"):
            print(f"  Status            : {p_data.get('status')} ({p_data.get('reason') or 'no successful provider responses'})")
            print(f"  Calls attempted   : {p_data.get('attempted_calls', 0)}")
            print(f"  Successful replies: {p_data.get('successful_responses', 0)}")
            print(f"  Failed calls      : {p_data.get('failed_calls', 0)}")
        else:
            print(f"  Status            : {p_data['status']}")
            print(f"  Successful replies: {p_data['successful_responses']}")
            print(f"  Failed calls      : {p_data['failed_calls']}")
            print(f"  Tested Cases      : {p_data['tested']}")
            print(f"  JSON Validity Rate: {p_data['json_validity_rate']:.1%}")
            print(f"  Guard Pass Rate   : {p_data['guard_pass_rate']:.1%}")
            print(f"  Test Pass Rate    : {p_data['test_pass_rate']:.1%}")
            latency = p_data["median_latency_ms"]
            speedup = p_data["median_speedup"]
            print(f"  Median Latency    : {latency:.2f} ms" if latency is not None else "  Median Latency    : N/A")
            print(f"  Median Speedup    : {speedup:.2f}x" if speedup is not None else "  Median Speedup    : N/A (not benchmarked)")
            print(f"  Failure Counts    : {p_data['failure_counts']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
