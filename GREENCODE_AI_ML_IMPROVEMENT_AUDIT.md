# GreenCode AI ML Improvement Audit

**Scope** Phase 7 dataset sufficiency and improvement audit, Step 1  
**Dataset** `GreenCode_AI_Dataset/ml_training_v3/consolidated_training_v3.csv`  
**Model artifacts** `ml_models/phase7_v3/`  
**Disposition** The current dataset is useful for exploratory analysis and model research. It is insufficient to justify automatic production optimization decisions. Keep the classifier rejected for production and the regressor experimental, consistent with the existing Phase 7 disposition.

## Executive assessment

The principal limitation is not a missing-value problem or a single obvious leaked measurement column. It is weak independent coverage of adverse outcomes, class and cohort imbalance, broad within-class outcome variation, and a static feature representation that omits much of the workload and runtime context determining whether a transformation pays off. There are 258 reliable rows, but rows are clustered within 87 function families. The nominal row count overstates independent evidence.

The classification target also combines two different kinds of negative evidence. `REGRESSED` and `INCONCLUSIVE` are both labeled 0. Inconclusive measurements cluster near zero measured speedup, while regressed measurements are materially harmful. This makes the binary target unsuitable for interpreting a model's false-safe rate as a regression-specific safety guarantee.

**Recommended planning minimum for the next collection increment** Add at least **27 new independent function families that yield reliable negative-class observations**, including at least **14 families with confirmed regressions**. This doubles the current negative-family count from 27 to at least 54 and the regression-family count from 14 to at least 28. This is a pragmatic minimum for improving coverage, not a statistical sufficiency proof. If any family yields multiple observations, they remain one independent family. The number needed for an adoption claim depends on the desired error bound and must be fixed prospectively.

## 1. Current weaknesses and evidence

### Class balance and independent-family coverage

| Status | Rows | Share of rows | Families |
|---|---:|---:|---:|
| Improved | 203 | 78.7% | 76 |
| Inconclusive | 24 | 9.3% | 16 |
| Regressed | 31 | 12.0% | 14 |
| Binary negative label, inconclusive plus regressed | 55 | 21.3% | 27 |

There are about 3 observations per family on average, with 1 to 6 rows per family. Repeated candidates or workload variants from one family are useful for estimating within-family effects, but they are not independent examples of generalization. The status-family counts overlap because a family can have more than one status across observations.

The saved grouped split has 49 train families, 21 validation families, and 17 test families. Its test rows are 42 improved, 10 inconclusive, and **one regressed**. Therefore, the held-out test cannot estimate regression safety reliably. The test false-safe rate is 9/11 = 81.8% for the binary non-improvement class. The saved metrics aggregate inconclusive and regressed rows, so they do not reveal whether the single regressed observation was a false-safe prediction for each classifier. In either case, one regression is insufficient to estimate regression safety. These figures are descriptive and have very wide uncertainty because the negative test denominator is 11 rows from 17 test families, with only one regressed row.

Grouped cross-validation confirms poor negative-class discrimination. Mean false-safe rate is 34.5% for logistic regression, 69.1% for random forest, and 63.6% for histogram gradient boosting. Fold standard deviations for specificity are large, especially logistic regression at 29.0 percentage points. The models favor the majority improved label, particularly at the default 0.5 threshold. Balanced class weights do not guarantee safe decisions and can make the resulting probabilities poorly calibrated to deployment prevalence.

### Category, source, and cohort effects

| Category | Rows | Improved | Inconclusive | Regressed | Regression rate |
|---|---:|---:|---:|---:|---:|
| list_to_set | 68 | 60 | 6 | 2 | 2.9% |
| loop_invariant | 63 | 53 | 10 | 0 | 0.0% |
| nested_loops | 48 | 46 | 1 | 1 | 2.1% |
| repeated_lookup | 79 | 44 | 7 | 28 | 35.4% |

`repeated_lookup` is a particularly important risk slice. It contains 28 of all 31 regressions and has 44 improvements, so a category-level prior alone cannot reliably decide candidate safety. In contrast, the zero observed regressions for loop-invariant extraction are not proof of zero risk.

| Cohort | Rows | Improved | Inconclusive | Regressed |
|---|---:|---:|---:|---:|
| original_40 | 119 | 95 | 15 | 9 |
| phase4_new | 101 | 90 | 7 | 4 |
| phase6_new | 38 | 18 | 2 | 18 |

The Phase 6 cohort has a 47.4% regression rate, compared with 7.6% and 4.0% in the earlier cohorts. Provenance and collection phase are therefore strongly associated with label mix. They are not included in the 24 features, which prevents direct cohort memorization, but the shift signals that task generation, candidate quality, or benchmark composition changed. It also means random family-grouped folds can still have materially different cohort and category mixes.

Candidate source counts are 199 handwritten-reference rows, 56 LLM rows, and 3 demo rows. LLM rows include 10 regressions of 56 and handwritten rows include 21 of 199. Source is represented only as `source_is_llm`, which merges `greencode_demo` and `handwritten_reference` as zero. The three demo records come from one family and appear only in test, creating a small but clear source distribution shift. The available source labels should be retained for diagnostics, but not treated as a causal performance feature without broader balanced collection.

### Feature quality, redundancy, and missingness

The CSV has no missing values in any of its 45 columns, no duplicate full rows, and no duplicate experiment IDs. The three category indicator features correspond to the four known categories. The training script asserts that model input features have no nulls and excludes IDs and measured outcomes from the feature list.

The 24 model features are all available from original and candidate source plus a workload-size field before execution. They capture basic AST structure, line counts, candidate deltas, category, one log-scaled input-size value, and a coarse source flag. Limitations include:

- Strong structural redundancy exists between `orig_loop_depth` and `orig_loop_count` (absolute Pearson correlation 0.975), `orig_loop_depth` and `orig_has_nested_loops` (0.858), and `cand_loc` and `cand_cyclomatic_complexity` (0.888). Redundancy is not automatically harmful, but the current sample cannot support reliable interpretation of many overlapping dimensions.
- Boolean static metrics have very low variation. Several flags occur in only one or two values across all rows, limiting their ability to learn outcomes.
- Candidate features are sparse summaries. The model does not encode the changed operations, collection type and representation, number of repeated lookups, setup cost, reuse count, or whether conversion work is amortized.
- `input_size_log1p` reduces workload metadata to one scalar. It does not describe multiple dimensions, distribution, hit rate, key uniqueness, cache state, or workload mix.
- Category indicators capture broad labels and can proxy the transformation recipe. Category effects are highly uneven, especially for repeated lookup, so category cannot substitute for candidate-specific semantics.
- The AST visitor's side-effect, repeated-call, and allocation flags are narrow syntactic heuristics. For example, side-effect detection is a fixed list of call names and allocation detection is limited to comprehensions inside a visited loop. These are approximate signals and can miss aliases, user-defined methods, or equivalent constructs.

The 24 features may distinguish some broad structural opportunity patterns, but current evidence does **not** establish that they distinguish genuinely beneficial from harmful transformations reliably on unseen families. Test false-safe rates and regression error demonstrate that they do not currently meet that standard.

### Workload-size effects

Workload sizes vary substantially. `input_size_log1p` ranges from 1.386 to 7.741 by status, with broad overlap among improved, inconclusive, and regressed rows. The feature alone does not separate outcomes. A single size can also conceal crossover behavior where a transformation loses on small inputs and wins on large inputs. Repeated workload points from one function should be modeled as a response curve or grouped within family, not counted as independent families.

The builder's `parse_input_size` returns the sole number when one is present and the sum of all parsed numbers when multiple numbers are present. This scalar is potentially ambiguous for multidimensional workloads. Preserve the raw workload specification and parse named dimensions with explicit units and semantics for future data.

### Missing and inconsistent records

No missing or duplicate records were found in the consolidated reliable dataset. The excluded-observation file has 321 rows, mainly noisy observations and correctness or candidate failures. Those exclusions are intentional for the reliable-label training set, but excluding failed or unsafe candidate generation means the current ML target is conditional on an already correct candidate. The model does not estimate end-to-end candidate validity or safety. Keep correctness and deterministic safety validation as separate hard gates.

All 258 retained records have `CORRECTNESS_PASSED`, `max_rel_iqr <= 0.30`, and minimum measured batch duration at least 5 ms, enforced by the training script. Energy is marked unavailable. Do not use estimated energy as ground truth or infer energy benefit from runtime labels.

### Leakage and label reliability

No direct target leakage was found in the 24 declared input features. `function_id`, candidate and experiment identifiers, measured runtimes, speedup, and target columns are excluded. The split groups by `function_id` and the script asserts disjoint family sets across train, validation, and test. Candidate code features and category are legitimate pre-execution inputs if the same candidate-generation interface is available at inference time.

Residual risks remain. Feature extraction and evaluation metrics are row-based, and multiple rows within families are correlated. Grouping prevents cross-split family leakage, but metrics are not family-weighted. The row-level status target is an operational threshold/measurement outcome, not a timeless property of a transformation. Changes in timing environment, Python version, workload, candidate generator, and benchmark harness can change observed outcomes. The 24 inconclusives are labeled negative despite representing uncertain or near-neutral measurement outcomes. Labels should distinguish beneficial, equivalent/uncertain, and harmful outcomes, with confidence intervals and repeatability retained.

## 2. Why the classifier produces false-safe predictions

1. **Too few independent negative families.** There are 27 families with any negative label and only 14 with regressions. The test has one regression. A high positive prior and scarce harmful examples make false-safe errors likely.
2. **Binary label conflation.** The model treats near-neutral inconclusive rows exactly like confirmed regressions. This dilutes the harm signal and leaves the meaning of the false-safe metric dependent on the mixed negative class.
3. **Unrepresented risk concentration.** Repeated lookup has most regressions, while other categories are nearly all positive. A learner can exploit broad category and AST patterns but has limited examples of within-category failure modes.
4. **Class-weighting is not a safety policy.** `class_weight='balanced'` changes the training objective. Predictions are still converted using each estimator's default class threshold, with no risk-calibrated decision threshold or reject option.
5. **Probability estimates are not deployment-calibrated.** Held-out test Brier scores are 0.233 to 0.303 and ECE is 0.205 to 0.311 for the learned models. CV calibration errors are also material. A 0.5 cutoff is not justified by these data.
6. **Dataset shift.** Phase 6 has many more regressions and one demo family is confined to test. Source, phase, and candidate-generation changes affect outcomes and make pooled performance unstable.
7. **Metric denominator limitations.** The false-safe rate is `FP/(FP+TN)`, the fraction of non-improvement observations incorrectly predicted improved. It is 81.8% in test, but only one of its 11 negatives is a confirmed regression. Report confirmed-regression false-safe rate separately, with family-level denominators and uncertainty.

## 3. Why regression has negative test R²

The held-out test scores are R² = -1.284 for ridge, -1.095 for random forest, and -1.433 for histogram gradient boosting. Their test MAEs are 1.69, 1.42, and 1.59 log2-speedup units. The median baseline MAE is 0.93, with R² approximately zero. Thus all three learned regressors are worse than predicting the training-set median on this test set.

The root causes supported by evidence are:

- **Small independent sample and high target variance.** There are 87 families, and the target varies widely within categories. Repeated lookup has target standard deviation 3.448 log2 units and spans -6.442 to 7.956. A small number of extremes can dominate squared error.
- **Sparse coverage of regressions and skewed sampling.** 203 rows are improved, and only 14 families regress. The test's one regression cannot represent the severe slowdown tail well.
- **Feature-to-target mismatch.** AST counts and coarse category do not determine workload amortization, actual data distributions, interpreter behavior, or implementation constants. Exact speedup magnitude is especially difficult to predict statically.
- **Cohort shift.** Phase 6 has a radically different label mix from earlier cohorts, and grouped splits were not designed as a future-cohort validation.
- **Large fold instability.** Grouped-CV R² standard deviations are 0.76 to 0.82 for the learned models, and their mean R² is near zero or negative. Even a positive rank correlation does not imply accurate magnitude predictions.
- **Weak baseline comparison.** Test MAE is materially worse than the median baseline for all models. Regression is not ready for numeric benefit forecasts. Positive Spearman correlations in test (0.35 to 0.40) are exploratory only, and must not be treated as proof that recommendations are correctly ranked in deployment.

R² below zero means the evaluated model has greater squared error than the test-set mean predictor. It is a warning about generalization, not a statement that the model has no useful signal under every ranking or decision use.

## 4. Feature engineering recommendations

Add features only where they can be computed before running the candidate and can be captured consistently at inference. Keep provenance and workload metadata to audit for shifts.

**Highest priority workload and amortization features**

- Preserve each workload dimension separately, including collection sizes, loop counts, input distribution, and units. Record workload source and whether the value is known or estimated.
- For membership/lookup changes, capture available collection type, estimated cardinality, key uniqueness, expected lookup count, hit/miss mix, and repeated-use count. Do not pretend unavailable runtime data is known.
- Represent setup cost and reuse explicitly, such as conversion or precomputation cost relative to number of lookups, using a transparent static estimate plus an uncertainty flag.
- Train/evaluate at multiple workload sizes per family and retain the response curve. Use family-level splits and never treat size variants as independent families.

**Candidate semantics and transformation features**

- Encode transformation family and operation-level changes from the AST or source diff, such as removed and added calls, container construction, loop hoisting, allocation, hashing, sorting, and comprehension changes.
- Add original and candidate collection/data-structure types when statically recoverable, with explicit unknown values.
- Add execution count/loop nesting around changed operations, estimated operation counts and asymptotic work before and after, while labeling these as static estimates rather than measured truth.
- Include code-diff locality, changed statement types, and whether candidate introduces allocation, copying, hashing, or extra passes.

**Measurement context and quality**

- Record Python implementation/version, operating system, CPU class, benchmark harness version, warmup/repetition policy, and timing resolution for diagnostics and external validation. Avoid relying on environment identifiers as a shortcut to labels.
- Retain paired timing distributions, confidence intervals, batch duration, and label confidence. Label noisy or threshold-overlapping results uncertain rather than forcing binary labels.
- Improve AST feature definitions and tests for aliases, nested scopes, comprehensions, and side-effect coverage. Consider eliminating redundant counts or regularizing them instead of adding many correlated features.

## 5. Recommended model candidates

| Candidate | Role | Recommendation |
|---|---|---|
| Logistic regression | Transparent classification baseline | Keep as a low-complexity baseline. Compare unweighted and cost-sensitive versions. Use nested grouped validation for feature/threshold decisions. |
| Random forest | Nonlinear classification and regression baseline | Keep as a candidate, but constrain complexity. Current classifier has the worst CV false-safe rate and regression does not beat test median baseline. |
| Gradient boosting | Nonlinear candidate | Compare shallow histogram boosting and, if the dependency is deliberately added and environment supports it, XGBoost or LightGBM. The repository requirements currently list scikit-learn, NumPy, psutil, and tabulate only. Do not assume XGBoost or LightGBM is available. More model capacity will not repair weak independent coverage. |
| Cost-sensitive learning | Safety-oriented classifier | Tune false-safe cost and decision threshold inside grouped training/validation only. Evaluate precision for safe decisions and false-safe rate on confirmed regressions. Keep abstention/benchmark recommendation available. |
| Probability calibration | Decision support | Calibrate using grouped out-of-fold predictions or a dedicated family-disjoint calibration set. Compare sigmoid and isotonic only when sample size supports it. Check reliability curves, Brier score, and calibration by category and source. Do not calibrate on the locked test set. |
| Ranking models | Candidate triage within a matched context | Prefer ranking candidates for the same function and workload when the product goal is selecting which candidate to benchmark. Compare paired candidates under a shared baseline. Do not use a global rank across unrelated workloads or call it a speedup forecast. |
| Three-way or selective model | Beneficial / uncertain / harmful handling | Preferred target design for the next study. Preserve uncertain outcomes and allow an abstain/benchmark action. A binary label can be derived for a specific deployment decision only after its utility and risk tolerance are defined. |

## 6. Additional data collection requirements

1. Collect the planning minimum of 27 additional independent negative families, including 14 or more confirmed-regression families. Include reliable non-regressed and inconclusive outcomes as comparison classes. Avoid filling the quota with multiple variants from the same function.
2. Target every transformation category, with special attention to repeated lookup. Add regressions across different source patterns and workloads so the model cannot merely learn one category or one benchmark phase.
3. Collect multiple realistic workloads for each family, especially below, near, and above the expected break-even point. Treat each family as the grouping unit and preserve workload subcases.
4. Include candidate sources and collection cohorts in all strata. Add sufficient families for every source to permit held-out source analysis. Do not let one source or generation phase occupy only one split.
5. Re-run a subset across benchmark sessions/environments to estimate label stability. Mark labels whose confidence intervals overlap the decision boundary as uncertain.
6. Retain correctness failures and unsafe candidates in a separate candidate-validity dataset for the end-to-end pipeline. Do not silently mix those into a model that is defined to predict performance conditional on correctness.
7. Store environment, workload semantics, source provenance, original/candidate identifiers, benchmark protocol, paired measurements, uncertainty, and label adjudication metadata. Use actual measurements only for performance labels. Energy remains unavailable unless directly measured with an appropriate protocol.

The 27-family increment is an improvement milestone, not an adoption threshold. For a stronger safety statement, a test set needs enough independent negative families to bound false-safe risk. For example, with zero false-safe errors, 59 independent negative families are needed for an approximate one-sided 95% upper bound near 5% under a binomial model. Use an exact interval and family-level resampling in the final evaluation. More observations are required if any false-safe errors occur or if negative families are clustered by category/source.

## 7. Proposed training and validation strategy

1. **Freeze the label contract.** Define beneficial, uncertain/neutral, and harmful from paired measured results, practical effect thresholds, and confidence intervals. Define exactly how candidate correctness is handled. Keep measured energy separate and never substitute an estimate.
2. **Create a family-level collection registry.** Assign each independent function family to a single split before model fitting. Keep all candidates, variants, and workload sizes for that family together.
3. **Use nested grouped validation.** Use outer grouped folds for model comparison and inner grouped folds for hyperparameters, cost weights, probability calibration, and thresholds. Report family-macro and row-level metrics. Avoid using the final test set for any selection.
4. **Add a temporal/cohort holdout.** Preserve an untouched set of newly collected families from a later cohort or generator version. This tests realistic drift alongside grouped cross-validation.
5. **Compare simple candidates first.** Evaluate a prevalence baseline, logistic regression, shallow random forest, and shallow gradient boosting. Add XGBoost or LightGBM only after confirming dependency availability and only if grouped validation shows stable gain.
6. **Use safety-oriented measures.** Report false-safe rate on all non-beneficial outcomes and separately on confirmed regressions, true-negative specificity, precision of safe decisions, coverage/abstention rate, confusion matrix, and family-level confidence intervals. Keep class prevalence visible.
7. **Calibrate without leakage.** Generate family-disjoint out-of-fold probabilities, fit calibrators only on permitted training folds, and assess Brier score, log loss, and calibration curves. Set the safe-decision threshold from an explicit risk/cost policy.
8. **Evaluate regression only against a baseline.** Require lower MAE and RMSE than a training-median baseline on each external evaluation. Report R², Spearman, rank quality within matched workload/family, tail error, and calibration intervals. Consider predicting a broad benefit band or pairwise ranking instead of exact speedup.
9. **Audit subgroup behavior.** Report results by category, cohort, candidate source, workload scale, and environment where support is adequate. Mark unsupported slices as out of distribution and default to benchmark/abstain.
10. **Preserve immutable artifacts and reproducibility.** Version the dataset manifest, feature schema, split registry, environment, and evaluation outputs. A future training task should write to a new versioned artifact path and must not replace Phase 5 or Phase 7 results.

## 8. Objective production adoption criteria

These are proposed gates for a future, separately authorized model release. Passing one gate does not bypass deterministic correctness or safety validation.

### Classifier or selective recommendation

- Evaluate on an untouched, family-disjoint and preferably later-cohort test set. No family or near-duplicate candidate may cross splits.
- At least 100 independent negative families across the test set, including at least 60 confirmed-regression families and representation across all supported categories and sources. This is a practical target, not a universal power calculation.
- The one-sided 95% exact upper confidence bound for false-safe rate on confirmed regressions is at most 5%. Also report the bound for the broader non-beneficial class. If the observed errors make the bound exceed 5%, the gate fails.
- Safe-decision precision has a lower 95% family-bootstrap confidence bound of at least 90%, with at least 50% recommendation coverage. Report the value and the abstention rate so a system cannot pass by abstaining on nearly everything.
- The candidate improves on the prevalence/rule baseline on predeclared family-level metrics, with confidence intervals. No supported category may have a confirmed-regression false-safe point estimate above 10% without that category being placed behind a benchmark-only gate.
- On independent data, Brier score and log loss are better than the uncalibrated prevalence baseline, and calibration error is at most 0.05 overall where sample size supports estimation. Thresholds and calibrators are fixed before test evaluation.
- No correctness or deterministic safety failures can be overridden by ML. Unsupported or out-of-distribution cases abstain and require authoritative benchmarking.

### Regressor or ranking system

- On untouched independent families, MAE and RMSE both beat the training-median baseline, and the lower 95% family-bootstrap confidence bound for the improvement is above zero.
- R² is positive on the pooled external test and does not collapse materially across repeated grouped folds. Report tail errors and performance by workload and category.
- For any ranking claim, predefine the use case and demonstrate positive rank quality within matched function/workload comparisons on independent families, with a confidence interval above chance. A ranking signal must not be rendered as an exact percentage forecast.
- Prediction intervals or uncertainty estimates must have predeclared coverage and be validated on held-out families. High uncertainty triggers measurement.

Until these gates are passed, ML can at most prioritize which candidates to benchmark. Measured benchmark results remain the authority for optimization claims.

## 9. Prioritized implementation plan

| Priority | Work | Completion evidence |
|---|---|---|
| P0 | Keep production classifier rejected and regressor experimental. Preserve deterministic correctness and safety gates. | Existing release status and safety tests remain unchanged. |
| P1 | Freeze a tri-state label contract and family-level split registry. | Documented outcome rules, uncertainty handling, and immutable family split manifest. |
| P2 | Collect at least 27 additional independent negative families, including at least 14 regressions, with category and workload balance. | Verified family counts and provenance report, paired measurements, and reliability metadata. |
| P3 | Add workload semantics and candidate operation/amortization features. | Feature definitions available pre-execution, tested extraction, missing/unknown policy, and family-level coverage report. |
| P4 | Run nested grouped model comparisons and calibration/threshold analysis. | Reproducible out-of-fold results, family-level confidence intervals, subgroup and drift reports. |
| P5 | Evaluate a locked later-cohort test and apply adoption gates. | Signed-off metrics meeting all relevant gates, with new versioned artifacts only. |

## 10. Inspected files

The audit read these repository files and artifacts:

- `GreenCode_AI_Dataset/ml_training_v3/consolidated_training_v3.csv`
- `GreenCode_AI_Dataset/ml_training_v3/dataset_summary_v3.json`
- `GreenCode_AI_Dataset/ml_training_v3/excluded_observations_v3.csv`
- `GreenCode_AI_Dataset/ml_training_v3/feature_schema_v3.json`
- `GreenCode_AI_Dataset/ml_training_v3/build_consolidated_dataset_v3.py`
- `GreenCode_AI_Dataset/ml_training_v3/train_and_audit_phase7.py`
- `GreenCode_AI_Dataset/ml_training_v2/label_definitions.md`
- `GreenCode_AI_Dataset/ml_training_v2/provenance_and_quality_report.md`
- `GreenCode_AI_Dataset/ml_training_v2/INDEPENDENT_ML_AUDIT_REPORT.md`
- `GreenCode_AI_Dataset/ml_training_v2/independent_audit_results.json`
- `ml_models/phase7_v3/evaluation_metrics.json`
- `ml_models/phase7_v3/feature_schema.json`
- `ml_models/phase7_v3/model_metadata.json`
- `ml_models/phase7_v3/split_assignments.csv`
- `services/ai-ml/features/runtime_features.py`
- `requirements.txt`
- `AIML_IMPROVEMENT_REPORT.md`

The Phase 7 joblib model files were inventoried but not loaded or modified. Phase 5 artifacts, production bridge code, and raw benchmark source files were not opened for this audit. The audit did not run training or modify any code, dataset, or existing model artifact. The only intended repository change is creation of this report.

