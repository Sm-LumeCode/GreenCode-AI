# Label Contract v4

**Status:** Proposed contract for future measurements. It does not rewrite Phase 7 labels.

## Scope and separation of gates

This contract assigns a performance outcome only after the candidate has passed correctness verification. Correctness is a separate mandatory eligibility gate. A correctness failure, execution failure, missing candidate, or unresolved correctness review receives no performance label and must not be counted as IMPROVED, UNCERTAIN, or REGRESSED training data for performance.

Performance outcomes are based on paired measured execution of the original and candidate on the same workload and benchmark environment. Use the paired speedup ratio already present in the benchmark schema, with `speedup > 1` meaning the candidate is faster. Retain raw paired measurements, the median paired speedup, interval bounds, workload description, warmups, repetition count, batch duration, and variability statistics. Do not use estimated energy in a runtime or energy label. Energy can be labeled only from direct measurement under a separately documented energy protocol.

## Outcomes

### IMPROVED

Assign `IMPROVED` when correctness passed, the benchmark meets the reliability requirements below, and the lower bound of the paired speedup confidence interval is greater than 1.0. A ratio of 1.0 is equal measured runtime. This identifies evidence of faster execution. It does not by itself establish that the gain is large enough to matter in a particular product context.

### REGRESSED

Assign `REGRESSED` only when correctness passed, the benchmark meets the reliability requirements, and the upper bound of the paired speedup confidence interval is less than 1.0. The whole interval must support slower candidate execution. A point estimate below 1.0 without an interval that excludes 1.0 is not a confirmed regression.

### UNCERTAIN

Assign `UNCERTAIN` when the reliable paired interval includes or touches 1.0, when the interval crosses a project-defined practical-effect boundary, or when available evidence cannot establish a stable direction. An observation that fails repeatability or benchmark-quality requirements is marked `UNCERTAIN` with a reason such as `NOISY`, `INSUFFICIENT_BATCH_DURATION`, or `INSUFFICIENT_REPETITIONS`. Do not call a noisy observation a confirmed regression.

`UNCERTAIN` includes the legacy `INCONCLUSIVE` concept. Keep noise and neutral/overlapping-interval reasons separately in metadata so they can be analyzed distinctly even though the performance outcome is one of the three required values.

## Practical-effect threshold

The only numerical boundary established by the current benchmark semantics is speedup 1.0, which represents no runtime difference. The repository does not document a minimum practically worthwhile percentage speedup or slowdown. Therefore, v4 does not invent one.

Before using labels for a production decision, the project owner must decide whether a minimum practical effect `delta` is required and set it from product requirements. If adopted, define the beneficial boundary as `1 + delta` and harmful boundary as `1 - delta`, on the speedup ratio scale, and label intervals that do not clear the relevant boundary `UNCERTAIN`. Record the decision, rationale, units, and effective date in a new contract revision. Until then, the interval relative to 1.0 gives a direction-of-effect label, while practical importance remains unresolved.

## Reliability requirements derived from existing practice

- The v3 builder retained rows only when correctness passed, maximum relative IQR was at most 0.30, and minimum measured batch duration was at least 5 ms. These are existing dataset-quality filters, not practical-effect thresholds. Keep these values for continuity unless a separately versioned benchmark-method decision changes them.
- The full-run methodology documents `time.perf_counter_ns`, garbage collection disabled during timing, 3 warm-up pairs, 20 balanced-random measured pairs, and a measured batch of at least 5 ms with a maximum of 100,000 calls. New data should preserve this protocol or version and justify any change. Verify the applicable protocol for each collection cohort.
- A noisy record is not promoted to a direction label merely because its median ratio is below or above 1.0. Remeasure using the approved protocol. If it remains unresolved or quality limits are not met, retain it as `UNCERTAIN` with the reason and measurements.
- Preserve confidence interval lower and upper bounds and identify the interval method and confidence level. Current benchmark CSV schemas include interval bounds, but the v3 consolidated training CSV omits them and the reviewed methodology does not define the interval construction or confidence level. These details must be documented before v4 labels are finalized.

## Label fields and audit trail

For each candidate/workload observation, store at minimum:

- `performance_outcome`: `IMPROVED`, `UNCERTAIN`, or `REGRESSED`.
- `outcome_reason`: interval direction, practical-boundary result, noisy result, short batch, or other documented cause.
- `correctness_status` and correctness evidence reference, stored separately from performance outcome.
- Original and candidate paired timing measurements, median paired speedup, interval lower/upper bounds, interval method and confidence level, warmup and measured-pair counts, batch calls and measured duration, original/candidate IQR and relative IQR.
- Family ID, candidate ID, category, source, cohort, workload dimensions and description, environment, benchmark harness version, and timestamps.
- Energy status and directly measured energy fields only when a separate energy protocol produced real measurements. Estimated energy is never ground truth.

## Relationship to Phase 7

Phase 7's `benchmark_status` has `IMPROVED`, `INCONCLUSIVE`, and `REGRESSED` values, but `ml_training_v3/consolidated_training_v3.csv` does not retain confidence interval bounds or the interval method. The existing label definition maps reliable `INCONCLUSIVE` and `REGRESSED` rows to the same classification value 0. Registry v4 preserves those legacy outcomes and split assignments. It does not claim to re-adjudicate the historical rows under this contract.
