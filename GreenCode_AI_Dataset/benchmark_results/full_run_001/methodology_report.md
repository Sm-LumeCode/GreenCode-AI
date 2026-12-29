# GreenCode AI — Full Benchmark Methodology & Summary (full_run_001)

- **Scope:** 40 original functions (all)
- **Python:** 3.14.10 | **OS:** Windows-11-10.0.26300-SP0 | **CPU:** Intel64 Family 6 Model 170 Stepping 4, GenuineIntel
- **Correctness:** 500 seeded random cases + up to 1500 Hypothesis property examples + deterministic edge cases per candidate
- **Timing:** `time.perf_counter_ns`, GC disabled, 3 warm-up pairs, 20 balanced-random measured pairs, batched >= 5 ms (max 100,000 calls)
- **Energy:** unavailable: neither measured nor estimated

## Summary Counts
- Manifest entries: 125
- Correctness passed: 47
- Correctness failed: 31
- Needs review: 1
- Benchmark experiments (passed candidates): 141
- Median paired speedup: 1.9408x
