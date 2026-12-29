# Phase 10 family split policy v10

## Frozen cohort

- Registry/cohort: `phase10_collection_001`, registry version `v10`.
- Freeze timestamp: `2026-12-29T08:56:00+05:30`.
- Family split seed: `phase10-family-split-2026-12-29-v1`.
- Manifest: `split_manifest_v10.csv`.
- SHA-256 of the exact UTF-8/LF manifest bytes: `2a346c703322ce50a5e310c94263478caa7a811fb9874af029f2c5765425dc9b`.
- Family counts: train 24, validation 12, external_test 12.

The manifest is frozen before candidate generation, correctness results, or benchmark outcomes. A family is the atomic split unit. Every future candidate, workload size, provider attempt, verification result, and benchmark row for one family inherits that family assignment.

## Assignment method

There are four categories and three planned primary candidate sources. Within each of the 12 category-by-source strata, compute SHA-256 over the UTF-8 bytes of `phase10-family-split-2026-12-29-v1|` followed by the exact `family_id`. Sort the four families in that stratum by the resulting hexadecimal digest, ascending. Assign rank 1–2 to `train`, rank 3 to `validation`, and rank 4 to `external_test`. The IDs, category/source strata, seed, and algorithm were fixed without labels, candidate outputs, correctness results, or expected performance.

This prospective stratified allocation yields 6/3/3 families per category across train/validation/external_test and 8/4/4 per planned source. No boundary was tuned after outcomes. The exact assignments are in the CSV and its byte hash above. Reproducibility means recomputing each family digest and rank, then hashing the unchanged manifest bytes.

## Development and external-test protection

Train and validation are development splits. Use train for fitting and validation for model/feature/calibration decisions. Do not move families between them. The 12 external_test families are designated as a later, untouched cohort. Do not generate candidates, verify candidates, benchmark, inspect outcomes, or use these rows for feature selection, threshold setting, calibration, or model choice until the development process and its artifacts are frozen. Collect the external cohort later under the already-frozen IDs and protocol; preserve the reservation and cohort timestamps. If external evidence informs a change, it ceases to be external and a new later cohort must be reserved.

The precollection manifest reserves family IDs and splits now; it does not claim that external measurements already exist. Do not start external-family collection during development collection. If an identity/definition correction is necessary before collection, issue a new registry and manifest version with a written reason and a new hash. Never edit or reassign this frozen version based on outcomes.

## Independence and leakage controls

`family_id` identifies one original semantic function task. Near-duplicate, renamed, or copied tasks must be linked to an existing family and inherit its split, not registered as independent. Workload sizes, candidate source variants, candidate IDs, prompts, and repeated benchmark experiments are observations within a family. No family may occur in multiple splits. The planned candidate source is a design/provenance field, not an outcome; it cannot be changed silently after generation. Provider unavailability or refusal is recorded without switching to another source under the same family record.

## Labels and evidence

The split policy does not determine outcomes. Correctness failures and execution failures remain separate eligibility/failure states, not performance regressions. Reliable measured workload observations use the approved v4 methodology and retain raw paired timings, 95% paired-bootstrap intervals, the approved 1.05/0.95 decision band, reliability details, and provenance. Unreliable or interval-ambiguous observations remain `UNCERTAIN` with their reason and raw evidence. No energy estimate is a ground-truth label.
