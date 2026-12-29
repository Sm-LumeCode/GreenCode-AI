# Phase 8 Collection Efficiency and Evidence-Quality Audit

**Scope:** Read-only audit of the Phase 8 batch, its 20 family definitions, 40 provider records, correctness dispositions, benchmark results, and raw timing evidence.  
**Method:** The user-approved 95% paired bootstrap and 1.05/0.95 band were checked against the recorded Phase 8 protocol.  
**Disposition:** The timing records are internally reproducible, but collection lineage and generation quality are materially weaker than the summary suggests. Phase 8 is not sufficient evidence of regression safety or broad category performance.

## Executive findings

- Only 6 of 20 families produced any correctness-passing candidate and reached measurement. Benchmark coverage is 4/5 `list_to_set`, 2/5 `nested_loops`, and 0/5 for both `loop_invariant` and `repeated_lookup`.
- The recorded 40 attempts contain 17 `generated` statuses, but only 9 variants passed correctness. Of the 17, 6 failed behavior checks and 2 did not parse. This is a 52.9% correctness pass rate among outputs marked generated, and a 30% family-level benchmark yield.
- Candidate lineage is not reliable for every generated row. The candidate code for `NL_032` and `RL_031` through `RL_035` implements earlier task definitions rather than the final family contracts. The current manifest does not record the source or contract hash used for each generation attempt, so it cannot establish whether these were stale outputs, stale inputs, or responses that ignored the latest prompt. Two other superseded artifacts are explicitly listed, but this larger mismatch group is not.
- Phase 8 does not preserve a generation runner or prompt payload. The unmodified canonical generator reads the global metadata and writes to the shared generated-candidate tree; Phase 8 IDs are absent from that metadata. The evidence therefore does not show that the canonical generation pipeline was used end to end. The Phase 8 manifest records one demo pattern per family, but its `LTS_035` demo row still says `PY-MEM-001` while the final family metadata says `PY-DUPLICATE-SET-001`; its detail mentions a duplicate-detection shape. The LLM is assigned one pattern from Phase 8 metadata. This mismatch is not reconciled in the checkpoint.
- Benchmark integrity checks pass. There are 27 result rows, each linked to 46 raw timing records: 3 warm-up pairs and 20 measured pairs, with both implementations in each pair. I independently recomputed paired medians, speedups, bootstrap intervals, and IQRs from raw timings. All values matched the result records.
- Applying both reliability gates gives 16 reliable `IMPROVED`, 3 reliable `UNCERTAIN`, and 8 unreliable observations recorded as `UNCERTAIN`. There are no `REGRESSED` labels. One reliable small-workload observation has a paired interval below 1.0 but not wholly below 0.95, so it supports a small slowdown without meeting the approved regression rule.
- The 16 improvements are repeated workload/candidate observations from only six families. They are concentrated in the membership and indexing transformations and in the larger workload points. They do not establish broad improvement across the four categories.

## 1. Family-by-family coverage

?Reached benchmark? means at least one candidate passed correctness and had workload timing records. Workload counts are not family counts.

| Family | Category | Final candidate dispositions | Benchmark evidence | Why it did or did not reach benchmark |
|---|---|---|---|---|
| `LTS_031` | list_to_set | Demo passed; LLM failed to parse | 3 observations: 2 improved, 1 uncertain | Demo candidate passed. LLM output is an indented body fragment with no valid function suite. |
| `LTS_032` | list_to_set | Demo and LLM passed | 6 observations: 3 improved, 3 uncertain | Both variants passed differential checks. Small and large workload uncertainty includes a short measured batch; the LLM small workload is a reliable sub-5% slowdown. |
| `LTS_033` | list_to_set | Demo and LLM passed | 6 observations: 3 improved, 3 uncertain | Both variants passed. Small workloads did not clear the decision band; one medium demo observation failed the 5 ms minimum. |
| `LTS_034` | list_to_set | Demo and LLM passed | 6 observations: 4 improved, 2 uncertain | Both variants passed. One medium observation was below 5 ms; the LLM small observation failed both reliability checks. |
| `LTS_035` | list_to_set | Demo no-change; LLM rate-limited after final contract revision; prior LLM artifact invalidated | None | The final task is grouped distinct counts. The demo manifest transformation is inconsistent with the final pattern; its detail mentions a duplicate-detection shape. Groq returned HTTP 429 with `Retry-After: 864`. A prior candidate implements an earlier ordered-deduplication task and is explicitly ineligible. |
| `NL_031` | nested_loops | Demo no-change; LLM failed to parse | None | The demo membership rewrite was inapplicable. The LLM returned an earlier rectangle-overlap body with `return` outside a function. |
| `NL_032` | nested_loops | Demo no-change; LLM failed correctness | None | The final task is grid-neighbor sums. The LLM candidate implements an earlier shipment/window join and has the wrong signature. The demo manifest says the source had a syntax error, although the final source parses; no original-source hash or attempt version resolves that discrepancy. |
| `NL_033` | nested_loops | Demo no-change; LLM passed | 3 observations: all improved | The demo membership rewrite was inapplicable. The LLM index preserves first-match calibration semantics and passed. |
| `NL_034` | nested_loops | Demo no-change; LLM refused | None | The LLM judged the pair scan already optimal and declined a transformation. A refusal is not correctness failure or performance evidence. |
| `NL_035` | nested_loops | Demo no-change; LLM passed | 3 observations: 1 improved, 2 uncertain | LLM set-intersection candidate passed. The small and medium observations were unreliable; the large observation was improved. |
| `LI_031` | loop_invariant | Demo no-change; LLM connection error | None | No demo membership shape. Groq connection failure was recorded. |
| `LI_032` | loop_invariant | Demo no-change; LLM connection error | None | No demo membership shape. Groq connection failure was recorded. The contract also needs clarification about timezone normalization (see correctness section). |
| `LI_033` | loop_invariant | Demo no-change; LLM refused | None | The provider correctly observed that the function has no loop or repeated invariant expression for the requested hoist. |
| `LI_034` | loop_invariant | Both attempts invalidated after contract revision | None | The prior candidate artifact is a vector-projection rewrite, not a URL-decoding candidate. It is retained as invalidated and was not benchmarked. |
| `LI_035` | loop_invariant | Demo no-change; LLM refused | None | The LLM refusal refers to a `surcharge_rate` expression in an `orders` loop that is absent from the family. This is prompt-pattern mismatch evidence, not a family performance result. |
| `RL_031` | repeated_lookup | Demo no-change; LLM failed correctness | None | The LLM candidate implements a product-catalog join, not longest-prefix IP routing. Its behavior and argument shapes are incompatible with the final contract. |
| `RL_032` | repeated_lookup | Demo no-change; LLM failed correctness | None | The LLM candidate implements recipient preferences, not locale fallback. It indexes the wrong inputs and raises on the contract input. |
| `RL_033` | repeated_lookup | Demo no-change; LLM failed correctness | None | The LLM candidate aggregates quota rows and requires a second argument; the final function takes an idempotency-key stream. |
| `RL_034` | repeated_lookup | Demo no-change; LLM failed correctness | None | The LLM candidate maps event codes to templates and unpacks two-field rows; the final contract uses four-field specificity rules. |
| `RL_035` | repeated_lookup | Demo no-change; LLM failed correctness | None | The LLM candidate calculates storage tariffs and accepts two arguments; the final function resolves MIME suffixes with three arguments. |

Coverage is weakest in `loop_invariant` and `repeated_lookup`: neither has a benchmarked candidate. The five `repeated_lookup` LLM outputs are especially concerning because each is marked generated but implements a different task. The benchmarked `list_to_set` evidence is four families and largely one transformation recipe, not four independent transformation classes.

## 2. Candidate-generation efficiency and lineage

### Recorded yield

| Provider source | Attempts | Generated | Passed correctness | Correctness failed | Syntax/execution failed | No-change / refused / provider error / invalidated |
|---|---:|---:|---:|---:|---:|---:|
| Demo | 20 | 4 | 4 | 0 | 0 | 15 no-change, 1 invalidated |
| LLM | 20 | 13 | 5 | 6 | 2 | 3 provider errors, 3 refusals, 1 invalidated |
| Total | 40 | 17 | 9 | 6 | 2 | 23 non-runnable or invalidated |

The generated-output yield is 17/40 attempts (42.5%). The pass rate among generated outputs is 9/17 (52.9%). Only 6/20 families (30%) reached benchmark. The Demo provider?s result is not a broad failure: it is a deterministic `PY-MEM-001` rewriter. Its 15 no-change results mostly reflect attempting that one pattern on other categories. The LLM provider?s yield is materially worse and has both transport/rate-limit failures and task-alignment failures.

### Routing and prompt evidence

- The canonical `generate_candidates.py` tries its Demo pattern list and maps LLM patterns by category. Phase 8 records one demo attempt per family with a `PY-MEM-001` candidate ID, including non-list categories. Its LLM pattern for `repeated_lookup` is `PY-INDEX-001`, while the canonical category mapping is `PY-CATEGORY-COUNT-001`. The Phase 8 collection has no saved generator runner, prompt payload, retrieved-example IDs, prompt version, or input hash to reconcile these routes.
- The canonical `PY-INVARIANT-HOIST-001` provider instructions in `groq.py` prescribe hoisting a specific `surcharge_rate` sum from an `orders` loop. Phase 8?s LI tasks are unrelated. This matches the unrelated refusal text for `LI_035` and makes this pattern unsuitable for these definitions without a task-compatible canonical route.
- The canonical `PY-INDEX-001` instructions prescribe an ID index with `dict.setdefault` and first-record-wins semantics. That is appropriate for `NL_033` but not grid neighbor sums, IP longest-prefix lookup, access-control specificity, MIME suffix resolution, or the other final tasks. A generic category label does not specify each task?s duplicate, tie, ordering, or indexing semantics.
- `NL_034`?s refusal is a valid safe refusal: no candidate is required when the provider cannot demonstrate a semantics-preserving optimization. Conversely, candidates that implement another function should be recorded as input/contract mismatch, not accepted as generated candidates for that family.
- `GroqProvider` uses a 30-second API timeout. No timeout status is recorded here. The recorded transport errors are connection failures for `LI_031` and `LI_032`; `LTS_035` has a 429 rate limit with a long `Retry-After`. The collection records no retry history, so it is unknown whether or how retry policy was applied. These errors are distinct from model refusals.

### Contract revisions and stale outputs

The batch changed multiple family definitions after initial generation. The checkpoint explicitly mentions `LTS_035` and `LI_034`, and the invalidated-artifact list contains those two old outputs. But `NL_031`, `NL_032`, and `RL_031` through `RL_035` also have code or manifest explanations matching earlier task definitions. The current files lack immutable original/contract hashes and attempt IDs, so the collection cannot prove which source revision each response used. `generation_status=generated` consequently overstates usable generation yield for these rows.

A contract change should create a new versioned candidate attempt with input-source hash, contract hash, prompt/provider version, and a new output path. Old output and status should remain linked to the old version. The current single-row-per-family/provider manifest cannot distinguish first attempts, retries, replaced outputs, and final attempts. Its LTS_035 demo pattern remains the earlier `PY-MEM-001` value even though the final metadata specifies `PY-DUPLICATE-SET-001`; this makes that row?s actual transformation lineage ambiguous. Several provider detail strings also contain mojibake, reducing audit readability.

## 3. Correctness evidence and failure patterns

The correctness runner compares original and candidate return values, exception type and message, and post-call argument state on deterministic cases, 500 seeded small workload instances, and the planned benchmark inputs. This caught the task/signature mismatches before timing. The failures are not reasons to relax the contract.

### Observed failure classes

1. **Incomplete or malformed replacement text (2 execution failures).** `LTS_031` is an indented body fragment and fails with `IndentationError`; `NL_031` has `return` outside a function. Neither entered correctness cases or benchmark measurement.
2. **Wrong task/signature (five of six correctness failures).** All five `RL_031`?`RL_035` candidates implement earlier catalog/preferences/quota/template/tariff tasks. They fail on the first family-specific contract cases and nearly all generated cases. `NL_032` similarly implements an earlier shipment/window task instead of a grid function. These are candidate lineage or generation-target failures, not subtle performance rewrites.
3. **Correct matching transformation (nine variants).** Four Demo variants and five LLM variants passed. `NL_033` and `NL_035` demonstrate that appropriately matched indexing/set transformations can pass the differential checks.

### Test and contract limits

- The collection?s differential runner is not the canonical Phase 7 verifier. It does not use the existing Hypothesis strategies, 1,500 property examples, static validator, or per-candidate subprocess timeout. It loads generated code directly in its process. The canonical verifier itself is hard-coded to older function IDs, so a data-driven Phase 8 adapter is needed; the current batch instead used a narrower custom runner.
- The Phase 8 test file?s builder test catches every exception and continues. It proves builders and originals execute where possible, but it is not an expected-output oracle. Differential agreement also cannot establish that the original implementation matches its written contract.
- The runner compares Python values directly. Dict equality does not test insertion order, although `LTS_035` explicitly promises first-seen dict key order. No candidate for that final contract was tested. The runner also does not capture stdout or result aliasing; those are not prominent in the current pure-function contracts but are part of the canonical verifier?s broader behavioral checks.
- Correctness results do not record candidate SHA-256 or original-source SHA-256. The benchmark rows contain a candidate hash, but that hash is not linked to a hash recorded at correctness time. The original benchmark source hash is not recorded either. This weakens the chain proving the measured code is exactly the verified code.
- Some membership contracts do not state hashability. For example, `LTS_031` and `LTS_033` use tuple membership against lists, while the candidates convert those tuples to sets. The builders only use strings, but the written contracts do not explicitly constrain pair elements to hashable types. If unhashable field values are permitted, set construction can change behavior from linear membership to `TypeError`.
- `LI_032` says ?UTC-normalized? in its contract, but the implementation assigns UTC only to naive datetimes and otherwise preserves the input timezone while subtracting `offset_minutes`. The intended relationship between timezone conversion and the explicit offset is ambiguous. Clarify the contract and add expected-output cases before considering candidates.
- `LI_034`?s final contract is the `errors` policy for `urllib.parse.unquote`; its old candidate was a vector-projection transformation. The invalidation record correctly prevents that output from entering correctness or performance counts.

## 4. Benchmark integrity and evidence quality

### Raw-record validation

I checked all 1,242 JSONL records against the 27 result rows:

- Each experiment has 46 records: 6 warm-up implementation timings (3 pairs) plus 40 measured implementation timings (20 pairs).
- Every pair has one original and one candidate timing, matching pair index and batch-call count. All elapsed values are positive.
- Measured leading order is balanced 10 original-first and 10 candidate-first pairs per experiment.
- For all 27 experiments, `median_paired_speedup`, speedup from implementation medians, both runtime medians, both IQRs, and both bootstrap bounds reproduce from raw timings using the recorded seed and the existing collector analysis function.
- The candidate SHA in each result matches its current candidate file. The raw record and result rows retain workload, candidate and original paths, environment, collector/worker hash, timestamp, seed, and protocol settings.
- No execution-failure rows were recorded by the benchmark worker. Energy fields are unavailable and were not used.

The saved validation summary says all result statistics were reproduced. Independent checks agree. I found no missing or duplicate timing implementation within a pair, no broken experiment-to-result mapping, and no confidence-interval mismatch.

### Reliability failures

Eight of 27 observations are unreliable under the recorded gates. The failure sets overlap in two observations.

| Reliability issue | Observations | Affected workloads |
|---|---:|---|
| Maximum relative IQR > 0.30 | 3 | `LTS_031` size 120; `LTS_034` LLM size 12; `NL_035` LLM size 12 |
| Minimum measured batch < 5 ms | 7 | `LTS_032` Demo size 12; `LTS_032` LLM size 1,200; `LTS_033` Demo size 120; `LTS_034` Demo size 120; `LTS_034` LLM size 12; `NL_035` LLM sizes 12 and 80 |
| Both checks failed | 2 | `LTS_034` LLM size 12; `NL_035` LLM size 12 |

The benchmark worker calibrates a batch toward 5 ms, but that target does not guarantee the *minimum measured* batch across all pairs remains at least 5 ms. Seven observations fell below the stricter minimum used for collection reliability and were correctly kept `UNCERTAIN`. Future runs should prespecify a remeasurement rule when measured pairs fall below the floor, retain both runs, and use only the adjudicated reliable run for a directional label.

### Improvements, family concentration, and workload bias

| Family | Improved workload observations | Uncertain observations | Largest paired median speedup |
|---|---:|---:|---:|
| `LTS_031` | 2 | 1 | 12.46x |
| `LTS_032` | 3 | 3 | 19.29x |
| `LTS_033` | 3 | 3 | 22.99x |
| `LTS_034` | 4 | 2 | 6.97x |
| `NL_033` | 3 | 0 | 23.58x |
| `NL_035` | 1 | 2 | 2.26x |

All 16 improved observations come from these six families. Twelve are in `list_to_set`; four are in `nested_loops`. Candidate variants for the same family share workload design and do not create independent family evidence.

The workload-size split shows a strong scale effect:

| Input size | Observations | Improved | Uncertain | Unreliable |
|---:|---:|---:|---:|---:|
| 12 | 9 | 3 | 6 | 3 |
| 80 | 2 | 1 | 1 | 1 |
| 120 | 7 | 4 | 3 | 3 |
| 400 | 2 | 2 | 0 | 0 |
| 1,200 | 7 | 6 | 1 | 1 |

The largest speedup is `NL_033` at size 400 (paired median 23.58x; 95% interval 21.24?25.26). The highest membership speedups occur at size 1,200. These are plausible algorithmic gains: the candidate builds a hash index or set once, then replaces many linear membership scans. They are not evidence of a timer error, given paired integrity and reproducible intervals. They are also not a general production estimate: the builders deliberately scale lookup cardinality and repeated probes to exercise those transformations.

The clearest adverse signal is `LTS_032` LLM at size 12: paired median speedup 0.914 and 95% interval 0.829?0.995, with relative IQR 0.225 and minimum measured batch 6.69 ms. It is statistically below 1.0 but its interval is not wholly below 0.95. It therefore remains `UNCERTAIN` under the approved practical band. This is evidence of a small measured slowdown, not a confirmed `REGRESSED` label.

No unreliable observation was labeled `REGRESSED`. The eight unreliable records remain `UNCERTAIN`, and no regression family is present.

## 5. Negative-class coverage

There is no confirmed regression family because no family produced an interval wholly below 0.95 after reliability checks. This does not imply that the transformations are safe. One reliable small-workload slowdown did not clear the practical regression boundary; another low-size point estimate was unreliable. Most successfully benchmarked candidates were set/index construction transformations and won strongly as repeated work grew. The other categories did not reach benchmarking at all.

The v4 collection planning convention counts a reliable `UNCERTAIN` observation as negative class while keeping it separate from confirmed `REGRESSED`. On that convention, the batch contributes two families with at least one reliable uncertain observation (`LTS_032`, `LTS_033`) and zero confirmed regression families. It does not meet the Phase 8 goal of 14 regression families or the broader negative-family target. Multiple sources and sizes within a family cannot fill those independent-family counts.

Naturally informative regression conditions to collect include small workloads where setup cost is not amortized, low hit rates where preprocessing still occurs, tiny lookup tables, candidates that add conversion or allocation, and workloads with distribution/cardinality that differs from the builder?s favorable repeated-probe case. These conditions should be selected and documented before timing, without forcing a candidate to be slow or assigning a label in advance. Also collect nested and invariant work where the original already has low per-item cost, so any index/hoist setup cost is measured honestly.

## 6. Prioritized design for the next collection batch

### P0: Fix lineage before adding more families

1. Use the canonical GreenCode candidate-generation orchestrator. First make its input/output roots data-driven or provide a versioned Phase 8 adapter so it can operate in the isolated phase directory without mutating global metadata or shared outputs. Do not call providers directly as a substitute.
2. Freeze each family?s source and contract before the first attempt. Record source SHA, contract version/hash, pattern ID, prompt version, retrieved examples, provider/model, request ID, response, status, and candidate SHA. Every retry gets a new attempt ID and immutable output path. A contract edit invalidates all prior attempts for that family, not just the two files presently listed.
3. Route by a transformation that actually applies to the source. Add a preflight that checks the intended AST shape and function signature before a provider call. Use category routing only as a default; require task-level pattern semantics and reject mismatched prompts. Do not weaken correctness or suppress safe refusals.
4. Honor provider failure classes separately. Keep no-change, not-applicable, refusal, malformed output, connection error, timeout, rate limit, and contract invalidation distinct. Respect `Retry-After`; log retries rather than overwriting the first attempt.

### P1: Put correctness on the canonical, family-aware path

- Extend the existing verifier through a versioned family/spec adapter rather than duplicating its behavior. Retain the 500 seeded cases and add the canonical property-based strategy and static checks where applicable.
- Parse candidates and verify that the expected function name and signature exist before execution. Run each candidate in a bounded subprocess, record a candidate hash at verification, and require the benchmark candidate hash to match it.
- Turn contract edge cases into explicit expected outcomes, including ordering-sensitive dicts, missing keys, duplicate keys, ties, empty inputs, timezone-aware and naive timestamps, invalid decoder/format arguments, and hashability constraints.
- Preserve current strict semantics. A candidate that changes its algorithm, task, exception behavior, tie rules, or data shape remains rejected.

### P2: Pilot before scaling the family count

Run a small, separately approved pipeline pilot with one novel family from each category. The pilot is complete only when:

- Every family has a pre-generation uniqueness review, frozen contract, workload plan, and source hash.
- Every provider attempt has a versioned, reconstructable record and a terminal status; every output is linked to the exact prompt input and contract version.
- At least one candidate per pilot family is generated by the canonical route and passes the family-aware correctness gates, or the family is explicitly documented as unsupported by the available transformation/provider. Do not benchmark rejected or mismatched candidates.
- Each eligible candidate?s predeclared workload observations retain all raw pairs and provenance. Every directional label is based on 20 complete pairs, balanced order, a reproducible 95% paired interval, relative IQR at most 0.30, and minimum observed batch at least 5 ms. Short/noisy runs are retained and remeasured under a prespecified rule.
- The report separates attempt yield, candidate correctness yield, eligible families, measured workloads, reliable outcomes, and independent-family counts.

### P3: Expand collection toward the missing evidence

After the pilot passes those process checks, prioritize additional `loop_invariant` and `repeated_lookup` families, then nested-loop tasks with distinct semantics. These are the categories with zero or weak measured coverage. Include predeclared small, intermediate, and large workloads and document lookup size, hit/miss rate, reuse count, and setup work. Spread candidates across sources where the canonical pipeline supports them; no source or workload variant counts as another family.

For each family, completion means its original contract and input hashes are frozen; generation attempts are fully accounted for; every candidate is either rejected with a reason or passes correctness; and every intended workload has raw timing records plus a reproducible interval or a preserved reliability-failure/retest status. Performance outcomes remain empirical and unassigned before measurement. Continue collecting until the independent-family targets are reached; do not claim the 14-regression target from candidate counts, failed correctness, noisy runs, or repeated workloads.

## 7. Audit scope and limits

Read-only artifacts inspected include the Phase 8 collection report; family metadata and design manifest; behavioral specifications; generation checkpoint; candidate manifest; correctness results; rejected and invalidated candidate ledgers; all 20 originals; every retained candidate file; workload/specification code; correctness tests and runner; benchmark runner and worker; benchmark results; all raw timing rows; benchmark execution-failure file; and the benchmark validation summary. I also inspected the canonical dataset generation, verification, and benchmark scripts; the Demo and Groq providers; the provider base; and the prompt builder/retriever/pattern instructions.

The Phase 8 directory does not contain the original candidate-generation driver or complete prompt/response payloads. Consequently, the exact input source used for some stale LLM outputs and the full retry history cannot be reconstructed. The report distinguishes observed mismatches from their unproven cause. No performance, correctness, model, dataset, or production code was changed during this audit; only this audit report is to be added.
