# Phase 9 verified-candidate benchmark report

## Scope and identity

Exactly one candidate from one independent family was benchmarked. Two eligible attempt records had identical candidate bytes; they were collapsed to one candidate identity and were **not** treated as independent candidates, workloads, or families.

| Item | Identity |
|---|---|
| Family | `P9_LTS_001` (`list_to_set`) |
| Function | `select_maintenance_slots(requests, approved_slots)` |
| Selected attempt | `5ca2f5fa-3272-4e28-a711-9cffd6048940` |
| Duplicate attempt with identical bytes | `8fbd4522-74f8-473a-ab6c-d6e3cb8645f6` |
| Candidate source | Canonical Demo `PY-MEM-001`; candidate was not edited |
| Original SHA-256 | `a11a77c49db5456c27f0722836982186e52df7f4f6bd40d4cd35835e812e5f4b` |
| Contract SHA-256 | `792eca2626f94dd2715a7cd8fa8cf755a740b850916d6086db5026083ed820cf` |
| Candidate SHA-256 | `2750a9b95f17d43a4c4f050f8aa79ccdb8d39081c6211285f85c530f9a16b061` |
| Correctness reference | `verification_environment_results_v9_rerun.jsonl`, both attempt rows `CORRECTNESS_PASSED`; exact candidate hash matches |

Pre-benchmark checks passed for source, contract, candidate, verification status and hash correspondence, and invalidation status. `prebenchmark_validation_v9.json` records the checks and collapsed attempt IDs. The four invalidated attempts were excluded.

## Workloads and protocol

The frozen builder creates `n` request dictionaries with slots drawn from a seeded domain of `max(1, n // 8)` slot names and an approved list of `max(1, n // 12)` names. Requests are filtered in order; the candidate builds a set from the approved list before testing membership.

| Workload | n requests | Request slot cardinality | Approved slot count |
|---|---:|---:|---:|
| Small | 12 | 1 | 1 |
| Intermediate | 120 | 15 | 10 |
| Large | 1,200 | 150 | 100 |

The unchanged canonical `run_benchmarks.py` worker and `analyse` function were used. Protocol: 3 warm-up pairs, 20 measured pairs, 10 original-first and 10 candidate-first, `perf_counter_ns`, target batch 5 ms, max batch 100,000, 10,000 paired bootstrap resamples, two-sided 95% interval, 1.05 improvement and 0.95 regression boundaries, relative-IQR limit 0.30, 300-second worker timeout. Protocol and environment hashes are in `results/benchmark_context_v9.json`. Energy was unavailable and was not used.

## Results

Speedup is original runtime divided by candidate runtime; values above 1 favor the candidate. Confidence intervals are the canonical percentile bootstrap intervals over paired speedup ratios.

| Workload | Median paired speedup | 95% paired-bootstrap CI | Min measured batch | Max relative IQR | Reliability | Outcome |
|---|---:|---:|---:|---:|---|---|
| Small, n=12 | 0.9793 | [0.9314, 1.0944] | 5.0456 ms | 0.2372 | Pass | **UNCERTAIN** |
| Intermediate, n=120 | 2.2190 | [1.9949, 2.3674] | 5.0429 ms | 0.2310 | Pass | **IMPROVED** |
| Large, n=1,200 | 11.7609 | [11.1171, 12.2538] | 6.8101 ms | 0.2013 | Pass | **IMPROVED** |

All three meet both reliability gates. No remeasurement was needed. The small interval includes 1 and clears neither practical boundary, so it is `UNCERTAIN`. Intermediate and large intervals are wholly above 1.05, so those workload observations are `IMPROVED`. No observation is `REGRESSED`. These are three workload observations from **one family**, not three independent family outcomes.

## Raw evidence and independent validation

`results/raw_timing_observations_v9.jsonl` contains **138 records**: 3 experiments × (3 warm-up pairs + 20 measured pairs) × 2 implementations. Each experiment has 46 raw rows; all 20 measured pairs contain one original and one candidate timing with matching pair index and batch-call count. Measured order is balanced 10/10.

`validate_benchmark_v9.py` independently recomputed paired medians, per-implementation medians and IQRs, speedup, runtime improvement, bootstrap bounds using each stored seed, minimum measured batch, relative IQR and outcome gates. **55 validation checks passed; 0 failed.** Candidate/source hashes also match the pre-benchmark validation. The detailed results are in `results/benchmark_validation_v9.json`.

During orchestration, the first workload’s canonical worker completed and wrote its 46 raw records, then the Phase 9 adapter encountered a missing metadata field before writing a summary. Those timings were preserved and the summary was recovered using the unchanged canonical `analyse` function. The intermediate and large runs then completed through the canonical worker. The final independent validation confirms all three result rows against their raw records; no timing records were discarded or duplicated.

## Limits

- This is one list-to-set family and one candidate implementation. The two eligible attempt IDs refer to the same bytes and do not increase independent evidence.
- Nested-loop, loop-invariant and repeated-lookup Phase 9 families have no candidate benchmark evidence because task-compatible canonical generation patterns were unavailable.
- Synthetic workload cardinalities are controlled experimental inputs and do not estimate production workload prevalence.
- Two `IMPROVED` workload observations do not establish family-wide behavior across other sizes or independent functions. This is not a production-readiness finding.

## Outputs

- `prebenchmark_validation_v9.json` — source/contract/candidate/correctness/invalidation gates and duplicate-attempt collapse.
- `results/raw_timing_observations_v9.jsonl` — all paired raw measurements.
- `results/benchmark_results_v9.jsonl` — three canonical workload summaries and outcomes.
- `results/benchmark_context_v9.json` — environment, protocol, collector hashes and workload dimensions.
- `results/benchmark_validation_v9.json` — independent audit with 55 passing checks.
- `validate_benchmark_v9.py`, `complete_canonical_benchmark_v9.py`, `run_verified_candidate_benchmark_v9.py`, `write_benchmark_context_v9.py` — Phase 9 orchestration and validation scripts. No canonical benchmark implementation was changed.

No candidate was regenerated or edited. No Phase 8, v3/v4 data, model, production, UI, energy-estimation or canonical benchmark code was modified. No model was trained. Stop here pending approval for any additional collection.
