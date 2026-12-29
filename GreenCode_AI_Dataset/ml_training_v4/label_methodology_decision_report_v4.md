# Label Methodology Decision Report v4

**Purpose** Read-only evidence review for the two open v4 label-method decisions.  
**Scope** Benchmark pairing, uncertainty intervals, noise controls, practical-effect margin, and label rules.  
**Disposition** Recommendation only. No label or historical observation is changed by this report.

## Executive recommendation

1. **Confidence interval:** retain the benchmark collector's current two-sided **95% paired percentile bootstrap interval**, with **10,000 resamples** of the 20 matched original/candidate timing pairs for a single workload. This is the method implemented in `GreenCode_AI_Dataset/scripts/run_benchmarks.py`, and independent recomputation from saved raw timing data reproduced every stored interval for the initial full-run, Phase 4, Phase 6, and both A/A cohorts.
2. **Resampling unit:** for a single candidate at a single workload, resample the **matched timing pair**. For population claims across workloads and families, use a **family-cluster bootstrap** so all workloads and candidates of a family travel together. Do not treat repetitions or workload rows as independent families.
3. **Practical margin:** the repository does configure **1.05 speedup for improvement and 0.95 for regression**. The A/A controls show that this interval band prevented direction calls on the available identical-code controls. It is supportable as a provisional measurement guard band. It does not establish that a 5% runtime effect is valuable enough to count as practically meaningful for the product. That interpretation requires project approval.
4. **Label framework:** after correctness passes, use `IMPROVED` only if a reliable 95% interval is wholly above 1.05, and `REGRESSED` only if it is wholly below 0.95. Use `UNCERTAIN` for intervals that do not clear either margin, for noisy or inadequate measurements, and for unresolved repeat measurements. Record statistical direction separately when the interval excludes 1.0 but does not clear the practical margin. Correctness, execution, and benchmark-quality failures remain separate eligibility or quality states, never ordinary performance regressions.

This report corrects one statement in the existing v4 contract draft. The project does document the ±5% decision margins in benchmark code and A/A metadata. The unresolved question is whether the configured measurement margin is approved as a **practical product threshold**.

## A. Findings supported by code and data

### Paired speedup and interval implementation

`GreenCode_AI_Dataset/scripts/run_benchmarks.py` records each measured pair with an experiment ID, pair index, implementation, execution order, batch-call count, and elapsed nanoseconds. For each workload it divides each implementation's elapsed time by its common batch-call count, orders the 20 measurements by pair index, and forms 20 pairwise ratios:

`r_i = original_time_i / candidate_time_i`

Because original and candidate use the same batch-call count in a pair, that count cancels in the ratio. The exported `median_paired_speedup` is the median of those 20 ratios. Values above 1 indicate a faster candidate. The exported `speedup` is a different statistic, the median original per-call time divided by the median candidate per-call time. `runtime_improvement_pct` is computed from the two medians. These values need not match, and the stored data confirms that they often differ.

The collector creates 20 measured pairs, with 10 pairs starting original-first and 10 candidate-first in a seeded shuffled order. It also records 3 warm-up pairs. The two implementations use the same workload input. The elapsed time covers batched function calls. A batch is doubled until the slower implementation's calibration batch reaches 5 ms or the maximum batch size of 100,000 is reached.

For the confidence interval, the code samples 20 ratios with replacement 10,000 times, takes the median ratio for each resample, sorts those medians, and selects order statistics at the 2.5% and 97.5% tails. The seed is the workload seed recorded in each result row. This is a two-sided 95% percentile bootstrap interval for the median paired speedup. The method does not resample original and candidate timing arrays independently.

The classification rule in this collector is explicit:

- If either original or candidate relative IQR exceeds 0.30, mark the measurement `INCONCLUSIVE` with a noise reason.
- Otherwise, mark `IMPROVED` if the interval lower bound is above 1.05.
- Otherwise, mark `REGRESSED` if the interval upper bound is below 0.95.
- Otherwise, mark `INCONCLUSIVE`.

The ±5% values are therefore existing operational classification margins, rather than a threshold newly inferred for this report.

### Raw-data availability and interval verification

The JSONL files contain the measured timing observations, including the pair index, order, implementation, batch calls, and elapsed nanoseconds. The following files have raw observations for the listed initial cohorts:

| Cohort | CSV rows | Measured experiment IDs with raw observations | Raw pair observations |
|---|---:|---:|---:|
| full_run_001 | 219 total, 141 timed | 141 | 20 pairs per timed experiment |
| Phase 4 new-family benchmarks | 147 total, 146 timed | 146 | 20 pairs per timed experiment |
| Phase 6 new-family benchmarks | 153 | 153 | 20 pairs per experiment |
| Windows A/A | 36 | 36 | 20 pairs per experiment |
| Linux A/A under run_002 | 15 | 15 | 20 pairs per experiment |

The remaining full_run_001 rows are correctness, generation, or execution outcomes and have no timing interval to reproduce. The one Phase 4 new-family CSV row without raw timings is an execution failure.

I reimplemented the collector's percentile resampling read-only using each row's recorded seed. The recomputed lower and upper bounds matched all exported bounds to floating-point precision for all 141 full_run_001 timed experiments, 146 Phase 4 new-family experiments, 153 Phase 6 new-family experiments, 36 Windows A/A controls, and 15 Linux A/A controls. The status decisions also agreed with the configured 1.05/0.95 margins wherever a reliable timed status was applicable.

Raw per-pair JSONL is **not present for the Phase 4 remeasurements or Phase 6 remeasurements**. Their CSVs retain summary statistics and interval bounds, but those intervals cannot be independently recomputed from the saved files inspected. The Phase 4 and Phase 6 initial new-family raw files contain the initial-family experiment IDs, not those remeasurement records.

### A/A control evidence

The Windows control has 36 workload rows from 12 families. The Linux control has 15 rows from 5 families. Three family IDs occur in both controls, giving **14 unique families** across the two environments. Every A/A row is labeled `INCONCLUSIVE`.

Across the 51 workload rows, 13 median paired speedup point estimates are outside the 0.95–1.05 band. Ten of the 14 families have at least one workload point estimate outside that band. However, **zero of the 51 saved 95% intervals lies wholly above 1.05 or wholly below 0.95**. Two intervals exclude 1.0, but neither clears the ±5% band. One is explicitly flagged for relative-IQR noise. This supports the band as a guard against calling an observed difference on these controls.

The A/A sample is small and clustered. With zero practical-band calls among 14 independent families, a simple one-sided 95% exact upper bound on the family false-call probability is still about 19%. The controls cannot establish a false-call rate below 5%, much less establish the product value of a 5% gain. The Linux controls also use Python 3.12.3 on Linux while the Windows controls use Python 3.14.0, so they are not pooled as an environment-matched validation sample.

The A/A metadata documents 10,000 bootstrap resamples, 95% confidence, and 1.05/0.95 decision margins. It does not itself specify the bootstrap variant, but the paired control raw data is reproducible using the checked-in collector method. The run_002 A/A directory has no separate A/A metadata file. Its parent `experiment_metadata.json`, row fields, and raw data identify its environment and measured repetitions.

### Noise and reliability rules

The primary collector's direct noise test is the maximum of original and candidate IQR divided by their respective medians, with a cutoff of 0.30. The data builder for v3 also retains only correctness-passed records with maximum relative IQR at most 0.30 and minimum measured batch duration at least 5 ms. These are measurement quality filters, not practical-effect thresholds.

There are implementation and schema differences around the batch-duration and relative-IQR fields:

- The full_run_001 CSV does not carry `min_measured_batch_ms` or precomputed relative-IQR columns. The v3 builder derives relative IQR from IQR/median and estimates minimum batch duration as the smaller per-call median times `batch_calls` when the field is absent. That is not the same as retaining the minimum observed batch duration.
- Phase 4 new-family and Phase 6 result CSVs include minimum batch and relative-IQR fields. Phase 4 remeasurement CSV lacks current relative-IQR columns, so the v3 builder derives them from current IQR and median. The previous-run relative-IQR values in that file are not current-run measurements.
- The benchmark collector's code marks a result noisy from per-implementation relative IQR. The v3 builder separately excludes records below the 5 ms minimum measured-batch filter. The v3 reliable dataset therefore uses both quality concepts.
- The remeasurement producer source code is not in the inspected repository. The saved Phase 4 and Phase 6 remeasurement outcomes are consistent with the same reliability and interval rules, but their exact producer implementation was not independently verified.

### Methodological differences across benchmark workflows

- The initial full_run_001, Phase 4 new-family, Phase 6 new-family, and A/A raw data match `scripts/run_benchmarks.py`'s paired-ratio bootstrap design. Phase 4 and Phase 6 new-family rows use Python 3.14.0 on Windows. The full_run_001 row-level versions include both 3.14.0 and 3.14.10, although its experiment metadata records 3.14.10. This makes the full-run environment heterogeneous and the metadata incomplete for row-level comparisons.
- The current application `services/analysis/benchmarking/engine.py` is a separate path. It runs original and candidate benchmark blocks separately and reports the ratio of their medians. It keeps raw iteration times in memory via `ExecutionTimingStats`, but it does not create matched pairs or a confidence interval in `compare`.
- The older `services/ai-ml/evaluation/dataset/eval_worker.py` is another distinct method. It runs 15 timing iterations, resamples original and candidate arrays independently, computes a ratio of their sampled medians, and labels worthiness using a 1.25 median-speedup condition plus a lower interval bound above 1.05. That is not the Phase 7 paired ratio method and should not be pooled with it.
- Phase 4 and Phase 6 remeasurement files keep 20-repetition summaries and confidence bounds but lack raw timing pairs. The benchmark source used to produce those remeasurement files is absent. These rows cannot be methodologically checked at the raw-pair level.

## B. Statistical recommendations

### Per-workload interval

Keep a paired nonparametric bootstrap for the v4 per-workload speedup interval. Pairing is appropriate because original and candidate are timed in the same measured block with randomized first position. Resample pair indices and carry both times in each sampled pair. Never independently resample the two implementations for this paired design.

For compatibility and reproducibility, the primary interval should remain the checked-in 10,000-resample percentile interval on the median of paired speedup ratios. Keep the recorded seed and document the exact quantile convention. The current raw data proves this definition can reproduce the stored intervals.

Log ratios are a useful sensitivity analysis because speedup is multiplicative and `log(speedup)` makes reciprocal changes more symmetric. A future sensitivity interval can resample paired `log(original_time / candidate_time)` values and exponentiate its endpoints. With an even number of observations, taking the median after logging can differ from logging the arithmetic median of ratios, so this is a distinct estimand and should not silently replace existing v4 statistics. On the A/A controls, a BCa interval on log ratios produced no calls beyond the ±5% band, matching the current practical-band result. Its interval widths differed only modestly in these controls, but these small controls do not establish superior coverage.

BCa can adjust for bootstrap bias and skew, but the median is nonsmooth and each experiment has only 20 measured pairs. The bias and acceleration corrections may be unstable at that sample size. A studentized bootstrap adds another variance estimate and is also difficult to stabilize with 20 pairs. Keep percentile as primary and use log-scale BCa or percentile intervals as prespecified sensitivity checks when collecting more families. Do not select the interval method per observation after seeing its result.

The 10,000 resamples reduce Monte Carlo error in the estimated interval. They do not turn 20 timing pairs into 10,000 independent measurements. Preserve the number of actual measured pairs and raw timing precision.

### Family-level inference

There are two different inferential questions and their resampling units should differ:

- For a fixed family, candidate, and workload, resample the 20 matched original/candidate timing pairs to estimate that workload's timing interval.
- For an average effect, false-safe rate, or other performance claim across families, resample independent function families. Carry every candidate and workload from a sampled family together. Report family-level uncertainty and do not use 51 A/A rows or all workload-size observations as if they were independent families.

Keep labels attached to candidate/workload observations. If a future product needs one family-level label over a range of workloads, the workload weighting and aggregation rule need a separate project decision. A family that wins only at one workload should not automatically be called universally improved.

### Confidence level

Use a two-sided 95% interval for the v4 performance label. This matches the existing collector and A/A configuration. It is a conventional uncertainty level, not a guarantee that every family interval has exact 95% coverage. Sensitivity reporting should include the log-ratio method and family-cluster uncertainty for population summaries. Do not change confidence levels by cohort.

## C. Practical-effect threshold and required approval

### What current evidence supports

The source configuration explicitly uses 1.05 and 0.95, equivalent to requiring the full interval to exceed a 5% speedup or a 5% slowdown before direction is called. The A/A controls give useful noise evidence: point estimates often cross those margins, but the confidence intervals do not clear them. This is consistent with the margin preventing unsupported calls in the observed null controls.

The ±5% margin is a defensible **provisional statistical decision band** for continuity with the project benchmark method. It is not established by the data as the minimum product-relevant effect. An A/A experiment has no real optimization benefit, so it can estimate false direction calls under a null-like condition, but cannot decide the developer value of saving 5% runtime. That requires workload and product context, including runtime frequency, latency or throughput objectives, measurement and maintenance costs, and whether the change has memory or other tradeoffs.

### Recommendation

Do not claim that the dataset has established a practical-effect threshold. Recommend keeping ±5% as the provisional decision band already in use, while asking the project owner to approve one of these interpretations before finalizing the label contract:

1. **Approve ±5% as both the operational noise guard and the minimum practical runtime effect.** Then labels can require the 95% interval to clear 1.05 or 0.95.
2. **Approve ±5% only as a conservative operational guard band.** Keep it in the label rules, but describe outcomes beyond it as “clears the measurement band” rather than “product-meaningful” until product criteria are set.
3. **Choose a different product threshold.** Provide the workload and decision rationale, then version the label contract and re-evaluate sensitivity on existing raw data. Do not change historical labels silently.

No additional percentage is recommended by this report.

## D. Proposed precise label decision framework

This is a recommendation for approval. It does not alter `label_contract_v4.md` or existing records.

### Step 1: correctness eligibility

- If correctness is failed, unavailable, needs review, or execution fails, assign no performance outcome. Retain the correctness or execution state separately and exclude the candidate from performance-label adjudication.
- Only correctness-passed candidates proceed to performance measurement.

### Step 2: measurement quality

- If the benchmark does not complete, pairing is incomplete, the required measured-pair count is not met, batch duration is below the approved floor, or either implementation breaches the existing 0.30 relative-IQR limit, assign no directional performance label. Record the quality state and reason. For the three-outcome performance field, use `UNCERTAIN` only when a valid correctness-passed candidate has an attempted but insufficient/noisy measurement. Keep execution failures and correctness failures out of ordinary `UNCERTAIN` performance outcomes.
- Remeasure noisy observations using the frozen protocol. If evidence remains noisy or conflicting, retain `UNCERTAIN` and preserve all runs.

### Step 3: statistical direction and practical band

For a correctness-passed, quality-passed workload, calculate the two-sided 95% paired percentile interval `[L, U]` for median paired speedup.

- **Statistically supported faster direction:** `L > 1.0`.
- **Statistically supported slower direction:** `U < 1.0`.
- **Direction unresolved:** otherwise, including an endpoint equal to 1.0.
- **Clears current practical/guard band on the faster side:** `L > 1.05`.
- **Clears current practical/guard band on the slower side:** `U < 0.95`.

Then assign:

- `IMPROVED` only if the candidate is correctness-passed and quality-passed and `L > 1.05`.
- `REGRESSED` only if the candidate is correctness-passed and quality-passed and `U < 0.95`.
- `UNCERTAIN` for every other correctness-passed performance measurement. Attach a reason distinguishing `CI_OVERLAPS_NO_CHANGE`, `STATISTICALLY_FASTER_BELOW_PRACTICAL_BAND`, `STATISTICALLY_SLOWER_BELOW_PRACTICAL_BAND`, `NOISY`, `INSUFFICIENT_DURATION`, `INSUFFICIENT_REPETITIONS`, or `CONFLICTING_REMEASUREMENTS` as applicable.

This makes statistical evidence distinct from practical-band clearance. For example, an interval wholly above 1.0 but not wholly above 1.05 is statistically faster, yet it remains `UNCERTAIN` as a practical label. An interval wholly below 1.0 but not wholly below 0.95 is treated symmetrically.

The 1.05/0.95 rule assumes approval of the existing band for v4. If the owner does not approve it as a practical threshold, the label contract should keep a separate `statistical_direction` field and avoid calling the three-way label practically meaningful until a product threshold is chosen.

## E. Implications for v4 and future collection

- The existing 87-family registry and Phase 7 splits remain valid as historical organization. The method report does not relabel any of its 258 observations.
- Historical v3 has no interval bounds in the consolidated training file, although source result CSVs retain summary bounds. Existing v4 registry records preserve the legacy status and cannot be presumed to have been adjudicated with the recommended rule.
- Raw timings permit exact re-analysis of the initial full_run_001, Phase 4 new-family, Phase 6 new-family, and A/A measurements. Raw timings do not permit re-analysis of the saved Phase 4 or Phase 6 remeasurements. Keep their outcomes as legacy evidence with that limitation.
- Future collection should preserve raw paired observations for every workload, seed, measured pair index, implementation order, batch size, timer units, interval method/version, and all reliability fields. Do not store only summary intervals.
- Keep workload observations grouped by family for train/validation/test and family-level uncertainty. A 20-repeat confidence interval for a workload does not increase the count of independent families.
- Do not include energy estimates in runtime labels. Energy remains unavailable in these benchmark result cohorts, and a future energy label requires direct measurement and its own protocol.

## Decisions requiring project approval

1. Whether the existing ±5% band is approved as the minimum practically meaningful runtime effect, or only as an operational guard band.
2. Whether the precise per-workload label rules in Section D are accepted, including `UNCERTAIN` for statistically directional effects that do not clear the approved practical band.
3. Whether one family-level product label is needed across workload sizes. If so, define the deployment workload mix and aggregation rule.
4. Whether future collection should retain the current percentile method as normative and log-ratio/BCa methods as sensitivity checks. This report recommends that arrangement.

## Files inspected

### Method and implementation

- `GreenCode_AI_Dataset/scripts/run_benchmarks.py`
- `GreenCode_AI_Dataset/scripts/collect_dataset.py`
- `GreenCode_AI_Dataset/scripts/common.py`
- `services/analysis/benchmarking/engine.py`
- `services/analysis/benchmarking/collector.py`
- `services/analysis/schemas.py`
- `services/ai-ml/evaluation/dataset/eval_worker.py`
- `services/ai-ml/evaluation/dataset/label.py`
- `GreenCode_AI_Dataset/ml_training_v3/build_consolidated_dataset_v3.py`
- `GreenCode_AI_Dataset/ml_training_v3/train_and_audit_phase7.py`
- `GreenCode_AI_Dataset/ml_training_v3/feature_schema_v3.json`
- `GreenCode_AI_Dataset/ml_training_v3/dataset_summary_v3.json`
- `GreenCode_AI_Dataset/ml_training_v3/consolidated_training_v3.csv`
- `GreenCode_AI_Dataset/ml_training_v4/label_contract_v4.md`

### Benchmark outputs and raw timings

- `GreenCode_AI_Dataset/benchmark_results/full_run_001/measurement_experiments_v2.csv`
- `GreenCode_AI_Dataset/benchmark_results/full_run_001/raw_timings.jsonl`
- `GreenCode_AI_Dataset/benchmark_results/full_run_001/experiment_metadata.json`
- `GreenCode_AI_Dataset/benchmark_results/full_run_001/methodology_report.md`
- `GreenCode_AI_Dataset/benchmark_results/phase_4/benchmark_results/measurement_experiments_phase4.csv`
- `GreenCode_AI_Dataset/benchmark_results/phase_4/raw_timings.jsonl`
- `GreenCode_AI_Dataset/benchmark_results/phase_4/noisy_remeasure_v1.csv`
- `GreenCode_AI_Dataset/benchmark_results/phase_4/noisy_remeasure_checkpoint.json`
- `GreenCode_AI_Dataset/benchmark_results/phase_4/task_4_6_report.md`
- `GreenCode_AI_Dataset/benchmark_results/phase_6/benchmark_results/measurement_experiments_phase6.csv`
- `GreenCode_AI_Dataset/benchmark_results/phase_6/raw_timings.jsonl`
- `GreenCode_AI_Dataset/benchmark_results/phase_6/noisy_remeasure_v1.csv`
- `GreenCode_AI_Dataset/benchmark_results/phase_6/noisy_remeasure_checkpoint.json`
- `GreenCode_AI_Dataset/benchmark_results/aa_control/aa_control.csv`
- `GreenCode_AI_Dataset/benchmark_results/aa_control/raw_timings.jsonl`
- `GreenCode_AI_Dataset/benchmark_results/aa_control/aa_control_metadata.json`
- `GreenCode_AI_Dataset/benchmark_results/run_002/aa_control/aa_control.csv`
- `GreenCode_AI_Dataset/benchmark_results/run_002/aa_control/raw_timings.jsonl`
- `GreenCode_AI_Dataset/benchmark_results/run_002/experiment_metadata.json`

The Phase 4 and Phase 6 remeasurement CSVs were inspected, but no corresponding raw per-pair timing files were found. The run_002 A/A directory has no separate `aa_control_metadata.json`.

## Commands run

All commands were run from `D:\GreenCode-AI` in PowerShell and were read-only except creation of this report.

```powershell
rg -n "class BenchmarkEngine|BenchmarkEngine|median_paired_speedup|confidence_interval_lower|original_rel_iqr|UNRESOLVED_NOISY|bootstrap|paired" --glob '*.py' --glob '*.md' --glob '*.json' --glob '!**/.pytest_cache/**'
rg --files GreenCode_AI_Dataset/benchmark_results | rg 'raw_timings|experiment_metadata|aa_control_metadata|measurement_experiments|noisy_remeasure|methodology_report'
rg -n "confidence_interval_lower|median_paired_speedup|bootstrap" --glob '*.py' --glob '!**/tests/**' GreenCode_AI_Dataset services/analysis services/ai-ml/evaluation
Get-ChildItem GreenCode_AI_Dataset\benchmark_results -Recurse -File -Filter raw_timings.jsonl
Get-Content GreenCode_AI_Dataset\scripts\run_benchmarks.py
Get-Content GreenCode_AI_Dataset\scripts\collect_dataset.py
Get-Content services\analysis\benchmarking\engine.py
Get-Content services\analysis\benchmarking\collector.py
Get-Content services\analysis\schemas.py
Get-Content services\ai-ml\evaluation\dataset\eval_worker.py
Get-Content services\ai-ml\evaluation\dataset\label.py
```

Additional `Get-Content` commands read the listed cohort metadata, methodology report, remeasurement checkpoint and CSV files, and the existing v4 label contract. Read-only Python 3.14 `python -c` analyses loaded CSV and JSONL data to count cohorts, families, statuses, raw observation IDs, A/A margins, and schema fields. A deterministic Python analysis reproduced the collector's 10,000-resample paired intervals against each raw observation file and compared the bounds and labels to the saved CSVs. A separate read-only sensitivity analysis compared BCa intervals on log ratios for the A/A rows. No model training, benchmark run, production-code change, v3/v4 data edit, or relabeling was performed.

