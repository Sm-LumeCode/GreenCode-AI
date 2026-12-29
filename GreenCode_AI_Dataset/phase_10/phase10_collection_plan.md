# Phase 10 collection plan

## Purpose and cohort size

Phase 10 freezes a plan for 48 new independent function families: 12 in each of `loop_invariant`, `nested_loops`, `repeated_lookup`, and `list_to_set`. It is sized as a serious collection attempt against the v4 planning goals of at least 27 additional reliable negative-class families and at least 14 additional independently confirmed regression families. Those outcomes cannot be promised by design. No family is assigned an expected label, and reaching the goals depends on actual correctness-passed, reliable paired measurements.

The v4 plan counts one family once even when it has multiple sizes, candidates, or sources. Phase 9 v10 contributes one confirmed-regression family toward planning progress only; it has not been promoted into v4. The remaining programme planning targets are 26 additional negative-class families and at least 13 additional confirmed-regression families. Phase 10's 48 planned families are collection opportunities, not 48 guaranteed labels.

## Category rationale and semantic independence

The family registry gives each proposed task a unique name and domain-specific semantic description. Definitions must be implemented as genuinely distinct original functions; reuse of old source or a renamed old task is prohibited. Final duplicate review against all prior definitions remains a collection-entry gate before implementation.

- **loop_invariant (12):** batch tasks cover repeated parsing, normalization, rendering, encoding, schema, conversion, and policy setup. This category is prioritized because v4 had no confirmed loop-invariant regression families and Phase 9's candidate did not pass correctness. Include both obvious and potentially inapplicable hoisting opportunities; preservation of laziness, exception timing, and mutable inputs must be explicit in each contract.
- **nested_loops (12):** distinct pairwise schedule, reservation, geometry, batch, and reconciliation tasks address the sparse regression evidence without repeating Phase 9's route/window join. Preserve pair ordering, duplicates, tie behavior, and exact boundary semantics.
- **repeated_lookup (12):** nested profile/configuration/metadata resolution tasks continue coverage because this category accounted for 11 of the 14 historical regression families. This is balanced with other categories rather than treated as representative of them.
- **list_to_set (12):** membership-oriented filters cover new operational domains and test break-even behavior when set construction costs may outweigh lookups, especially at small input sizes. A successful candidate or speedup is not assumed.

These are task proposals only. Implementation must define types, mutation, ordering, exceptions, evaluation timing, duplicate handling, and edge cases before candidate generation. If a task cannot be specified or does not fit an available registered transformation, record refusal/inapplicability; do not weaken contracts to force generation.

## Independence and source design

The independent unit is a frozen `family_id` for one original semantic task. A renamed, copied, or near-duplicate function is not independent. All workload sizes, variants, candidate attempts, and benchmark rows remain in that family and split.

The plan assigns 16 family slots per source label: `greencode_demo`, `greencode_llm`, and `handwritten_reference`. Every category has four slots per source. The `greencode_llm` source uses a configured canonical provider route (Groq or Ollama, subject to the repository's canonical provider configuration and availability). The inventory of provider modules does not guarantee credentials, endpoint availability, or task-compatible patterns. A source failure is retained with its cause; no silent substitution or repeated retries to obtain a desired result. Demo preflight may refuse tasks outside registered semantic support. Handwritten references remain source-labelled and are not treated as model-generated variants.

## Frozen split and collection order

The family-level manifest was frozen before any Phase 10 candidate, correctness, or benchmark outcome. It uses deterministic SHA-256 ranking within each category-by-planned-source stratum, with 2 train, 1 validation, and 1 external_test family per four-family stratum. Exact split counts are 24 train, 12 validation, and 12 external_test. See `split_policy_v10.md` and the manifest hash in `split_manifest_v10.csv` documentation.

Develop only on train and validation. External-test families are reserved for a genuinely later collection window and remain untouched: no candidate generation, correctness run, benchmark, or outcome inspection until development choices are frozen. A future collection operator must check the manifest hash before work and keep each family wholly inside its preassigned split. If a registry identity changes, issue a new version and document the reason before outcomes exist.

## Correctness and benchmark evidence

Correctness is a separate mandatory gate. Canonical verification failures, provider execution failures, and candidates that are missing or refused receive no performance label. They must never be converted into ordinary `REGRESSED` examples. Only the unchanged canonical verifier can clear a candidate for measurement, with its applicable deterministic, seeded, property-based, exception, ordering, mutation, and subprocess checks preserved.

For eligible candidates, use the current approved paired benchmark method and retain every raw paired timing, warmup, order, batch count/duration, seed, environment, source/candidate/contract hashes, workload dimensions, interval and reliability result. Apply the approved 95% paired bootstrap and 1.05/0.95 band. Preserve reliability failures as `UNCERTAIN` with reasons and raw data; do not drop inconvenient rows. Do not treat workload rows as independent families. Energy estimates are not performance or energy ground truth.

Workload sizes should be realistic and prespecified per task at small, intermediate, and large scales where relevant. Include setup/preprocessing break-even conditions. Do not alter sizes after seeing measured outcomes. Preserve crossover behavior by keeping per-size observations rather than averaging them away.

## Collection targets and accounting

`collection_targets_v10.json` records the planning objectives and current programme progress. A family contributes to the negative-class goal only when it has at least one correctness-passed, reliable `REGRESSED` or `UNCERTAIN` workload. A family contributes to the confirmed-regression goal only when it has at least one correctness-passed, reliable observation whose interval clears the regression boundary. Count each family once in each applicable tally. Noisy, failed-correctness, execution-failed, or absent-candidate cases do not count as confirmed regression evidence. There is no outcome quota by category or source, and no manufacturing or relabeling to fill a target.

## Known planning gaps

- Provider/task compatibility and provider availability are not proven by this plan; preflight and recorded refusal are required.
- The assigned family count cannot guarantee 27 additional negative families or 14 additional regression families.
- A balanced planned source roster is not evidence of balanced completed candidate or benchmark evidence.
- The reserved external cohort is not a present test result; it must remain unopened until development is frozen.
- A planned task description is not yet a behavioral contract or duplicate-proof implementation. Complete that review before implementing each original function.
- Phase 9 v10 evidence remains outside v4 and is not merged here.
