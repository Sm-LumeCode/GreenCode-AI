# Phase 9 task-level generation coverage audit

**Scope:** Read-only review of the three Phase 9 families without benchmarked candidates and the canonical generation, prompting, and validation interfaces. No generation, verification, or benchmark was run for this audit.

## Executive finding

The three gaps are caused by task-level semantic mismatch in the existing pattern implementations and routing, not by missing broad category names. The canonical collector has category defaults, but those defaults bind to narrow hard-coded transformations. The Demo provider can recognize only its implemented AST templates; Groq receives pattern-specific semantic instructions that describe different tasks. Few-shot retrieval cannot bridge the gap: all eight bundled examples are labeled `PY-MEM-001`, including the one nested-loop example, which demonstrates set membership inside a nested loop rather than a two-list join.

There is no single canonical pattern registry. The IDs and supported sets are duplicated across the dataset orchestrator, Demo dispatch, Groq prompt branches, and API router. This creates drift: the dataset orchestrator lists `PY-DUPLICATE-SET-001`, the Demo has an implementation for it, but the API router's supported set omits it. More importantly for these gaps, none of those lists provides contract-aware task routing.

## Coverage matrix

| Category | Family | Function | Existing pattern routed | Compatibility | Exact blocker | Recommended minimal change |
|---|---|---|---|---|---|---|
| `nested_loops` | `P9_NL_001` | `pair_route_windows(trips, windows)` | `PY-INDEX-001` | **Incompatible** | The contract returns every matching `(trip, window)` pair in trip-major/window order, preserving duplicate pairs and original object references. Demo's implementation recognizes a narrow `records` / `requested_ids` loop with `record["id"] == requested_id`, breaks after the first match, appends `record["name"]`, uses `setdefault`, and omits missing IDs (`demo.py:934-1095`). Groq gives the same first-record/name/omit-missing semantics (`groq.py:87-101`). Those semantics lose all-pairs multiplicity and produce a different result shape. | Add a distinct ordered multi-match join pattern, with AST preflight for this pair loop and a provider implementation that indexes `route_key` to an ordered list of windows, then emits every match per trip. Before enabling it, clarify whether route keys are restricted to stable hashable strings and `windows` is a stable re-iterable collection: the current contract does not say so, while hash indexing needs hashability and consuming/indexing windows once can differ from re-iterating it for each trip. Preserve the original empty-input and `KeyError` timing; in particular, do not inspect window keys when there are no trips. |
| `loop_invariant` | `P9_LI_001` | `render_station_receipts(stations, tariff)` | `PY-INVARIANT-HOIST-001` | **Incompatible as implemented** | The source recomputes `" / ".join(tariff)` inside each loop iteration (`family_specs_v9.py:26-33`). Demo's named rewrite recognizes only a local `orders` loop, a range-derived pure surcharge `sum`, `surcharge_rate`, fixed `tax_rate`, and rounded result append (`demo.py:1154-1237`). Groq explicitly orders that exact surcharge expression hoisted from `orders` (`groq.py:108-113`). A direct join hoist is not automatically equivalent: if `stations` is empty, the original never evaluates `join`; hoisting can raise eagerly. A one-shot `tariff` iterator is consumed once per station by the original but only once by a hoisted expression. The current contract doesn't specify a reusable sequence or station container. | Add a join-hoist pattern only after a versioned contract states the admissible container/reiteration semantics, or make the transformation preserve lazy evaluation and prove safe input stability. Preflight should recognize the join call, loop structure, lack of mutation, and applicable types. Add edge cases for zero stations, one-shot iterables, empty tariff, bad tariff elements, and repeated station values. |
| `repeated_lookup` | `P9_RL_001` | `resolve_archive_profiles(records, profile_table)` | `PY-CATEGORY-COUNT-001` | **Incompatible** | The function performs membership plus value lookup in `profile_table` for each record and emits one value or `None` (`family_specs_v9.py:36-43`). The routed pattern is product-category aggregation: its canonical prompt initializes ordered zero-count categories and counts product rows (`groq.py:114-120`); Demo recognizes a specific `categories`/`products` nested scan and emits a counts dictionary (`demo.py:1239-1300`). That changes both operation and output shape. `PY-INDEX-001` is not a general lookup pattern; it is the first-record nested join above. | Add a separate per-call repeated-key cache pattern only for a proven stable mapping and supported key semantics. Preserve one output per input, order, duplicates, absent-key `None`, present values that are `None`, `KeyError` for missing record fields, and mapping exceptions. Clarify whether `profile_table` must be an exact built-in dict and `archive_code` a string; otherwise caching may change custom mapping or equality behavior. Include repeated-key and mostly-unique-key workloads, since benefit depends on reuse. |

## Why the current canonical path does not produce compatible candidates

### Routing and pattern availability

`GreenCode_AI_Dataset/scripts/generate_candidates.py:9-15` contains a six-ID `PATTERNS` list and a four-category `CATEGORY_PATTERN` map. For Demo, `run()` calls each listed pattern without first matching it to the target AST (`:50-67`). For LLM, it selects one pattern solely from the category (`:80-82`). Thus `nested_loops` maps to first-ID-match indexing, `loop_invariant` maps to surcharge hoisting, and `repeated_lookup` maps to product category counting.

The Demo provider dispatches those IDs to separate functions (`services/ai-ml/generation/providers/demo.py:699-723`). This is not a generalized transformation engine: `PY-INDEX-001`, `PY-INVARIANT-HOIST-001`, and `PY-CATEGORY-COUNT-001` each call a narrowly shaped rewriter (`:709-717`). The source-specific checks above explain why the functions refuse or fail to apply to the Phase 9 definitions. Safe refusal is correct under current capabilities.

Groq's system prompt asks it to preserve signatures, ordering, duplicates, exceptions, mutation, and empty-input behavior, and to refuse unsafe changes (`services/ai-ml/generation/providers/groq.py:35-54`). Its per-pattern additions then specialize `PY-INDEX-001` to first-record ID lookup, `PY-INVARIANT-HOIST-001` to surcharge arithmetic, and `PY-CATEGORY-COUNT-001` to ordered category aggregation (`:87-120`). A broad `category` field in `GenerateRequest` (`services/ai-ml/api/models.py:134-147`) does not change those task-specific instructions.

The API router has a separate hard-coded supported-pattern set (`services/ai-ml/app/routers/generate.py:30-31`) and uses Demo output as a preflight before provider selection (`:36-47`). Its candidate guards and additional pattern rules run later (`:126-155`). The dataset collection orchestrator calls provider classes directly rather than this API router, so API route checks do not supply the missing task-level route in this collector. Cheap candidate guards in `generation/validators.py:688+` check structural/security properties; they do not define the three missing semantic transformations. The canonical dataset verifier remains the behavioral gate (`GreenCode_AI_Dataset/scripts/verify_candidates.py:98-140, 183-204`).

### Prompt construction and examples

The system prompt is versioned `v1.0` (`services/ai-ml/generation/prompts/system_prompt.py:6`). The builder includes a pattern/category heading, target code, schema, and retrieved examples (`prompts/builder.py:42-96, 175-218`). The retriever scores pattern ID and shallow structural features (`prompts/retriever.py:66-110`); it does not compare the target function's behavioral contract with the transformation's semantics. The Groq path calls the builder with `k_examples=0` (`providers/groq.py:84`), but the retriever clamps `k` to at least one (`retriever.py:80`). All eight example JSON files are `PY-MEM-001`; `ex_06_nested_loops` is still a list-membership/set-hoist example, not an all-pairs join. There are no task-compatible examples for these three families.

## Safe capability assessment by task

### `P9_NL_001`: all-pairs route join

The target's required output is a sequence of every matching pair, in nested-loop order. A correct indexed form must retain all windows for each route key in their original order, then iterate trips in original order and append the whole matching window sequence. It cannot use first-value `setdefault`, overwrite duplicates, omit equal-key duplicates, or append only a name.

An ordered multimap could reduce repeated scans if route keys are safely hashable and the right-side input is stable and re-iterable. The Phase 9 contract currently specifies equality but not key type/hashability or reiteration. The workload builder uses strings and lists (`family_specs_v9.py:23`), but generated workloads do not narrow the contract. Building the index eagerly can also change empty-trip and `KeyError` behavior; a safe implementation would need lazy index construction after the first trip key has been evaluated. Therefore the algorithm is only a candidate design, not presently proven safe for the frozen contract.

### `P9_LI_001`: repeated join expression

The apparent hoist is `suffix = " / ".join(tariff)` before the station loop. It is safe only under additional conditions. At minimum, the source contract needs to define the relevant input types/reusability and preserve the fact that an empty `stations` input doesn't evaluate the join. Reuse of a generator or custom iterable can be observably different. The existing surcharge pattern neither matches this AST nor proves these properties.

### `P9_RL_001`: duplicate-key table lookup

The present code already uses a direct mapping lookup; category membership or nested record indexing is unrelated. A cache could avoid repeated mapping operations for repeated archive codes, but it adds setup and cache behavior, can cost more when keys are mostly unique, and may change behavior for stateful/custom mappings. The current builder produces string record keys and a dict (`family_specs_v9.py:44`), but the behavioral contract does not state those as the complete input domain. A task-level pattern should require/prove a stable dict contract or decline to rewrite broader inputs.

## Recommended controlled next pilot (maximum one family per category)

Use only the three existing families, one each, if the project accepts versioned clarifications to their input domains. Do not edit the frozen v9 definitions silently.

1. **Before generation:** create a versioned contract addendum for route-key type/equality; station and tariff container types, one-shot behavior, and empty-station exception behavior; and profile-table/key stability and supported mapping type. If a safe domain cannot be stated without changing intended semantics, retain the family as unsupported.
2. **Implement one central pattern registry** that records pattern ID/version, supported provider implementations, required AST, semantic preconditions, failure/refusal codes, and validation rule. Make the collector's route, API route, provider prompt selection, and semantic guards consume the same registry. Remove category-only selection as a sufficient route decision; category may narrow candidates, but an AST/contract compatibility check must select or reject.
3. **Add three task-level routes**: ordered multi-match join; safe repeated join hoist with lazy/empty behavior covered; stable-dict repeated-key lookup cache. Add provider implementations and task-specific verified examples. Version prompts and record selected pattern, prompt, and example IDs for every attempt.
4. **Pilot one family per category** with one frozen attempt each. Record preflight reasons/refusals, then use the unchanged canonical correctness verifier. Only correctness-passed, hash-identical candidates may proceed to the canonical benchmark. Keep setup-favorable and setup-cost workloads, all raw timings, and reliability failures. Count each family once; workloads and attempts remain observations.
5. **Stop on first unresolved semantic mismatch.** Do not use a generic LLM response or a passing finite test suite as a substitute for contract-compatible routing and canonical verification.

## Uncertainty and boundaries

- The Phase 9 source contracts do not explicitly constrain route-key, tariff container, `stations` container, or profile mapping/key types. The workload builders are narrower than the prose contracts. Whether those types are intended as preconditions is a project decision.
- A hash index/cached lookup can change behavior for unhashable keys, unusual equality/hash implementations, custom mutable mappings, and stateful iterables. No existing pattern proves these Phase 9 domains safe.
- The report establishes that existing implemented templates and hard-coded prompts are mismatched. It does not establish that a future LLM could never propose a correct candidate under a new prompt; that candidate would still need the unchanged canonical verifier.
- This is task-level generation coverage only. It does not change the one-family Phase 9 benchmark count: `P9_LTS_001` remains the sole benchmarked independent family; its duplicate attempts do not add evidence. Nested loops, loop-invariant computations, and repeated lookups remain without benchmarked Phase 9 candidates.

## Files inspected

- `GreenCode_AI_Dataset/phase_9/family_specs_v9.py`
- `GreenCode_AI_Dataset/phase_9/behavioral_contracts_v9.md`
- `GreenCode_AI_Dataset/phase_9/phase9_pilot_report.md`
- `GreenCode_AI_Dataset/phase_9/verification_environment_report_v9.md`
- `GreenCode_AI_Dataset/phase_9/benchmark_report_v9.md`
- `GreenCode_AI_Dataset/phase_9/verification_environment_results_v9_rerun.jsonl`
- `GreenCode_AI_Dataset/scripts/generate_candidates.py`
- `GreenCode_AI_Dataset/scripts/verify_candidates.py`
- `services/ai-ml/generation/providers/demo.py`
- `services/ai-ml/generation/providers/groq.py`
- `services/ai-ml/generation/prompts/system_prompt.py`
- `services/ai-ml/generation/prompts/builder.py`
- `services/ai-ml/generation/prompts/retriever.py`
- `services/ai-ml/generation/prompts/examples/*.json` (8 example files)
- `services/ai-ml/generation/validators.py`
- `services/ai-ml/app/routers/generate.py`
- `services/ai-ml/api/models.py`
- `services/analysis/verification/validator.py`
- `services/analysis/verification/runner.py`

Only this read-only audit report was created. No source, provider, prompt, contract, family, candidate, manifest, benchmark, dataset, model, or production file was modified; no candidate was generated and no benchmark was run.
