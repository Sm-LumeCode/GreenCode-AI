# Phase 9 contract and registry plan v10

**Status:** Proposal only. The existing v9 sources, contracts, benchmark evidence, candidates, and labels are not changed. The addenda below describe the current v1.0 behavior first and separate it from narrower optimization preconditions that require project approval.

## 1. Versioned contract addenda proposals

The Phase 9 definitions and prose contracts are in `family_specs_v9.py:16-43` and `behavioral_contracts_v9.md:8-10`. Their builders use narrower concrete data than the prose necessarily guarantees. A v10 addendum should not silently turn builder choices into caller preconditions. For each family, preserve the v1.0 behavior domain unless the owner approves a new input restriction.

### P9_NL_001 — proposed addendum `P9_NL_001-contract-v1.1-proposal`

**Current v1.0 baseline:** `pair_route_windows(trips, windows)` visits each trip in outer input order and each window in inner input order. For each evaluated equality that is true, it appends a tuple containing the original trip and window objects. Duplicate input elements and duplicate matches produce duplicate output tuples. Inputs are not mutated. The current prose says missing `route_key` raises `KeyError`, but the source only evaluates key access when both loops have an iteration.

| Property | Proposed explicit wording for v1.1 | Optimization consequence |
|---|---|---|
| Supported route-key types | **Unresolved in current v1.0.** Python equality-compatible values are not narrowed by the prose. No type restriction is proposed as accepted until owner decision. | Hash-based indexing requires hashable keys and compatible `__hash__`/`__eq__`. An approved optimized subdomain could require exact built-in `str`; that is a real narrowing and needs approval. |
| Equality and hashability | Current operation uses `==`; it does not require hashing. Preserve Python equality behavior in the baseline. | The pattern must decline broad/unhashable keys unless it implements a fallback that has been proven equivalent. |
| `windows` repeatability/stability | Current function iterates `windows` once for each trip. It does not promise or enforce a stable sequence. A one-shot iterator therefore has its ordinary Python exhaustion behavior. | An ordered index consumes the right side once. Require a stable, re-iterable sequence only with explicit approval, or implement a transformation proven equivalent for the broader iterable domain. |
| Duplicates and order | Keep all matching pairs; trip-major then window-major; preserve references. | Index each key to an ordered list, never a single `setdefault` value or an overwriting dict. |
| Empty inputs | If `trips` is empty, return `[]` without reading any window key. If `windows` is empty, return `[]` without reading any trip key. | Eager pre-indexing or eager key extraction changes behavior; do not access either side's keys when its counterpart makes the inner equality unreachable. |
| Exceptions | Missing keys raise only when source execution reaches that subscript. For a nonempty trip/window pair, evaluation reads the trip key first, then the window key. If either side is empty, the comparison and its key reads do not occur. | Preserve lazy access and exception precedence. An index built before the first reachable comparison can change both whether and which `KeyError` occurs. |

**Approval decision:** keep the original broad equality/iteration contract and decline an indexed pattern unless a general safe implementation exists; or approve a narrower optimization subdomain (for example, exact string keys and stable list/tuple windows) in the versioned v1.1 addendum. The latter would not redefine v1.0 historical behavior.

### P9_LI_001 — proposed addendum `P9_LI_001-contract-v1.1-proposal`

**Current v1.0 baseline:** for each visited station, evaluate `" / ".join(tariff)`, then evaluate `station + suffix`, then append. The function does not evaluate `tariff` when `stations` has no items. It does not mutate either input itself. The current text promises Python `TypeError` behavior but does not specify container types.

| Property | Proposed explicit wording for v1.1 | Optimization consequence |
|---|---|---|
| Supported `stations` types | Current prose does not specify a concrete container or element type; the source accepts any iterable and whatever values support `+` with the suffix. Do not silently restrict it to strings/lists. | Custom iterators or custom `__add__` can be observable; a simple hoist is not proven safe over the current domain. |
| Supported `tariff` types | Current source calls `str.join` once per visited station; any iterable is evaluated under Python's join rules. It is not limited to a list. | A generator/one-shot iterator is observably different when consumed repeatedly. |
| One-shot tariff | In v1.0, the first reached station consumes the iterator; later joins see its exhausted state. With no stations, it is untouched. | A one-time eager hoist changes later outputs and empty-input evaluation. Do not enable a hoist for this case. |
| Empty stations | Returns `[]`; does not attempt to iterate or validate `tariff`. | Any replacement must defer join until an actual station is visited. |
| Exceptions/evaluation timing | Join errors occur for each reached station before that station's addition. A noniterable or non-string tariff element can raise `TypeError` only when a station is visited. Errors from station addition remain in station order. | An eager assignment before the loop changes the empty-stations case and timing. A lazy first-use cache may still differ if inputs have custom/stateful behavior. |
| Change during iteration | The function body does not mutate inputs. v1.0 does not exclude a custom station iterator or addition method that changes `tariff`, nor external mutation. | Hoisting assumes the joined value stays stable. A strict profile could require exact built-in string stations and a stable list/tuple of exact strings, with no concurrent or reentrant mutation; that is a narrowing requiring approval. |

**Approval decision:** either retain all v1.0 Python iteration/operator behavior and leave the family unsupported for hoisting, or explicitly approve the exact reusable-input domain for an optimized v1.1 profile. Empty station and join-error behavior must remain represented even under a narrowed profile.

### P9_RL_001 — proposed addendum `P9_RL_001-contract-v1.1-proposal`

**Current v1.0 baseline:** for each record in order, read `record["archive_code"]`, test `key in profile_table`, then read `profile_table[key]` if present, otherwise append `None`. One output is appended per record. Duplicate records are processed each time. Missing `archive_code` raises `KeyError` when reached. The prose does not state whether `profile_table` is an exact dict or a custom mapping.

| Property | Proposed explicit wording for v1.1 | Optimization consequence |
|---|---|---|
| Supported `profile_table` | Current v1.0 says “table” only; preserve whatever `__contains__`/`__getitem__` behavior the source currently invokes. | Caching changes observable behavior for custom/stateful mappings. An exact built-in dict requirement would narrow the contract and needs approval. |
| `archive_code` types | No concrete type or hashability restriction is stated. Baseline follows the mapping's membership/index behavior, including its exceptions. | A local dict cache needs hashable keys; exact strings are a possible approved subdomain, not an existing guarantee. |
| Mapping stability | The function does not mutate `profile_table`; v1.0 does not promise an immutable/stable object or rule out side effects in custom mappings. | Cache only after a stable built-in mapping/no mutation precondition is explicit and approved. |
| Missing record field | Preserve `KeyError` from `record["archive_code"]`, including record order. | Do not pre-read all records or hide an earlier error with setup work. |
| Absent key vs mapped `None` | Both currently append `None`, but a cache must internally distinguish them if later reads or mapping stability could make the distinction observable. Use a private sentinel; never use `None` as the cache-miss marker. | Preserve returned values and avoid accidental extra lookups. Under a stable exact dict, both can produce output `None`, but the cache implementation still needs an unambiguous internal state. |
| Duplicate keys/order | One output per record in original order. Duplicate archive codes remain duplicate output positions. | A cache may reuse a value, but must not deduplicate records or reorder output. |

**Approval decision:** retain the general mapping semantics and decline caching, or approve a narrow stable exact-dict/string-key v1.1 subdomain. The pilot should include mapped-`None`, absent-key, repeated-key, unique-key, and mapping-error cases.

## 2. Central pattern registry design (not implemented)

Current pattern IDs are scattered: the dataset collector's lists and category defaults are in `GreenCode_AI_Dataset/scripts/generate_candidates.py:9-15`; Demo dispatch is in `services/ai-ml/generation/providers/demo.py:699-723`; Groq prompt additions are in `services/ai-ml/generation/providers/groq.py:87-120`; and the API allowlist and semantic guards are in `services/ai-ml/app/routers/generate.py:30-31, 126-155`. There is no one authoritative registry today.

Proposed registry entry fields:

| Field | Purpose |
|---|---|
| `pattern_id`, `pattern_version`, `status` | Stable identity, revision, enabled/deprecated state. |
| `semantics`, `category_tags` | Exact transformation meaning and optional categories; category is not sufficient for routing. |
| `ast_preflight` | Versioned callable/spec for required AST shape, names/data flow, and rejection conditions. It returns a typed applicability result; it does not execute untrusted code. |
| `contract_preconditions` | Type, hashability, stability, ordering, mutation, exception, and evaluation-order obligations; links to contract addendum/version. |
| `provider_implementations` | Demo/Groq/other provider capability and implementation version, or an explicit `unavailable` reason. |
| `prompt_version` | System/template and pattern-instruction versions; complete resolved payload remains attempt evidence. |
| `verified_example_ids` | Only examples verified for this pattern and applicable semantic profile; example source/review version retained. |
| `semantic_guard` | Pattern-specific static checks and reason codes, distinct from full behavioral correctness. |
| `refusal_codes` | `NOT_APPLICABLE`, `CONTRACT_UNDERSPECIFIED`, `UNSUPPORTED_TYPE`, `UNSAFE_MUTATION`, `NO_SAFE_TRANSFORMATION`, provider refusal/failure, and malformed output. |
| `correctness_policy` | Canonical verifier adapter/spec reference, timeout and hash requirements; no provider pass substitutes for correctness. |
| `route_policy` | Caller/provider eligibility. Every caller reads the same pattern definition; no category-only fallback. |

The collector, API route, and providers should consume the same versioned registry definition. Providers may implement a declared route, but must not independently redefine its semantics. Registry lookup and AST preflight should occur before provider calls. Missing or ambiguous preconditions return an auditable refusal, not a best-guess pattern.

Prompt retrieval should filter to `verified_example_ids` for the selected pattern and contract profile. Current retrieval uses pattern/structural scoring (`services/ai-ml/generation/prompts/retriever.py:66-110`); all eight current examples are `PY-MEM-001`. Pattern version and selected example IDs should be stored with each attempt. The current API list and collector list should be derived from the registry to prevent drift, including the existing `PY-DUPLICATE-SET-001` mismatch.

## 3. Per-family controlled pilot plan

No candidate transformation below is asserted safe for the current broad v1.0 domain. The semantic decisions in Section 1 are exit gates. One candidate attempt per family maximum in the next pilot; do not count workloads or attempts as independent families.

### P9_NL_001 — ordered multi-match index

- **Proposed transformation:** Build a mapping from each eligible route key to an ordered list of original window objects; for each trip, append `(trip, window)` for every indexed window under that key. Never map one key to one window.
- **Preconditions to approve:** route keys hashable with equality/hash agreement; stable windows collection; no mutation or custom side-effect behavior that affects repeated iteration; exact preservation of missing-key behavior. If preserving v1.0 broad types is mandatory, the hash-index pattern must fall back or refuse.
- **AST preflight:** one outer loop over trips, one inner loop over windows, exact key equality, append of a pair to a local list, no `break`, no mutations/aliases of either input, and return of that list. Reject shape changes such as first-match breaks, different append target, reversed loops, or additional observable operations.
- **Required edges:** empty trips with malformed windows (must not inspect windows); nonempty trips with empty windows and malformed trip (must not inspect trip key); missing trip/window key with both nonempty and precedence; repeated trips; repeated matching windows; same key many-to-many; no matches; hash/equality edge cases allowed by approved domain; input objects retained by identity; no mutation.
- **Setup cost / benefit:** index construction is O(number of windows) plus output construction. It is likely beneficial when many trips reuse a sizeable stable windows collection and the output is not itself so large that output materialization dominates. If match density is high, both versions must produce the full output and allocation can dominate; small inputs may lose from index setup.
- **Correctness and benchmark:** use the unchanged canonical family-aware verifier with exact final contract, deterministic exception/order/identity edges, 500 seeded valid generated cases, up to 1,500 Hypothesis cases, static validator, 180-second subprocess gate and source/candidate hashes. Predeclare small/intermediate/large sizes, key cardinality, match density, duplicates and empty cases. Use the canonical collector and retain all raw observations; no label unless protocol reliability passes.

### P9_LI_001 — lazy-safe loop-invariant join

- **Proposed transformation:** Compute the tariff suffix once, but only when the first station is reached; reuse it for subsequent stations. This preserves the no-stations/no-join behavior better than eager hoisting, but remains unsafe for general one-shot or side-effectful iterables/custom operators without domain proof.
- **Preconditions to approve:** for straightforward memoization, exact or explicitly supported station strings; stable reusable tariff sequence of supported string elements; no external/reentrant mutation; equivalent join and concatenation exception behavior. If generators/one-shot iterators remain in scope, refuse this pattern unless an alternative is proven equivalent to repeated consumption.
- **AST preflight:** a local output accumulator; loop over `stations`; a single assignment whose value is literal-separator `.join(tariff)`; append of `station + suffix`; no mutation or rebinding of stations/tariff, no use of suffix that changes semantics, and return of the accumulator. The transformation must preserve deferred evaluation on zero iterations.
- **Required edges:** empty stations with noniterable tariff and non-string tariff element (must return empty without raising); one station; repeated stations; empty and multi-item tariff; one-shot iterator behavior; bad station addition; tariff mutation/reentrant behavior if included in contract; exact exception ordering.
- **Setup cost / benefit:** join cost is proportional to tariff length and is currently repeated per station. One lazy join is likely beneficial for many stations and nontrivial tariff length. Few stations or a tiny tariff may have no practical gain; any cache/sentinel setup also costs time.
- **Correctness and benchmark:** unchanged canonical verifier over the approved iterable domain, with explicit `TypeError` timing tests and property strategies for each permitted container type. 500 seeded cases, up to 1,500 Hypothesis examples, static and hash checks, bounded subprocess. Benchmark predeclared 4/100/1,000 station sizes, tariff lengths, and an approved iterable profile; canonical paired timings only.

### P9_RL_001 — local cache for repeated profile keys

- **Proposed transformation:** Under an approved stable mapping/key profile, memoize each archive-code lookup within the call using a private sentinel to distinguish uncomputed from a present `None`. Append cached values in record order; do not deduplicate records.
- **Preconditions to approve:** stable exact built-in `dict` (or another individually specified mapping), hashable supported archive codes, no mapping mutation during call, and no required per-access side effects. The current v1.0 domain is broader; if custom/stateful mappings are in scope, a cache is not presumed equivalent.
- **AST preflight:** one loop over records; key read from `record["archive_code"]`; membership test and lookup from the same `profile_table`; append exactly one result each iteration; no input or table mutation; returned list is the accumulated output. Require that cache insertion does not collapse present `None` with absent-key result.
- **Required edges:** empty records; missing `archive_code` at first/middle/last positions; absent profile; present profile mapped to `None`; duplicate keys with same result; repeated missing keys; all-unique keys; mixed hit/miss; insertion order preserved; keys with hash/equality edge cases allowed by approved domain; mapping mutation/exception if still in scope.
- **Setup cost / benefit:** local cache allocation and a cache lookup are added. Benefit is plausible when archive codes repeat often; mostly unique codes or tiny lists may regress. Benchmark hit rate, unique-key ratio and table size explicitly, without choosing outcomes in advance.
- **Correctness and benchmark:** unchanged canonical verifier with all approved mapping/key cases, 500 seeded cases and up to 1,500 Hypothesis examples, static validation and hash identity. Predeclare low/high reuse, hit/miss rates and sizes 8/200/2,000. Use canonical collector, retain all raw pairs, and keep noisy/short batches uncertain.

## 4. Risks and rollback

| Risk | Control |
|---|---|
| Contract narrowing silently changes intended caller domain | Preserve v1.0 text; version v1.1 proposal and require owner approval for each narrowed optimization profile before generation. If unanswered, mark the pattern unsupported. |
| A broad prompt generates the wrong task or changes order/duplicates/errors | Central AST/contract preflight and pattern-specific refusal. No provider call on mismatch. Require canonical verification on exact frozen hashes. |
| Different callers/providers disagree on pattern meaning | Single registry consumed by collector, API route, provider prompt selection, and guards; tests assert all surfaces expose the same enabled IDs/versions. |
| Benchmark setup cost is hidden by only large workloads | Predeclare small, middle, large plus reuse/cardinality/match dimensions; report every workload and reliability failure. |
| New implementation contaminates existing v9 evidence | Add v10 contracts/attempts/results as new files. Do not overwrite Phase 9 LTS result, raw timing, correctness, attempt, or validation records. |
| A pattern fails tests or reveals an unresolved semantic difference | Disable the pattern ID/version in the registry; retain attempt, failure, and raw evidence; do not relabel or delete. Revert only new code behind the registry route. Existing v9 source/results remain unchanged. |

## 5. Exact files expected to change in a future implementation

This is a proposed scope, not authorization to edit these files now.

### New versioned artifacts

- `GreenCode_AI_Dataset/phase_9/phase9_contract_addenda_v10.md` — approved or explicitly unresolved contract decisions for the three families.
- `GreenCode_AI_Dataset/phase_9/family_specs_v10.py` — separate family-aware specs/builders if approved domains or edge strategies differ; leave `family_specs_v9.py` intact.
- `services/ai-ml/generation/pattern_registry.py` — central registry and typed compatibility/refusal results.
- `GreenCode_AI_Dataset/phase_9/pattern_registry_plan_validation_v10.md` — registry/pilot mapping and enabled pattern versions, if the implementation needs a collection-side manifest.

### Existing files likely to need coordinated updates

- `GreenCode_AI_Dataset/scripts/generate_candidates.py` — resolve candidate routes through the registry and record typed preflight/attempt reasons instead of category-only dispatch.
- `services/ai-ml/app/routers/generate.py` — derive allowlist and applicable semantic guard from the registry.
- `services/ai-ml/generation/providers/demo.py` — deterministic AST implementation(s) for the new task-level patterns or explicit unsupported result.
- `services/ai-ml/generation/providers/groq.py` — versioned task instructions, only for registered routes; preserve refusal behavior.
- `services/ai-ml/generation/prompts/builder.py` and `services/ai-ml/generation/prompts/retriever.py` — include registry prompt version and restrict retrieval to relevant verified examples.
- `services/ai-ml/generation/prompts/system_prompt.py` — only if the shared prompt version/requirements must change; otherwise leave it untouched and version pattern instructions separately.
- `services/ai-ml/generation/validators.py` — only if a registry-defined cheap semantic guard needs a shared validator hook; full correctness stays in canonical verifier.
- `services/ai-ml/api/models.py` — only if request schema needs a typed pattern-version/reference field; do not add category-only inference as a substitute.
- `GreenCode_AI_Dataset/phase_9/phase9_runner.py`, `_verify_child.py`, and new Phase 9 tests — consume v10 specs and registry decisions while keeping canonical correctness and benchmark algorithms unchanged.

### Tests expected

- Existing `services/ai-ml/tests/test_demo_provider.py`, `test_generation.py`, and `test_prompts.py` for provider and prompt behavior.
- Existing `services/ai-ml/tests/test_validators.py` and `services/analysis/tests/test_verification.py` for guard and canonical-verifier integration boundaries.
- New registry unit tests (for example `services/ai-ml/tests/test_pattern_registry.py`) covering each preflight condition, refusal code, route consistency and version.
- New `GreenCode_AI_Dataset/phase_9/tests/test_phase9_patterns_v10.py` for contract edge outcomes and family-aware verifier adapter wiring.

The existing canonical verifier implementation, benchmark statistics implementation, Phase 8 files, v3/v4 datasets, model artifacts, production extension/UI, energy estimator, and Phase 9 v9 benchmark evidence are not part of the proposed implementation scope.

## 6. Explicit unresolved decisions

1. Whether `P9_NL_001` route keys may be narrowed to exact strings and whether `windows` may be narrowed to a stable re-iterable sequence.
2. Whether input-access exception timing (including empty-trip and empty-window cases) is part of the formal contract; the original source makes it observable.
3. Whether `P9_LI_001` permits one-shot iterators and custom station/tariff objects, and whether safe optimization may restrict both inputs to stable built-in sequences of strings.
4. Whether `P9_RL_001` requires an exact built-in dict and string keys, and whether custom/stateful mappings are in domain.
5. Whether the project approves a contract v1.1 optimization subdomain for any family. Until approved, none of the proposed cache/index/hoist routes is declared semantically safe for the entire v1.0 domain.
6. Whether a shared registry belongs under `services/ai-ml/generation/` as proposed or in a separately shared package. The current repo has no central pattern registry or demonstrated cross-service packaging convention for one.

Only this plan report is created. No code, v9 family source/contract, candidate, manifest, benchmark evidence, dataset, model, production/UI/energy file was changed; no candidate was generated and no benchmark or training was run.
