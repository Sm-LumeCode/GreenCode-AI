# Family-Level Split Policy v4

## Existing family assignments

`family_registry_v4.csv` contains one row for each of the 87 function families in the 258-row Phase 7 reliable dataset. The current assignment is copied from `ml_models/phase7_v3/split_assignments.csv` by exact `experiment_id` match. All candidate variants and workload sizes with the same `function_id` inherit that existing family assignment.

Existing Phase 7 assignments are immutable in v4: 49 train families, 21 validation families, and 17 test families. The corresponding row counts are 153, 52, and 53. No family appears in more than one split. Do not overwrite the Phase 7 split file or retrospectively move a family to improve a metric.

## Future-family assignment

Assign new family IDs before candidate outcomes or benchmark labels are available. Publish the family ID, collection cohort, and assigned split in the registry before running benchmarks. Never use improved, uncertain, regressed, timing, correctness outcome, or model prediction to choose a split.

Use the following order:

1. **External cohort reservation.** Designate the later cohort, generator version, or time window for external testing in advance. Every family in that designated cohort is assigned `external_test`, and remains unavailable for model fitting, feature selection, threshold setting, or calibration. Keep all workload sizes and candidate variants from a family together. The external cohort should be genuinely later or otherwise independent of development collection.
2. **Development families.** For families outside the reserved cohort, calculate SHA-256 over the UTF-8 bytes of `greencode-ai-family-registry-v4|` followed by the exact canonical `function_id` string. Interpret the first 8 hexadecimal digits as an unsigned integer and divide by `0xffffffff` to obtain a value in [0, 1]. Assign values below 0.70 to `train`, values from 0.70 up to but not including 0.85 to `validation`, and values from 0.85 through 1.0 to `test`.
3. **Freeze before labels.** Save the assignment and registry version before measurement outcomes are collected. If the split manifest needs correction for an identity or protocol error, record the reason and create a new registry version. Never silently reassign based on labels.

The hash policy gives a reproducible approximate 70/15/15 family split among non-reserved development families. It does not replace the separately reserved external cohort. Because stable hashing can produce small-sample imbalance, report actual counts and category/source coverage before fitting. Do not tune hash boundaries after observing labels.

## Grouping and deduplication

The canonical grouping key is `function_id` for an independent original function family. Normalize and freeze the ID before registration. If a new ID is a renamed, copied, or near-duplicate version of an existing function, link it to the existing family and keep it in the same split. Candidate source, candidate ID, input size, workload description, and experiment ID are observation-level identifiers, not independent-family keys.

When one family includes multiple categories or candidate sources, preserve all values in the single registry row and retain all observations under one split. Report that family once in family counts. Never split candidates or workloads from a family across train, validation, internal test, or external test.

## Coverage and external evaluation

Before training, publish counts by family, category, candidate source, provenance, cohort, and split. Flag unsupported slices rather than merging their results into a broad readiness claim. Current weak coverage includes one demo-source family, no loop-invariant regression families, one nested-loop regression family, and only one regressed observation in the existing Phase 7 test split.

Use the later-cohort `external_test` only once for the final evaluation after model, features, calibration, and thresholds are frozen. If it is used to make changes, it becomes development data and a new later external cohort must be reserved. The existing Phase 7 test remains its historical test set and is not relabeled as a later-cohort external test.
