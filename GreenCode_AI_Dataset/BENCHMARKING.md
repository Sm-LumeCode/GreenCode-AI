# Benchmark collection (pilot)

Status: pilot only (LTS_004, NL_001, LI_001, LI_009, RL_001, plus NL_003 as a negative test). No ML training.
Current results: benchmark_results/run_002/. The files directly in benchmark_results/ are the first pilot,
whose candidates were later rejected: do not use those rows as valid optimizations.

## Run
    pip install hypothesis   (plus the repository's dependencies)
    python scripts/collect_dataset.py --repo PATH --run NAME --stage verify
    then the same with --stage benchmark, control, summary
Each run has its own folder under benchmark_results/. A finished stage is never overwritten.

## Candidate sources
- greencode_demo: unmodified DemoProvider output, called directly for six patterns (not through the extension's detector).
- handwritten_reference: written by hand (by the Claude assistant), stored in reference_candidates/.
- greencode_llm: reserved; not run.
- no_candidate: the demo provider produced no change.
Report greencode_demo and handwritten_reference separately.

## Correctness (strict, from run_002)
Every input the original handles is in scope; documented types do not narrow it.
CORRECTNESS_FAILED: any difference in return value or type, exception type, argument state, iterator
consumption, callback calls or output. NEEDS_REVIEW: only an exception message differs.
Tests: hand-picked edge cases, seeded random cases and Hypothesis property tests (up to 1500 examples),
one subprocess per candidate, 120 s timeout. Failures are kept in failing_cases.jsonl.
Not covered: custom classes with side-effecting special methods, memory exhaustion, concurrency.
Passing is evidence, not proof.

## Timing
time.perf_counter_ns, garbage collector disabled. Calls are batched until the faster implementation
takes at least 5 ms (capped at 100000 calls); the same batch size is used for both. Loop overhead is
included, which pulls speedups for very short calls toward 1. 3 warm-up pairs, 20 measured pairs,
balanced random order. All observations are in raw_timings.jsonl.

## Statistics
speedup = median original / median candidate. Confidence interval: 95% percentile bootstrap
(10000 resamples) of the median paired ratio (median_paired_speedup).
IMPROVED: lower bound > 1.05. REGRESSED: upper bound < 0.95. Otherwise INCONCLUSIVE.
Also INCONCLUSIVE if either IQR/median > 0.30. The thresholds are chosen conventions.
aa_control/ benchmarks each original against itself to look for false positives.

## Limits
Each experiment is one process on one machine, so intervals do not capture variation between
sessions or machines. Energy was neither measured nor estimated.
For comparisons prefer median_paired_speedup: the ratio of medians can be distorted by a noisy spell.
