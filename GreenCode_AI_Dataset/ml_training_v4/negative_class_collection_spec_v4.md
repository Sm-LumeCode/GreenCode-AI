# Negative-Class Collection Specification v4

**Purpose:** Collect additional independent families to improve adverse-outcome coverage. Targets below are collection goals, not fabricated labels, expected outcomes, or guarantees.

## Family targets

- Collect at least 27 additional independent function families that yield reliable negative-class outcomes, where negative class for planning means a family with at least one confirmed `REGRESSED` or `UNCERTAIN` performance observation.
- Within that collection, seek at least 14 independent families with at least one confirmed `REGRESSED` observation under `label_contract_v4.md`.
- Count each canonical function family once. Multiple candidates, sources, or workload sizes from a family improve within-family coverage but do not add independent families.
- A family counts toward the negative target only after correctness passes and the measurement meets the reliability requirements. Noisy or correctness-failed observations do not count as confirmed regressions.
- These are planning targets. Do not alter a label or choose a family after observing its outcome to make a quota appear met. Report achieved counts, including shortfalls, as collected.

## Category coverage

Cover all four current categories: `list_to_set`, `nested_loops`, `loop_invariant`, and `repeated_lookup`. Current regression families are concentrated in repeated lookup, with 11 of 14 regression families represented there. Continue collecting repeated-lookup cases while deliberately seeking reliable negative examples in the other categories. The existing zero regression count for loop invariant and single regression family for nested loops identify sparse risk evidence, not proof of safety.

Before collection, publish the intended family list and category. Do not stop collecting a category simply because an early observation improved. Preserve category definitions and document any new category in a revised collection plan.

## Candidate-source coverage

Preserve the exact source label for every candidate, including `handwritten_reference`, `greencode_llm`, and `greencode_demo` where applicable. Current source coverage is 83 families for handwritten references, 23 for LLM candidates, and one demo family. Demo-specific generalization is unsupported. Include more than one source where the experiment design permits, and report family-level source coverage and results separately. Multiple sources attached to one family still count as one family.

Do not use candidate source as a substitute for a performance label or as evidence that a candidate must regress. Preserve provenance, candidate generator/version, prompt or recipe identifier where applicable, and candidate ID.

## Workload-size coverage

- Record every workload dimension, unit, and description. Do not collapse multidimensional workload specifications to a sum or maximum.
- Where a transformation may cross a break-even point, include small, intermediate, and large realistic workloads. Existing benchmark examples commonly use sizes such as 10, 200, and 2000, but these values are not universal requirements. Select sizes from the function's real workload domain and document the rationale before measuring.
- Keep all sizes and candidate variants for a function in the same family split. Treat a size-specific result as an observation within that family, not a new independent family.
- Preserve per-size paired measurements and intervals. Do not average away a real workload crossover.

## Correctness evidence

Correctness is mandatory and separate from performance. For each candidate, retain the verification status, test suite/version, deterministic edge-case coverage, property-based or randomized test configuration, random seeds, and a reference to logs or results. The full-run methodology documents 500 seeded random cases, up to 1500 Hypothesis examples, and deterministic edge cases per candidate. Carry forward the applicable project verification standard and version any change. Failed, unreviewed, or execution-failed candidates receive no performance outcome.

## Benchmark reliability

Use the existing timing method where applicable: `time.perf_counter_ns`, garbage collection disabled during timing, 3 warm-up pairs, 20 balanced-random measured pairs, at least 5 ms measured batch duration, and no more than 100,000 calls in a batch. Retain the actual counts and durations rather than asserting that a run met them without evidence.

For continuity with v3, retain only directionally adjudicated observations when maximum relative IQR is at most 0.30 and minimum measured batch duration is at least 5 ms. These limits are quality filters inherited from v3. If a benchmark fails either filter, mark the performance outcome `UNCERTAIN` with its quality reason and remeasure. Do not use a noisy result as a confirmed regression.

For every run retain original and candidate paired times, medians, means, dispersion, paired speedup, interval lower/upper bounds, interval method, confidence level, repetitions, warmups, batch calls, environment, harness version, and timestamp. Current historical files have interval columns but do not document the interval calculation in the reviewed methodology. Document that method before accepting new labels.

## Regression adjudication

1. Verify candidate correctness first. A failed correctness gate ends performance adjudication for that candidate.
2. Run the paired benchmark with the approved, versioned protocol and preserve raw paired measurements.
3. Check reliability limits. If noisy, short-batched, or otherwise invalid, assign `UNCERTAIN` with reason and remeasure. Never label such a record `REGRESSED` based on its point estimate alone.
4. Apply the frozen interval rule in `label_contract_v4.md`. A confirmed regression requires the entire paired speedup interval below 1.0, unless a future contract revision establishes a practical boundary. An interval that touches/crosses the boundary is `UNCERTAIN`.
5. For surprising regressions or disagreements across repeated runs, independently verify experiment identity, baseline/candidate pairing, workload, environment, and measurement logs. Repeat under the approved protocol and record both runs. Do not discard a valid adverse result because a rerun is favorable. If evidence conflicts and the protocol does not resolve it, keep the outcome `UNCERTAIN` and record adjudication notes.
6. A reviewer who did not generate the candidate checks the evidence and approves the final status. Preserve reviewer, date, rule version, and any override rationale.

Energy remains separate. No estimated energy value can establish performance or energy benefit. Any energy outcome requires directly measured energy and a separately versioned protocol.
