# Phase 10 precollection validation

**Result:** the 48-family registry and family-level split manifest are internally consistent and frozen before candidate generation or benchmark outcomes. Validation covered only identity, category/source values, assignment integrity, hash reproducibility, and outcome-independent split construction. No candidate generation, correctness verification, benchmarking, broad test suite, or model work was performed.

## Checks and results

| Check | Result |
|---|---|
| Registry family rows / unique IDs | 48 / 48 |
| Split manifest rows / unique family IDs | 48 / 48 |
| Registry IDs equal manifest IDs | Pass |
| Overlap with inventoried Phase 1–9 family IDs | None; 144 distinct prior IDs were collected from base metadata, Phase 8 prior inventory and metadata, Phase 9 definitions/specs, and the v4 family registry |
| Valid categories | Pass: 12 each in `list_to_set`, `nested_loops`, `loop_invariant`, `repeated_lookup` |
| Valid planned source values | Pass: `greencode_demo`, `greencode_llm`, `handwritten_reference` |
| Family split counts | Train 24; validation 12; external_test 12 |
| Category balance by split | Each category: train 6; validation 3; external_test 3 |
| Planned source balance by split | Each source: train 8; validation 4; external_test 4 |
| Registry/manifest category and source agreement | Pass for every family |
| Each family assigned exactly once; no cross-split family | Pass |
| Assignment method recomputation | Pass: SHA-256 rank within each category/source stratum gives 2 train, 1 validation, 1 external_test |
| Exact manifest-byte SHA-256 | `2a346c703322ce50a5e310c94263478caa7a811fb9874af029f2c5765425dc9b` |
| Hash in `collection_targets_v10.json` matches recomputation | Pass |
| Candidate/outcome fields used for assignment | None; the manifest contains only frozen identity, category, planned source, split, method, seed, timestamp, and outcome-independent marker |
| External-test reservation | Pass; 12 family IDs are assigned `external_test` and marked reserved for later collection |

The registry includes a `split_frozen_before_outcomes` boolean, which describes policy timing; it is not a candidate, correctness, benchmark, or performance outcome field. Assignment uses only the frozen family ID, category/source stratum, and recorded seed. There are no candidate IDs, candidate results, expected labels, timing values, or performance estimates in the registry or manifest.

## Freeze evidence

- Freeze timestamp: `2026-12-29T08:56:00+05:30`.
- Seed: `phase10-family-split-2026-12-29-v1`.
- Assignment: per category and planned source, sort families by SHA-256 of `seed|family_id`; ranks 1–2 train, 3 validation, 4 external_test.
- Exact manifest file: `split_manifest_v10.csv`.
- Exact manifest hash: `2a346c703322ce50a5e310c94263478caa7a811fb9874af029f2c5765425dc9b` (SHA-256 over file bytes, UTF-8 with LF line endings).

## Remaining planning gaps

- The 48 family proposals are not implemented functions. Their contracts and final source-level/near-duplicate review must be completed before implementation; any discovered duplicate must not be counted as an independent family and requires a new pre-outcome registry/split version.
- Demo/LLM task compatibility and provider availability are not established by registry counts. The canonical preflight must decide applicability, and provider refusal, unavailability, no-change, or generation failure must remain recorded without source substitution.
- The external_test families must remain untouched throughout development and be collected only after development decisions are frozen. The reservation is prospective, not evidence that external results exist.
- Collection targets of 27 additional reliable negative-class families and 14 additional confirmed regression families remain planning objectives. The registry cannot guarantee either outcome.

## Files in this cohort package

- `phase10_collection_plan.md`
- `family_registry_v10.csv`
- `split_manifest_v10.csv`
- `split_policy_v10.md`
- `collection_targets_v10.json`
- `phase10_precollection_validation.md`
