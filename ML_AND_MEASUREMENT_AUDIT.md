# GreenCode AI — ML and Measurement Architecture Audit

**Audit Date:** 2026-12-27  
**Repository:** `D:\GreenCode-AI`  
**Audit Scope:** Read-only inspection of all AI/ML training, inference, dataset, static analysis, verification, benchmarking, energy/carbon estimation, and VS Code extension integration components. No repository code or model/data files were modified during this audit.

**Verification Legend:**
- **VERIFIED** — Directly observed in repository files, artifacts, and/or executed read-only commands.
- **PARTIALLY VERIFIED** — Implemented in part or works under specific conditions, with documented gaps, mismatches, or incomplete wiring.
- **NOT VERIFIED** — Exists as scaffolding, optional interface, or unannotated data without runtime/empirical execution evidence.
- **FAILED** — Broken at runtime, syntactically invalid, fails tests, or contradicts documented claims.

---

## Executive Summary

| Audit Dimension | Status | Key Finding |
|---|---|---|
| **Runtime ML Activation (`detector/model.py` + `bridge.py`)** | **FAILED** | `services/ai-ml/detector/model.py` currently fails to import with `SyntaxError: '(' was never closed` at line 34 due to duplicated/corrupted merge lines (mtime `2026-11-25 06:30:47`). Live `bridge.py` catches this error (`pipeline_available=False`, `model_loaded=False`) and falls back entirely to deterministic rules and `score_opportunity()`. |
| **Serialized Model Artifacts** | **VERIFIED** | 4 `.joblib` artifacts exist on disk (`detector.joblib`, `opportunity_classifier.joblib`, `benefit_regressor.joblib` in `services/ai-ml/ml_models/`, plus `models/ml_detector_v1.joblib`), using 16-feature schema `runtime-v2`. |
| **ML Feature Completeness & Schema Compatibility** | **FAILED** | Even before the `SyntaxError`, `DetectorPipeline.run()` only passes 8 AST features (`_to_feature_vector()`), causing `MLDetectorModel._prepare_vector()` to zero-pad features 9–16 (`has_membership_test`, `delta_loc`, etc.). Furthermore, across the 1,325-row `measurement_experiments_v1.csv`, only 28 unique 16-feature vectors exist and 1,183 rows (89.3%) have identical features with conflicting labels because workload sizes (`n`, `L`) and container mutability are absent. |
| **ML vs. Rule Baseline Superiority** | **PARTIALLY VERIFIED** | On `dataset_labeled.csv`, `train.py` ML models failed the adoption gate (`dF1 = -0.1971`). `train_runtime.py` tied rules (`1.0000`) using rule-derived labels and required `--force-adopt`. `train_measurement_models.py` beat a naive rule baseline on `macro_F1` (`0.5612` vs `0.1270`), but suffered `45.83%` False Safe Rate (`precision = 0.2385`) and negative regression $R^2 = -2.4353$ (`MAE = 127.64%`). |
| **Dataset Authenticity (`measurement_experiments_v1.csv`)** | **PARTIALLY VERIFIED** | Of 1,325 rows, **1,320 (99.6%)** originate from synthetic template code (`generate_synthetic.py`), and their `original_median_runtime_ms` / `candidate_median_runtime_ms` are **synthetically back-calculated** from `(n * L) * 0.0001`. Only **5 rows (0.38%)** are real `BenchmarkEngine.compare()` runs, and their `ci_lower`/`ci_upper` are hardcoded `* 0.95` / `* 1.05` multipliers. `real_mined_candidates.csv` (96 rows) has zero labels (`adjudicated_label` all `NaN`). |
| **Benchmarking & Energy Estimation (`services/analysis`)** | **PARTIALLY VERIFIED** | `BenchmarkEngine` uses isolated subprocesses with `time.perf_counter_ns()` and `psutil` sampling (144/144 `services/analysis/tests/` pass). No hardcoded Joules remain in UI/estimator. However, `HardwareEnergyMonitor` (Linux RAPL only) is **never instantiated** in `engine.py`, `cli.py`, or `bridge.py`; all runtime energy figures are model-based `ESTIMATED` (`cpu_tdp_watts`, `cpu_idle_watts`, `memory_power_watts_per_gb`). |
| **VS Code Extension ML Consumption** | **NOT VERIFIED / DISCONNECTED** | `extension/src/contracts/types.ts` and UI components (`diffManager.ts`, `optimizationCodeLensProvider.ts`, `diagnosticsManager.ts`) do **not** declare or consume `predicted_runtime_improvement_pct`, `ml_confidence`, or `ml_confidence_kind`. |

---

## 1. Existing ML Architecture

### 1.1 Training Scripts
1. **`services/ai-ml/detector/train.py` — VERIFIED (Baseline Tabular Trainer)**
   - **Dataset**: Reads `services/ai-ml/evaluation/dataset/dataset_labeled.csv` (1,320 rows, 24 synthetic families).
   - **Features (`FEATURE_COLS`, lines 66–76)**: 9 synthetic-table features (`n`, `L`, `hit_rate`, `loop_body_stmts`, `is_safe_variant_int`, `element_type_int`, `container_source_int`, `loop_form_int`, `unsafe_reason_int`).
   - **Models (lines 206–215)**: `LogisticRegression` (with `StandardScaler`, `class_weight="balanced"`), `RandomForestClassifier` (`n_estimators=200`, `class_weight="balanced"`), `HistGradientBoostingClassifier` (`max_iter=200`, `sample_weight="balanced"`).
   - **Adoption Gate (`keep_ml()`, lines 124–153)**: Requires `C1: dF1 >= 0.03`, `C2: bootstrap_lower > 0`, `C3: best_FSR <= rule_FSR`. Best model (`HistGradientBoosting`, `macro_F1 = 0.6306`) failed against `Rule Baseline` (`macro_F1 = 0.8277`), so `train.py` refuses to save a model. Even if adopted, line 323 hardcodes `feature_schema_version: "synthetic-py-mem-v1"`, incompatible with runtime AST features.
2. **`services/ai-ml/detector/train_runtime.py` — VERIFIED (Heuristic Runtime AST Trainer)**
   - **Dataset**: Combines 25 functions parsed from 12 `demo/**/*.py` files with 1,500 synthetic feature vectors (1,525 rows total).
   - **Labels (`_heuristic_label()`, lines 101–114)**: Mirrors `detector/rules.py` logic directly (`~veto and (nested_loop or cc>=10 or repeated_calls or large_alloc)`).
   - **Features**: 8 `RUNTIME_FEATURE_SCHEMA` AST features (`cyclomatic_complexity`, `loop_depth`, `has_nested_loops`, `repeated_calls_in_loop`, `large_alloc_in_loop`, `has_unsafe_eval`, `has_side_effects`, `loc`).
   - **Adoption Gate**: Both `RandomForestClassifier` and `HistGradientBoostingClassifier` achieve `macro_F1 = 1.0000`, tying the rule baseline (`dF1 = +0.0000`). Only saves an artifact when invoked with `--force-adopt` (lines 234–242).
3. **`services/ai-ml/detector/train_measurement_models.py` — VERIFIED (Dual Classifier + Regressor Trainer)**
   - **Dataset**: Reads `services/ai-ml/evaluation/dataset/measurement_experiments_v1.csv` (1,325 rows across 27 `project_id` groups).
   - **Features (`EXTENDED_FEATURE_SCHEMA`, 16 features)**: 8 original AST metrics + `has_membership_test`, `has_container_conversion`, `candidate_loc`, `candidate_complexity`, `delta_loc`, `delta_complexity`, `delta_loop_depth`, `pattern_code`.
   - **Split**: Grouped by `project_id` (`rng.permutation(families)`, 21 train families = 995 rows; 6 held-out test families = 330 rows).
   - **Classifiers (Target: `is_worthwhile_optimization`)**: `LogisticRegression`, `RandomForestClassifier`, `HistGradientBoostingClassifier`.
   - **Regressors (Target: `runtime_improvement_pct`)**: `Ridge` (pipeline with `StandardScaler`), `RandomForestRegressor`, `HistGradientBoostingRegressor`, `GradientBoostingRegressor`.
   - **Flaw — Unconditional Serialization (lines 299–383)**: Does **not** apply any adoption gate (`C1`/`C2`/`C3`) or R² floor; unconditionally serializes `adopted=True` and `evaluation_gate_passed=True` into all 4 `.joblib` artifacts despite `false_safe_rate = 0.4583` on classification and `R² = -2.4353` on regression.

### 1.2 Classifiers, Regressors, and Scoring/Ranking Modules
- **ML Classifiers & Regressors**: Implemented using `scikit-learn` (`v1.8.0` observed in `check-env`) in the training scripts above; wrapped for inference in `MLDetectorModel` (`services/ai-ml/detector/model.py`).
- **Rule-Based Cost Scorer (`services/ai-ml/opportunity/scorer_v1.py`, `detector/cost_model.py`) — VERIFIED**:
  - Uses analytical formulas (`n_eff`, `T_orig`, `T_cand`, `S_est`, `L_star`, `gain`) with micro-benchmarked constants from `services/ai-ml/detector/calibration.json` (calibrated 2026-10-31 on Windows-11 / Python 3.14.0: `c_l=1.716e-8`, `c_b=4.555e-8`, `c_h=8.134e-8`, `w=1.623e-8`).
  - Always outputs `score_kind="rule_based"`, `model_version="rules-v1"`.
- **Candidate Rankers (`services/ai-ml/ranking/scoring.py`, `ranking/ranker.py`, `ranking/gates.py`, `ranking/tiers.py`) — VERIFIED**:
  - Deterministic three-gate ranker (`safety_vetoed` -> `verification_passed` -> weighted utility `U - lambda_r * risk - lambda_c * complexity` with Tier ordering `measured > estimated > demo_only`). **Does not use any ML model**, and is **not called by `extension/python/bridge.py`** (only exposed via FastAPI `POST /rank` in `app/routers/rank.py`).

### 1.3 Feature Extraction Logic
1. **`services/analysis/language_adapters/python_adapter.py` (`PythonComplexityVisitor`, `FunctionMetadata.to_member1_feature_vector`) — VERIFIED**:
   - Extracts the 8 runtime AST metrics (`cyclomatic_complexity`, `loop_depth`, `has_nested_loops`, `repeated_calls_in_loop`, `large_alloc_in_loop`, `has_unsafe_eval`, `has_side_effects`, `loc`) per function.
   - Note: `has_side_effects` checks fixed call names (`open`, `read`, `write`, `print`, `close`, `remove`, `unlink`, `execute`, `fetchall`, `fetchone`, `select`, `query`, `commit`, `send`, `recv`, `connect`, `system`, `popen`).
2. **`services/ai-ml/features/extractor.py` (`FeatureExtractor`) — VERIFIED**:
   - Extracts an 18-field loop/container `FeatureVector` (`loop_depth`, `n_nested_loops`, `in_comprehension`, `n_lookups_static`, `container_kind`, `container_len_known`, `container_len`, `iter_len_known`, `iter_len`, `mutated_in_loop`, `shared_container`, `unknown_calls`, `simple_stmts`, `elements_hashable`, `query_type_known`, `cyclomatic_complexity`, `function_loc`, `has_tests_nearby`) using `ast` and optional `radon.complexity.cc_visit`.
   - Consumed by `tests/test_features_extractor.py`, NOT connected to `bridge.py` or `DetectorPipeline`.
3. **`services/ai-ml/features/runtime_features.py` (`ASTFeatureVisitor`, `extract_extended_feature_vector`) — VERIFIED**:
   - Extracts the 16 `EXTENDED_FEATURE_SCHEMA` (`runtime-v2`) features across `(original_code, candidate_code, pattern)` at module/file scope.
   - **Important inconsistency**: `PythonLanguageAdapter` computes the 8 features **per function** (`matched_fn`), whereas `extract_extended_feature_vector()` in `bridge.py:617` parses the **entire file** (`original_code=code`, `candidate_code=reconstructed.patched_source`), which includes helper functions, `main()`, and other unrelated functions in `loc`, `cyclomatic_complexity`, and `loop_depth`.

### 1.4 Model Artifacts on Disk & Actual Loadability
Verified via Python inspection of `D:\GreenCode-AI\services\ai-ml\`:
- `ml_models/detector.joblib` — **EXISTS** (`940,861` bytes, mtime `2026-11-22 20:47:15`). Dual bundle (`artifact_format="greencode-detector-artifact-v1"`, `model_role="dual_measurement_models"`, `feature_schema_version="runtime-v2"`, 16 features; contains `RandomForestClassifier` + `GradientBoostingRegressor`).
- `ml_models/opportunity_classifier.joblib` — **EXISTS** (`817,495` bytes). Standalone `RandomForestClassifier` (`runtime-v2`).
- `ml_models/benefit_regressor.joblib` — **EXISTS** (`126,234` bytes). Standalone `GradientBoostingRegressor` (`runtime-v2`, `artifact_format="greencode-regressor-artifact-v1"`).
- `models/ml_detector_v1.joblib` — **EXISTS** (`940,861` bytes). Exact mirror of `ml_models/detector.joblib`.
- `app/config.py:86` defaults `ml_model_path` to `"./models/ml_detector_v1.joblib"`, whereas `.env:59` overrides `ML_MODEL_PATH=./ml_models/detector.joblib`.

### 1.5 Runtime Model Loading, Prediction Logic & Schema Compatibility — **FAILED**
1. **Current Blocking Defect (`SyntaxError`) — FAILED**:
   - `services/ai-ml/detector/model.py` (mtime `2026-11-25 06:30:47`) contains unmerged duplicated code blocks:
     - Line 34: `RUNTIME_FEATURE_SCHEMA = (` followed immediately on line 35 by `APPROVED_SCHEMA_VERSIONS = ("runtime-ast-v1", "runtime-v2")` without closing parenthesis.
     - Lines 125–153: contradictory duplicate checks (`feature_schema_version != "runtime-ast-v1"` followed by `schema_ver not in APPROVED_SCHEMA_VERSIONS`).
     - Lines 172–173 & 214–224: duplicated `def predict_proba` signature and duplicated dimension check (`len(feature_vector) != len(RUNTIME_FEATURE_SCHEMA)` right before `_prepare_vector()`).
   - Verified by running `python extension/python/bridge.py --backend-path D:\GreenCode-AI check-env`:
     ```json
     "aiml": {"model_loaded": false, "regressor_loaded": false, "status": "AIML check error: '(' was never closed (model.py, line 34)"}
     ```
   - Verified by running `python -m pytest services/ai-ml/tests/test_measurement_aiml.py services/ai-ml/tests/test_detector.py`: both fail during pytest collection on `model.py` line 34.
2. **Schema & Vector Passing Incompatibility (`pipeline.py` + `model.py` + `bridge.py`) — FAILED**:
   - Even if `model.py` syntax were repaired, `DetectorPipeline.run()` (`pipeline.py:64`) calls `_to_feature_vector(features)`, which builds an **8-float list** from `CodeFeatureVector`.
   - `detector.joblib` uses `EXTENDED_FEATURE_SCHEMA` (**16 features**). `MLDetectorModel._prepare_vector()` (`model.py:187–189`) silently zero-pads indices 8–15 (`[0.0] * 8`) when given an 8-element list, feeding invalid zeroed `has_membership_test`, `candidate_loc`, `delta_loc`, and `pattern_code` into a classifier trained with non-zero values for those columns.
3. **Metric Discrepancy in Prior Documentation — VERIFIED**:
   - `AIML_IMPROVEMENT_REPORT.md` line 138 reports `Random Forest Classifier` held-out `Accuracy = 0.7727`. However, inspecting the serialized `detector.joblib` (`clf_metrics`) and `opportunity_classifier.joblib` (`metrics`) directly shows:
     `{'accuracy': 0.6818, 'precision': 0.2385, 'recall': 0.5417, 'f1': 0.3312, 'macro_f1': 0.5612, 'false_safe_rate': 0.4583, 'confusion_matrix': {'TN': 199, 'FP': 83, 'FN': 22, 'TP': 26}}` (`(199+26)/330 = 0.6818`).

---

## 2. Rule-Based Versus ML Functionality

### 2.1 Decisions Made Exclusively by Deterministic Rules (`VERIFIED`)
In the live VS Code extension pipeline (`extension/python/bridge.py:_analyze_code_content`):
1. **Bottleneck Candidate Discovery**:
   - `ListToSetDetector.detect(parsed)` (`services/analysis/detectors/list_to_set_detector.py`) detects `R-LOOP-LIST-MEMBERSHIP` via AST traversal.
   - Preflight rule matchers via `DemoProvider().generate_sync(...)` (`bridge.py:390–476`) detect `PY-INDEX-001`, `PY-EVENT-SET-001`, `PY-INVARIANT-HOIST-001`, `PY-CATEGORY-COUNT-001`, and `PY-DUPLICATE-SET-001`.
2. **Safety Vetoes & Uncertainty Principle**:
   - `SafetyChecker` (`services/analysis/detectors/safety_checker.py`) marks candidates `safe`, `uncertain`, or `unsafe` (checking mutations, aliases, unhashables, parameter/global origin).
   - `bridge.py:498` drops any finding with `finding.safety.status == "unsafe"`.
   - `detector/rules.py:29–52, 128–131` checks `rule_unsafe_eval` and `rule_side_effect`, short-circuiting `DetectorPipeline.run()` so ML cannot override safety vetoes.
3. **Initial Opportunity Scoring & Priority**:
   - `score_opportunity(finding, feature_vector)` (`services/ai-ml/opportunity/scorer_v1.py`) computes `opportunity_score` (0–100) and `bucket` (`High`/`Medium`/`Low`/`Hidden`) using the analytical cost model and fallback priors (`n=100`, `L=100`, `h=0.5` when evidence is absent).
   - `opp_dict["priority"]` in `bridge.py:648` (`"HIGH"` / `"MEDIUM"` / `"LOW"`) is set solely from `score.bucket`, **not** from ML output.
4. **Static Patch Verification**:
   - `verify_candidate_patch()` (`services/analysis/verification/__init__.py`) and `validate_candidate_guards()` (`services/ai-ml/generation/validators.py`) use strictly deterministic AST/diff/syntax checks.

### 2.2 Decisions Intended for ML Influence (`PARTIALLY VERIFIED` / Currently Inactive)
By code inspection (`bridge.py:590–631`, `detector/pipeline.py:58–89`):
1. **Confidence Elevation (`Model 1` via `DetectorPipeline.run()`)**:
   - Only executes when `rule_result.fired is True` **and** `rule_result.confidence < 0.6` (`_AMBIGUITY_THRESHOLD`).
   - Only sets `confidence_val = max(confidence_val, ml_prob)`. Thus ML can **raise** `confidence_val`, but can **never** suppress a rule-flagged false positive or elevate `priority` (`score.bucket` is computed before ML runs and never updated).
2. **Runtime Improvement Prediction (`Model 2` via `_pipeline.predict_benefit()`)**:
   - Computes `predicted_runtime_improvement_pct` and attaches it to `opp_dict` and `patch_dict` in `bridge.py:613–662`.
   - It does **not** filter, reorder, rank, or gate candidates in `bridge.py`, and **zero** TypeScript files in `extension/src/` read `predicted_runtime_improvement_pct`, `ml_confidence`, or `ml_confidence_kind`.

### 2.3 Can ML Independently Identify Optimization Opportunities? (`VERIFIED: NO`)
- **No.** In `detector/pipeline.py:59–63`:
  ```python
  if (
      rule_result.fired
      and rule_result.confidence < _AMBIGUITY_THRESHOLD
      and self._ml_model.is_loaded
  ):
  ```
  If no rule in `rules.py` fires (`rule_result.fired == False`), `DetectorPipeline.run()` returns `is_opportunity=False` without ever invoking `_ml_model.predict_proba()`. Furthermore, in `bridge.py`, candidate generation only runs over `findings` already discovered by `ListToSetDetector` and the `DemoProvider` rule preflights.

### 2.4 Are ML Predictions Active in Normal Execution Right Now? (`VERIFIED: NO`)
Executing `python extension/python/bridge.py --backend-path "D:\GreenCode-AI" analyze --file "demo/demo_2_loops/example_1.py"` on 2026-12-27 produced:
```text
WARNING __main__ DetectorPipeline unavailable (rule baseline active): '(' was never closed (model.py, line 34)
[GreenCode trace] aiml_status model_loaded=False pipeline_available=False
...
"confidence": 0.478673, "predicted_runtime_improvement_pct": null, ... "ml_confidence": null, "ml_confidence_kind": "rule_based"
```
**No ML predictions are active in normal execution today** because `model.py` raises a `SyntaxError` on import.

---

## 3. Dataset Audit

### 3.1 Inventory of Dataset Files (`VERIFIED`)
| File Path | Rows | Code Origin | Labels / Status |
|---|---|---|---|
| `services/ai-ml/evaluation/dataset/synthetic_dataset.csv` | 1,320 | 100% procedural Python templates (`generate_synthetic.py`, 24 `PY-MEM-001` families × 55 `(n, L)` pairs) | Unlabeled |
| `services/ai-ml/evaluation/dataset/dataset_labeled.csv` & `dataset.csv` | 1,320 | Same 1,320 synthetic snippets | Labeled by `label.py` / `eval_worker.py` (`y_opt`: 436 True / 884 False; `y_safe`: 1,114 True / 206 False) |
| `services/ai-ml/evaluation/dataset/real_mined_candidates.csv` | 96 | Real AST-mined snippets from `services/ai-ml` (`mine_real.py`) | **Unlabeled** (`adjudicated_label` is `NaN` for all 96 rows; no runtime benchmarks) |
| `services/ai-ml/evaluation/dataset/measurement_experiments_v1.csv` & `.jsonl` | 1,325 | **1,320** imported from `dataset_labeled.csv` (synthetic code) + **5** live `demo/` pairs (`demo_1_collections/example_1,2`, `demo_2_loops/example_1,2`, `demo_4_algorithms/example_1`) | `is_worthwhile_optimization`: 416 positive (`31.4%`), 909 negative; 0 duplicate `experiment_id`s |

### 3.2 How Labels Are Generated (`VERIFIED`)
1. **`dataset_labeled.csv` (`label.py` + `eval_worker.py`)**:
   - `y_safe`: Compiles `original_code` and `patched_code` via `exec()`, runs 200 randomized/edge-case test batches in a subprocess with a 5s timeout, checks identical return values and exception types.
   - `y_worth`: Runs 1 warmup + 15 timing iterations using `time.perf_counter()` in `eval_worker.py` and 1,000 bootstrap resamples. `y_worth = True` iff `median_speedup >= 1.25` and `ci_lower > 1.05`.
   - `y_opt = y_safe AND y_worth`.
2. **`measurement_experiments_v1.csv` (`benchmark_dataset_builder.py`)**:
   - For the 1,320 `dataset_labeled.csv` rows: `runtime_improvement_pct = round((1.0 - (1.0 / median_speedup)) * 100.0, 2)` (or `-100.0` when `median_speedup == 0.0` for the 206 `y_safe=False` rows). `is_worthwhile_optimization = 1` iff `(is_safe_variant and y_safe) and (runtime_improvement_pct >= 10.0) and (ci_lower > 1.0)`.
   - For the 5 `live_demo` rows: runs `verify_candidate_patch()` and `BenchmarkEngine.compare(orig_code, cand_code, iterations=5, warmup_runs=1)`, setting `is_worthwhile_optimization = 1` iff `verif_passed and is_valid and improvement_pct >= 10.0`.
3. **`train_runtime.py`**:
   - `_heuristic_label()` mirrors `detector/rules.py` — completely circular synthetic rule labels (`NOT` benchmark-derived).

### 3.3 Genuine vs. Synthetic Runtime Measurements (`VERIFIED`)
- **In `dataset_labeled.csv`**: Code is synthetic (`generate_synthetic.py`), while `median_speedup`, `ci_lower`, `ci_upper`, `y_safe`, and `y_worth` were empirically measured on Python 3 execution via `eval_worker.py`. However, raw `orig_times_ms` and `patched_times_ms` were discarded during labeling.
- **In `measurement_experiments_v1.csv` — CRITICAL DEFECT**:
  - For **1,320 of 1,325 rows**, `original_median_runtime_ms` and `candidate_median_runtime_ms` are **SYNTHETIC / FABRICATED** in `benchmark_dataset_builder.py:114–115`:
    ```python
    orig_med_ms = round(max(0.01, (n * L) * 0.0001), 3)
    cand_med_ms = round(orig_med_ms / max(0.05, median_speedup), 3)
    ```
  - Moreover, the clamping `max(0.05, median_speedup)` makes `cand_med_ms` inconsistent with `runtime_improvement_pct` (which uses unclamped `median_speedup`, reaching `-39,900.0%` when `median_speedup = 0.0025`).
  - For the **5 `live_demo` rows**, `original_median_runtime_ms` and `candidate_median_runtime_ms` ARE genuine `BenchmarkEngine.compare()` measurements, **but** `speedup_ci_lower` and `speedup_ci_upper` (`benchmark_dataset_builder.py:250–251`) are **fabricated ±5% constants** (`speedup * 0.95`, `speedup * 1.05`).
  - **206 failed/unsafe rows** (`y_safe=False`, `median_speedup=0.0` where timing never ran) are retained in regression training (`train_measurement_models.py`) with `runtime_improvement_pct = -100.0`, corrupting the regression target distribution (`std = 109.1%` on test set, `min = -39,900%` on full dataset).

### 3.4 Data Leakage & Family Separation Audit (`VERIFIED`)
1. **Family Separation**:
   - `train.py`: Sorts 24 families alphabetically (`[:18]` train = 990 rows, `[18:]` test = 330 rows). Grouped properly, though alphabetical split puts 4 of 6 test families in `fam_unsafe_*`, skewing test positive rate (`12.4%` vs `39.9%` train).
   - `train_runtime.py`: **LEAKAGE / NO GROUPING** — shuffles all 1,525 rows randomly (`80/20`), splitting functions from the same demo file across train and test.
   - `train_measurement_models.py`: Groups by `project_id`/`family_id` (`21` train families = 995 rows; `6` held-out test families = 330 rows).
2. **Feature Degeneracy & Target Leakage Analysis**:
   - `EXTENDED_FEATURE_SCHEMA` contains zero post-execution timings (`runtime`, `speedup`, `energy`), so there is no direct timing-target leakage.
   - However, across 1,325 rows of `measurement_experiments_v1.csv`, there are only **28 unique 16-feature vectors** (and only **8 unique vectors** across all 330 held-out test rows). **20 of 28 feature groups (1,183 / 1,325 rows = 89.3%) have conflicting ground-truth labels**, because `n`, `L`, `hit_rate`, element hashability, and mutation safety are omitted.
   - Consequently, for `live_demo` candidates (`demo_4_algorithms/example_1.py` `PY-MEM-001` actually regressed `-3.56%`: `49.7374ms -> 51.5099ms`), static AST features alone cannot predict speedup magnitude accurately, explaining `GradientBoostingRegressor` `R² = -2.4353` and `MAE = 127.64%`.

---

## 4. Benchmarking and Energy Audit

### 4.1 Source of Execution-Time Measurements (`VERIFIED`)
- **Engine**: `BenchmarkEngine` (`services/analysis/benchmarking/engine.py`), invoked via `services/analysis/cli.py benchmark` and `extension/python/bridge.py:cmd_benchmark_candidates`.
- **Harness (`_HARNESS_TEMPLATE`, lines 58–163)**:
  1. Writes snippet/file to a clean `tempfile.TemporaryDirectory`.
  2. Parses AST (`ast.parse`) and compiles bytecode (`compile(..., "exec")`) **once** before timing.
  3. Runs `warmup_runs` unmeasured iterations (default `1`).
  4. Runs `measured_runs` (default `5`) iterations wrapping `exec(compiled, ns)` with `time.perf_counter_ns()`, converting to milliseconds (`(t1 - t0) / 1_000_000.0`).
  5. Aggregates in `collector.py:compute_timing_stats()`: `mean_ms`, `median_ms`, `min_ms`, `max_ms`, `std_dev_ms`.

### 4.2 Source of Energy & Carbon Measurements — **PARTIALLY VERIFIED**
1. **Hardware Telemetry (`HardwareEnergyMonitor`, `services/analysis/benchmarking/collector.py:373–464`) — NOT CONNECTED AT RUNTIME**:
   - Supports **only Linux** Intel/AMD RAPL sysfs (`/sys/class/powercap/intel-rapl/intel-rapl:*`), package-level scope, handling counter wraparound via `max_energy_range_uj`. Returns `is_available = False` on Windows and macOS.
   - **Critical Finding**: `HardwareEnergyMonitor` is imported in `services/analysis/benchmarking/engine.py:41`, **but is never instantiated or called anywhere in `engine.py`, `cli.py`, or `bridge.py`**.
   - Direct hardware measurements (`status="measured"`, `method="measured"`) are only recorded if a caller explicitly passes CLI flags `--measured-joules`, `--orig-measured-joules`, or `--opt-measured-joules` (`cli.py:285–286`, `estimator.py:48–76`). `bridge.py:cmd_benchmark_candidates` never passes these flags.
2. **Model-Based Energy Estimation (`EnergyEstimator`, `services/analysis/energy/estimator.py:79–245`) — VERIFIED**:
   - Extension UI (`pythonService.ts:351–354`) passes configured `PowerModelConfig`: `cpu_tdp_watts=45.0`, `cpu_idle_watts=5.0`, `memory_power_watts_per_gb=0.3725`, and `grid_preset='US_EPA_EGRID_2022'` (`373.35 gCO2/kWh` from `services/analysis/energy/registry.py`).
   - Samples `ProcessResourceMonitor` (`collector.py:224–356`, `psutil` background thread polling every `5 ms` across process + recursive children).
   - Computes:
     - $P_{\text{cpu}} = P_{\text{idle}} + \min(1.0, \max(0.0, \text{cpu\%}/100)) \times (P_{\text{TDP}} - P_{\text{idle}})$
     - $P_{\text{ram}} = (\text{peak\_memory\_mb} / 1024.0) \times P_{\text{mem\_per\_gb}}$
     - $E_{\text{J}} = (P_{\text{cpu}} + P_{\text{ram}}) \times (\text{median\_ms} / 1000.0)$
     - Strictly outputs `status="estimated"`, `method="model_based"` (never `measured`).
   - **Verified Live Read-Only Run** (`bridge.py benchmark-candidates` on 2026-12-27): returned `status="completed"`, `is_valid_comparison=true`, `original`: `median_ms=17.8661, cpu_percent=86.51, peak_memory_mb=16.527, joules=0.70767644 (estimated/model_based)`, `optimized`: `median_ms=0.2660, cpu_percent=84.79, peak_memory_mb=16.559, joules=0.01035326`, `speedup=67.1658`, `energy_savings_joules=0.69732318`, `carbon_savings_gco2e=7.232e-05`.
   - **Caveat on Sampling Scope**: `ProcessResourceMonitor` samples `cpu_percent` and RSS across the *entire subprocess lifetime* (including warmup, imports, startup, and file I/O) and multiplies that average power by *single-iteration* `median_ms`. For fast scripts (`< 5 ms` total), `ProcessResourceMonitor` can collect zero samples and return `unavailable`.

### 4.3 Identical Inputs Check (`PARTIALLY VERIFIED`)
- **In `eval_worker.py` (Dataset Labeling)**: Verified identical — `run_benchmark()` constructs one `container` and `queries` list and passes fresh shallow copies `list(container)` with identical `queries` to both `orig_fn` and `patched_fn` (`eval_worker.py:173–181`).
- **In `BenchmarkEngine.compare()`**: Whole scripts are executed as standalone `original.py` and `optimized.py` files (`__main__`). Inputs are identical **only when the script generates deterministic inputs internally** (such as `demo/` files). For arbitrary user functions without a deterministic `__main__` entrypoint or with external file/random dependencies, `BenchmarkEngine` does not inject shared test harnesses or seeds.

### 4.4 Repeated Measurements & Uncertainty Handling (`PARTIALLY VERIFIED`)
- **BenchmarkEngine**: Runs `warmup=1`, `iterations=5`, computes `mean`, `median`, `min`, `max`, `std_dev` (`collector.py:359–370`). Uses `median_ms` to reduce outlier sensitivity. **Gap**: Does **not** compute confidence intervals, Mann-Whitney/Wilcoxon significance, or coefficient-of-variation noise gates; **`INCONCLUSIVE` status does not exist** anywhere in `services/` (checked via codebase scan).
- **`eval_worker.py`**: Runs 15 repetitions and 1,000-resample bootstrap 95% CI, requiring `median_speedup >= 1.25` and `ci_lower > 1.05`.

### 4.5 Hardcoded or Fabricated Energy Values Check (`VERIFIED` clean in runtime; `FAILED` in UI copy / dataset builder)
- **Extension TS & Energy Estimator**: Confirmed NO hardcoded `+3.42 J` or `0.00036 g CO2e` values remain in `extension/src/` or `services/analysis/energy/estimator.py`. Missing power models or unavailable CPU/RAM cleanly return `unavailable`.
- **Minor UI Text Discrepancy (`extension/src/diff/energySummary.ts:535`)**: Webview HTML narrative reads `"DDR4 specification default of 0.38 W/GB"` while the actual default sent by `pythonService.ts:353` and `estimator.py:44` is `0.3725 W/GB`.
- **Dataset Builder Fabrication**: As noted in §3.3, `benchmark_dataset_builder.py` synthesizes `orig_med_ms`/`cand_med_ms` for 1,320 rows and `ci_lower`/`ci_upper` (`±5%`) for live demo rows.

---

## 5. Candidate Optimization Audit

### 5.1 How Candidate Code Is Generated (`VERIFIED`)
1. **Preflight & Rule-Specific Rewrite (`bridge.py:390–547`)**:
   - `ListToSetDetector` identifies `R-LOOP-LIST-MEMBERSHIP` (`PY-MEM-001`), while `DemoProvider` probes 5 additional AST templates (`PY-INDEX-001`, `PY-EVENT-SET-001`, `PY-INVARIANT-HOIST-001`, `PY-CATEGORY-COUNT-001`, `PY-DUPLICATE-SET-001`).
   - **Important routing override (`bridge.py:526`)**: Whenever `provider == "demo"`, `mode == "mock"`, `"demo"` appears in the file path, or `pattern_id` is one of the 5 supported rule patterns, `bridge.py` executes `DemoProvider` **directly**, bypassing `GroqProvider` / `OllamaProvider` even when `.env` configures `GREENCODE_MODE=live` and `LLM_PROVIDER=groq`.
2. **LLM Generation (`app/routers/generate.py`, `generation/providers/groq.py`, `ollama.py`, `chain.py`)**:
   - Used for non-demo files matching `PY-MEM-001` when `GREENCODE_MODE=live`. Enforces strict JSON Schema (`candidate_code`, `explanation`) and rate limiting (`GROQ_TPM=8000`).

### 5.2 Correctness & Semantic Verification (`PARTIALLY VERIFIED`)
1. **Pre-generation & Gate 1 (`generation/validators.py:validate_candidate_guards`)**: Validates JSON schema, non-empty replacement, `ast.parse`, AST denylist (disallows new imports, `exec`, `eval`, `compile`, `__import__`, `os.system`, `subprocess`, `socket`, HTTP libraries, write-mode `open`), and strict 3-way diff bounds (`validate_diff_range`).
2. **Member 2 Verification (`services/analysis/verification/`)**:
   - `reconstruct_patch()` + `validate_patch()` verify snippet/full-file syntax, parameter name/kind signature preservation (excluding type annotations & defaults), dangerous constructs, and no new imports.
   - `run_tests_isolated()` (`runner.py`) supports running `--test-command` (e.g., `pytest`) in a sanitized temporary sandbox, **but `bridge.py` never passes `test_command`** in `_analyze_code_content` or `cmd_verify_candidate`. Thus **no dynamic semantic equivalence tests run before presenting or accepting candidates in VS Code**.
3. **Existing Test Suite Failures (`services/ai-ml/tests/test_extension_bridge.py` — FAILED)**:
   - Running `pytest` on 2026-12-27 revealed **4 failures** out of 39+ bridge tests (75 passed, 4 failed across `test_benchmarking.py`, `test_energy_estimation.py`, `test_extension_bridge.py`):
     - `test_unknown_parameter_hashability_is_withheld` failed: `bridge.py` returned `"status": "success"` for an `uncertain` parameter-list finding instead of `"warning"`.
     - `test_empty_or_unchanged_candidate_is_not_success` (2 parametrized cases) failed: `bridge.py` called `DemoProvider` directly on line 526/542 instead of respecting the monkeypatched `app.routers.generate.generate` when generating `PY-MEM-001`.
     - `test_unsafe_event_rule_is_reported_with_reason_and_no_candidate` failed: expected `"local range-built strings"` withholding message, got `"Provider demo returned an empty candidate."`.

### 5.3 Performance Improvement Calculation & Claim Support (`PARTIALLY VERIFIED`)
- `BenchmarkEngine.compare()` computes `speedup = orig_med / opt_med` and `time_improvement_percent = ((orig_med - opt_med) / orig_med) * 100.0` strictly when both subprocesses succeed.
- **Unverified / Misleading Pre-Benchmark Claims**:
  - `analyzeCurrentFile` and `scanWorkspace` emit `confidence` (`score.opportunity_score / 100.0` using assumed `n=100, L=100, h=0.5` priors) *before* any benchmark runs.
  - Because `DemoProvider` + `bridge.py` do not benchmark prior to presenting a candidate, a candidate can actually **regress** performance when benchmarked (observed in `measurement_experiments_v1.csv` row 1324: `demo_4_algorithms/example_1.py` `PY-MEM-001` slowed down from `49.7374ms` to `51.5099ms`, `-3.56%`).
  - **Test Summary Observed (2026-12-27)**:
    - `services/analysis/tests/`: **144 passed** (`test_benchmarking.py`, `test_energy_estimation.py`, `test_cli.py`, `test_list_to_set_detector.py`, `test_location_mapper.py`, `test_pipeline_integration.py`, `test_python_adapter.py`, `test_verification.py`).
    - `services/ai-ml/tests/`: `test_scorer_v1.py`, `test_cost_model.py`, `test_ranking_v2.py`, `test_dataset.py` (**117 passed**); `test_measurement_aiml.py` & `test_detector.py` (**FAILED collection**, `SyntaxError` in `model.py`); `test_extension_bridge.py` (**4 failed**).

---

## 6. Recommended Technically Sound ML Architecture

To replace circular heuristic learning and degenerate feature collapse with genuine predictive ML:

### 6.1 Genuine Paired Benchmark Dataset (`measurement-experiment-v2`)
1. **Strict Provenance Separation**:
   - Never back-calculate `orig_med_ms` from `n * L` or hardcode `ci_lower = speedup * 0.95`.
   - Extend `eval_worker.py` / `label.py` to persist raw timing arrays (`orig_times_ms`, `opt_times_ms`, `orig_median_ms`, `opt_median_ms`, `orig_iqr_ms`, `opt_iqr_ms`, `bootstrap_ci_lower`, `bootstrap_ci_upper`).
   - Collect real-world Python loop+lookup, nested-scan, and hoisting benchmarks across diverse repositories (e.g., from `real_mined_candidates.csv` + curated benchmark drivers at multiple workload scales $N$) using `BenchmarkEngine.compare(iterations=15, warmup_runs=3)` and dynamic test verification (`run_tests_isolated`).
   - Record provenance flag `code_source`: `"real_benchmark"` vs `"synthetic_parametric"`, keeping synthetic data strictly separated in reporting and ablation tests.
2. **Exclude Invalid / Failed Runs from Regression**:
   - Keep failed/unsafe/unverified runs as **negative class (`0`)** in Classification, OR handle safety deterministically upstream and train the Classifier on **verified & safe** candidates to answer: *"Will this safe candidate produce a statistically significant $\ge 15\%$ speedup?"*
   - Train the Regression model **strictly on verified, valid comparison pairs** (`verification_passed=True and is_valid_comparison=True`), transforming heavy-tailed ratios into a bounded, symmetric target such as **log-speedup** $y_{\text{reg}} = \log_2(\text{orig\_ms} / \text{cand\_ms})$ (where $0$ = no change, $+1$ = $2\times$ faster, $-1$ = $2\times$ slower), avoiding $-39,900\%$ outlier explosions!

### 6.2 Leakage-Resistant Feature Engineering (`runtime-v3`)
Every example needs BOTH static code/AST transformation features AND workload context (never post-execution outcomes):
1. **Original + Candidate AST Features**: Loop depth, nested loop count, cyclomatic complexity, LOC, in-loop membership test count, in-loop lookup container kind (`list`, `dict`, `set`, `str`, `tuple`, `unknown`), `elements_hashable`, `mutated_in_loop`, `shared_container`, `unknown_calls_in_loop`, `simple_stmts_in_loop`.
2. **AST Diff / Transformation Features**: `delta_loc`, `delta_complexity`, `delta_loop_depth`, `added_set_ctor`, `added_dict_ctor`, `hoisted_expr_count`, `pattern_code`.
3. **Workload Scale Proxies (Zero-Leakage)**: Statically inferred `container_len` (`int` or `None` + `container_len_known`), statically inferred `iter_len` (e.g., `range(5000)` -> `5000`), and log-scaled features $\log_2(1 + n_{\text{est}})$, $\log_2(1 + L_{\text{est}})$, and interaction $\log_2(1 + n_{\text{est}} \cdot L_{\text{est}})$ (missingness indicators preserved).
   - Resolving $n$ and $L$ from AST literals/ranges (partially already implemented in `services/ai-ml/features/extractor.py`) breaks the 1,183-row label collision where `n=3, L=1` and `n=10000, L=10000` shared identical vectors!

### 6.3 Two-Model Design & Safety Separation
- **Deterministic Layer (Unchanged Authority)**: Safety vetoes (`SafetyChecker`, `rules.py`, `validate_candidate_guards`, `verify_candidate_patch`) execute deterministically; ML never overrides unsafe/unverified findings.
- **Model 1 — Optimization Worthwhile Classifier (`CalibratedClassifierCV` over `HistGradientBoostingClassifier` / `RandomForestClassifier`)**:
  - Target: `is_worthwhile = 1` iff `y_safe and is_valid_comparison and ci_lower > 1.05 and speedup >= 1.25`.
  - Calibrated probabilities (`CalibratedClassifierCV` with `GroupKFold`) used alongside rule signals to suppress low-gain candidates (reducing False Positives) rather than blindly `max()`-ing confidence upward.
- **Model 2 — Runtime Improvement Regressor (`HistGradientBoostingRegressor` / `RandomForestRegressor` predicting $\log_2(\text{speedup})$ + quantile bounds)**:
  - Trained with `loss="squared_error"` on $\log_2(\text{speedup})$ plus quantile models (`loss="quantile"`, $\alpha \in \{0.1, 0.9\}$) for 80% prediction intervals; converted back to `predicted_speedup = 2^y_hat` and `predicted_runtime_improvement_pct = (1 - 2^{-y_hat}) * 100`.
  - Flags predicted regressions (`predicted_speedup < 1.0`) and sorts candidate priority before expensive benchmarking.

### 6.4 Leakage-Resistant Validation & Defensible Metrics
- **Splitting**: Strictly `GroupKFold(n_splits=5)` / `StratifiedGroupKFold` grouped by `source_project_id` / `family_id` on training data for hyperparameter search; untouched held-out `test_families` / `real_mined` benchmarks for final evaluation.
- **Classification Metrics**: PR-AUC, ROC-AUC, Macro-F1, Precision, Recall, False Safe Rate (`FN/(FN+TP)`), Brier Score / Expected Calibration Error (ECE), Confusion Matrix, McNemar test + paired bootstrap CI vs. `rules.py` + `scorer_v1.py`.
- **Regression Metrics**: $\log_2$-MAE, $\log_2$-RMSE, Spearman rank correlation ($\rho$), $R^2$ on $\log_2(\text{speedup})$, regression-detection Precision/Recall (correctly catching `speedup < 1.0`), and stratified error by workload size bucket ($n \le 10$, $10 < n \le 300$, $n > 300$).
- **Strict Adoption Gate**: Serialize `adopted=True` **only** if held-out metrics beat baseline thresholds (`dF1 >= 0.03` with `bootstrap_lower > 0` for Classifier; Spearman $\rho > 0.3$ and $R^2 > 0$ on $\log_2(\text{speedup})$ for Regressor). Otherwise serialize `adopted=False` or retain rule fallback honestly.

---

## 7. Exact Files Requiring Modification in a Future Implementation

| File Path | Required Change (Future Implementation Scope) |
|---|---|
| `services/ai-ml/detector/model.py` | Fix `SyntaxError` on line 34 and remove duplicate merged blocks; enforce strict `feature_schema` matching without zero-padding 8-to-16 mismatches; support optional calibrated probability and regression interval outputs. |
| `services/ai-ml/detector/pipeline.py` | Remove duplicate docstring; decouple ML execution from `_AMBIGUITY_THRESHOLD` restriction or supply full `runtime-v3` features cleanly to Classifier + Regressor. |
| `services/ai-ml/features/runtime_features.py` | Extract **function-scoped** AST features (not file-wide) and merge static container/loop length estimators (`container_len`, `iter_len`, `mutated_in_loop`, `elements_hashable`) from `features/extractor.py` into `runtime-v3`. |
| `services/ai-ml/evaluation/dataset/eval_worker.py` & `label.py` | Output and persist raw execution timing statistics (`orig_median_ms`, `patched_median_ms`, `orig_iqr_ms`, `patched_iqr_ms`) alongside `median_speedup` and bootstrap CI. |
| `services/ai-ml/evaluation/dataset/benchmark_dataset_builder.py` | Remove synthetic `(n * L) * 0.0001` timing synthesis and hardcoded `0.95`/`1.05` CI multipliers; record real `BenchmarkEngine` / `eval_worker` timing stats and `code_source` provenance; annotate/benchmark `real_mined_candidates.csv` via test harnesses. |
| `services/ai-ml/detector/train_measurement_models.py` | Train Classifier on worthwhile/verified outcome and Regressor on valid-pair $\log_2(\text{speedup})$ + quantiles with `StratifiedGroupKFold`; re-enable strict adoption gates before setting `adopted=True`. |
| `extension/python/bridge.py` | Pass full function-scoped `runtime-v3` feature dicts into Classifier & Regressor; fix `test_extension_bridge.py` regressions (e.g., respect `GREENCODE_MODE`/router mocking and uncertain hashability withholding); optionally wire `run_tests_isolated` when project tests exist. |
| `extension/src/contracts/types.ts` & `extension/src/diff/` (`diffManager.ts`, `energySummary.ts`, `optimizationCodeLensProvider.ts`) | Add optional `ml_confidence`, `ml_confidence_kind`, and `predicted_runtime_improvement_pct` fields cleanly (labeled explicitly as `Predicted` vs measured/estimated benchmark outputs); align `0.38 W/GB` narrative text in `energySummary.ts:535` with `0.3725 W/GB`. |
| `services/analysis/benchmarking/engine.py` | Optionally wire `HardwareEnergyMonitor` (Linux RAPL / supported counters) when available and add benchmark noise/CV dispersion metadata (without altering existing `EnergyEstimator` semantics or fabricating Windows counters). |
| `services/ai-ml/tests/test_measurement_aiml.py` & `tests/test_detector.py` | Add unit tests for `runtime-v3` features (including static `n`/`L` extraction), $\log_2(\text{speedup})$ target calculation, schema mismatch rejection, regression gate checks, and leakage checks. |
