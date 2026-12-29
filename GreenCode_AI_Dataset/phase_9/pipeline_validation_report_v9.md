# Phase 9 pipeline validation report

## Result

The isolated generation orchestration and metadata/candidate roots work for a one-family canonical Demo attempt. Task-level preflight correctly declines the other three category routes because the canonical provider recipes do not preserve their contracts. The canonical correctness worker could not run: the only installed interpreter is Python 3.14 and `hypothesis` is not installed. The adapter did not bypass the canonical verifier. Therefore **zero candidates were correctness-cleared and zero benchmarks were run**.

## Integrity checks

`validate_phase9.py` reported passed for all 4 source hashes, all 12 append-only attempts having unique IDs and terminal status, all generated candidate hashes matching their files, all available prompt/response objects being present, and candidate hash equality for the three attempted verification records. One initial set of four attempts is separately marked invalid in `invalidations_v9.jsonl`: the first adapter version hashed normalized in-memory source text instead of on-disk Windows bytes. Those records and candidate files remain preserved. They are not valid verification or benchmark evidence. The two later generation invocations used on-disk source hashes.

The ledger has 3 `GENERATED` attempts (all for `P9_LTS_001`) and 9 `REJECTED_PATTERN_MISMATCH` attempts. Among the generated attempts, one is invalidated by the source-hash issue. The remaining two have full canonical Demo requests and responses, provider/source version hashes, request IDs, candidate paths, and candidate SHA-256 values. There were no provider retries, no LLM API requests, and no response IDs from an external provider. Re-running the adapter during development created new UUID attempts; these were not overwrites. `retry_history` is empty because there was no retry within a provider call. The initial source-hash correction is explicitly captured in the invalidation ledger.

Three canonical verifier subprocess attempts are recorded as `EXECUTION_FAILED` because importing canonical `verify_candidates.py` raised `ModuleNotFoundError: hypothesis`. Signature preflight and the existing static validator ran; static validation passed for the generated candidates. Static validation is not a substitute for correctness. No correctness result is `CORRECTNESS_PASSED`, so hash-gating prevented benchmark invocation.

The benchmark result and raw timing ledgers contain zero records. Thus raw-to-summary reconciliation is **not applicable**, not passed. If a future candidate becomes eligible, the adapter uses the unmodified canonical benchmark worker and `analyse` function, preserving its 3 warmups, 20 paired observations, balanced order, 10,000-resample 95% paired bootstrap, and 1.05/0.95 band. It retains raw timings and prespecifies one remeasurement whenever maximum relative IQR exceeds 0.30 or minimum measured batch duration is below 5 ms. Both runs remain in the evidence ledger; a direction is eligible only from a reliability-passing run.

## Tests and commands

Passed: `python -m unittest discover -s GreenCode_AI_Dataset/phase_9/tests -v` (4 Phase 9 tests; includes original-function contract edges, workload determinism, unique IDs, and terminal ledger records).

Passed: `python GreenCode_AI_Dataset/phase_9/validate_phase9.py` (all applicable hash/lineage/gating checks passed).

Blocked: canonical correctness subprocess, due to missing `hypothesis` dependency in the sole installed Python environment. This is an environment limitation, not a candidate correctness failure. No packages were installed.

Generation command: `python GreenCode_AI_Dataset/phase_9/phase9_runner.py` (executed three times while correcting adapter hash capture and adding lineage metadata; attempts were append-only). No benchmark command was run independently; benchmark dispatch is gated by canonical correctness pass.

## Remaining pilot blockers

1. Supply a Python environment with the canonical verifier dependencies, especially Hypothesis, then rerun canonical verification against the unchanged candidate hashes. No performance decision is authorized from the current state.
2. The current canonical generation recipes do not include task-compatible routes for nested-loop all-pairs, station tariff hoisting, or archive table lookup. The preflight must continue to block these requests until a suitable canonical pattern exists. The adapter does not invent or handcraft candidates.
3. The pilot has no timing evidence, so reliability checks, remeasurement behavior, raw-result reconciliation, and label decisions are implemented but not empirically exercised in this pilot.

No Phase 8, v3/v4 dataset, production extension, energy estimator, model artifact, or canonical generator/verifier/benchmark source file was modified. All new files are inside Phase 9.
