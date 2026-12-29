# Phase 9 isolated collection pipeline pilot

**Disposition: pilot infrastructure is partly exercised, but collection stopped before performance measurement.** Four family definitions and the isolated adapter were created. No candidate passed canonical correctness, so no benchmark evidence or performance labels exist. This is not an ML readiness result.

## Families and candidate outcomes

| Family | Category | Generation disposition | Correctness / benchmark |
|---|---|---|---|
| `P9_LTS_001` | list_to_set | Canonical Demo `PY-MEM-001` generated a candidate in three separate UUID attempts during adapter development. One early attempt was invalidated due to the initial newline-sensitive source hash bug. Two later attempts have matching on-disk source hashes and complete stored request/response payloads. | Canonical verifier subprocess could not import `hypothesis`. Static validator passed; that does not clear correctness. No benchmark. |
| `P9_NL_001` | nested_loops | Canonical `PY-INDEX-001` preflight rejected: first-record ID indexing is incompatible with all matching pairs and duplicate multiplicity. | Not sent to provider; no correctness or benchmark. |
| `P9_LI_001` | loop_invariant | Canonical invariant prompt is hard-coded to surcharge/order arithmetic and is not applicable to tariff string joining. | Not sent to provider; no correctness or benchmark. |
| `P9_RL_001` | repeated_lookup | Canonical category-count prompt is product aggregation and changes the lookup result shape. | Not sent to provider; no correctness or benchmark. |

The four definitions include multiple deterministic workload sizes and independent edge checks for order, duplicates, missing keys, identity and empty inputs. The uniqueness assessment is recorded in `behavioral_contracts_v9.md`. Category diversity in the definitions does not imply candidate or benchmark coverage.

## Evidence counts

- 4 independent family definitions.
- 12 immutable generation attempt records: 3 `GENERATED` and 9 `REJECTED_PATTERN_MISMATCH`.
- 4 early attempts are separately invalidated because the first adapter version hashed normalized in-memory source text rather than on-disk Windows bytes. Their files remain preserved and excluded from evidence.
- 3 generated records have canonical verifier result records, all `EXECUTION_FAILED` due to missing `hypothesis`; one also has the source-hash invalidation. There are **0 correctness-passed candidates**.
- 0 benchmark observations and 0 raw timing records. No performance outcome is assigned.
- No Groq/API request and no provider retry occurred. The ledger captures complete canonical Demo request and response objects where generation was invoked. Provider/request lineage for rejected routes records why no request was sent.

The adapter preserves isolated roots per generation attempt, invokes the unmodified canonical generation orchestrator for the applicable Demo route, and uses the existing canonical verifier worker rather than a replacement. Benchmark dispatch is blocked unless current source and candidate hashes equal the successfully verified hashes. If enabled after correctness passes, the adapter invokes canonical benchmark worker/analysis code with 20 paired measurements, balanced order, and approved 95% paired bootstrap / 1.05–0.95 band. A single remeasurement is prespecified for IQR above 0.30 or measured batch below 5 ms; both runs remain recorded.

## Validation

- Phase 9 unit tests: **4 passed** (`python -m unittest discover -s GreenCode_AI_Dataset/phase_9/tests -v`). Tests cover family ID/signature uniqueness, seeded workload repeatability, original contract edge cases, and terminal generation ledger entries.
- `validate_phase9.py`: **passed** all applicable source/candidate hash, attempt terminal-state, prompt/response presence, and verification-to-candidate hash checks.
- `python -m compileall -q GreenCode_AI_Dataset/phase_9`: passed.
- Canonical correctness validation: blocked because the sole installed Python 3.14 interpreter lacks `hypothesis`. The canonical verifier dependency was not installed and no weaker verifier was substituted.
- Raw timing reconciliation: not applicable because no candidate became eligible for benchmark.

## Stop condition and next action

The pilot stops here. To continue, provide an environment with the canonical verifier dependencies and run verification against the preserved candidate hashes. The three preflight-rejected families need task-compatible canonical generation patterns before any provider request. No manual candidate should be substituted. Benchmark only a candidate that passes the canonical correctness and hash gates.

## Phase 9 outputs

- `phase9_runner.py` — isolated generation, canonical verification adapter, and gated benchmark adapter.
- `family_specs_v9.py`, `family_definitions_v9.json`, `families/` — four original functions, contracts, frozen source hashes, and workload builders.
- `behavioral_contracts_v9.md` — behavior, workload, and task-level route assessments.
- `candidate_attempt_ledger_v9.jsonl`, `attempts/`, `invalidations_v9.jsonl` — immutable attempts, full canonical Demo request/response records, and invalidation evidence.
- `correctness/`, `_verify_child.py` — canonical verifier attempt records and family-aware adapter process.
- `_benchmark_child.py`, `results/` — isolated canonical benchmark adapter and evidence directory; no timing rows were produced.
- `tests/test_phase9_pipeline.py`, `validate_phase9.py`, `pipeline_validation_report_v9.md` — validation and test artifacts.

Existing Phase 8, v3/v4 datasets, model artifacts, production code, UI, energy estimation, and canonical generation/verifier/benchmark source files were not modified. All Phase 9 outputs are confined to `GreenCode_AI_Dataset/phase_9/`.
