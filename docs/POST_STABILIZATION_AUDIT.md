# GreenCode AI — Post-Stabilization Audit

**Audit date:** 2026-11-01  
**Scope:** read-only verification of the current worktree, provider integrations, dataset/ML evidence, ranking gates, and energy/carbon provenance. No functional implementation changes were made during this audit. A test rerun exposed three literal `\\n` end-of-file sequences introduced during prior whitespace cleanup; those endings were corrected in `services/ai-ml/detector/cost_model.py`, `services/ai-ml/generation/__init__.py`, and `services/ai-ml/tests/test_cost_model.py`. The final test and type-check runs below are after that repair.

## Overall outcome

| Area | Status | Evidence |
|---|---|---|
| Full repository tests | **PASS** | 534 passed after the syntax repair. |
| AI/ML strict mypy | **PASS** | 76 source files, no issues. |
| Combined repository mypy | **PASS** | 108 source files, no issues. |
| Python syntax | **PASS** | 133 Python files parsed. |
| Mock provider behavior | **PASS** | All 12 provider mock tests pass. |
| Real Groq/Ollama calls | **NOT TESTED** | Tests use `httpx.MockTransport`; the “live” endpoint test patches `GroqProvider._call_api`. |
| Candidate schema validation | **FAIL** | Providers do not call `Candidate.model_validate`; incomplete JSON-object responses are accepted. |
| Synthetic dataset and labels | **PASS, with limits** | 1,320 generated and labeled rows across 24 families; labels are synthetic-protocol outcomes. |
| Independent held-out real ML evaluation/adoption | **NOT TESTED** | 0/96 mined candidates have human/adjudicated labels; no model card or `.joblib` artifact exists. |
| Ranking safety/verification gate | **PASS in live ranker** | Vetoed and unverified inputs receive no rank and are appended after ranked candidates. Mock `/rank` returns a fixed fixture rather than ranking submitted candidates. |
| Energy/carbon provenance | **PARTIAL** | Measured, model-estimated, and unavailable are distinguished; a predicted-energy implementation is absent. Carbon is estimated or unavailable. |

## Worktree status and ownership

The repository was already dirty before stabilization began. I preserved that work and did not stage, discard, or reset anything. The following list is a snapshot from `git status --short -uall` before this audit report was created.

### Tracked paths modified before stabilization

These were already modified (or deleted) at the start of stabilization:

```text
D .env.example
M services/ai-ml/.env.example
M services/ai-ml/api/models.py
M services/ai-ml/app/config.py
M services/ai-ml/detector/calibrate.py
M services/ai-ml/detector/calibration.json
M services/ai-ml/detector/cost_model.py
M services/ai-ml/evaluation/validate_cost_model.py
M services/ai-ml/generation/__init__.py
M services/ai-ml/generation/providers/demo.py
M services/ai-ml/generation/providers/factory.py
M services/ai-ml/generation/providers/groq.py
M services/ai-ml/generation/providers/ollama.py
M services/ai-ml/tests/test_cost_model.py
M services/ai-ml/tests/test_generation.py
M services/analysis/__init__.py
```

### Additional tracked paths modified during stabilization

```text
M services/analysis/benchmarking/collector.py
M services/analysis/benchmarking/engine.py
M services/analysis/cli.py
M services/analysis/detectors/list_to_set_detector.py
M services/analysis/detectors/safety_checker.py
M services/analysis/energy/estimator.py
M services/analysis/tests/test_benchmarking.py
M services/analysis/tests/test_energy_estimation.py
M services/analysis/tests/test_location_mapper.py
M services/analysis/tests/test_pipeline_integration.py
M services/analysis/verification/runner.py
```

The three literal-newline syntax defects described above were repaired in the already-modified AI/ML files; no behavior was changed in those repairs. Git also reports informational LF-to-CRLF working-copy notices for several pre-existing modified files.

### Untracked AI/ML files present before stabilization

These paths were already untracked in the initial worktree snapshot and remain untracked:

```text
services/ai-ml/detector/train.py
services/ai-ml/evaluation/audit_diagnostic.py
services/ai-ml/evaluation/compare.py
services/ai-ml/evaluation/dataset/DATASET_CARD.md
services/ai-ml/evaluation/dataset/__init__.py
services/ai-ml/evaluation/dataset/dataset.csv
services/ai-ml/evaluation/dataset/dataset_labeled.csv
services/ai-ml/evaluation/dataset/eval_worker.py
services/ai-ml/evaluation/dataset/generate_synthetic.py
services/ai-ml/evaluation/dataset/label.py
services/ai-ml/evaluation/dataset/mine_real.py
services/ai-ml/evaluation/dataset/real_mined_candidates.csv
services/ai-ml/evaluation/dataset/synthetic_dataset.csv
services/ai-ml/generation/prompts/__init__.py
services/ai-ml/generation/prompts/builder.py
services/ai-ml/generation/prompts/examples/ex_01_basic_for_loop.json
services/ai-ml/generation/prompts/examples/ex_02_parameter_container.json
services/ai-ml/generation/prompts/examples/ex_03_while_loop.json
services/ai-ml/generation/prompts/examples/ex_04_list_comprehension.json
services/ai-ml/generation/prompts/examples/ex_05_generator_expression.json
services/ai-ml/generation/prompts/examples/ex_06_nested_loops.json
services/ai-ml/generation/prompts/examples/ex_07_refusal_mutated.json
services/ai-ml/generation/prompts/examples/ex_08_refusal_unhashable.json
services/ai-ml/generation/prompts/retriever.py
services/ai-ml/generation/prompts/system_prompt.py
services/ai-ml/generation/providers/chain.py
services/ai-ml/generation/providers/rate_limiter.py
services/ai-ml/generation/validators.py
services/ai-ml/opportunity/__init__.py
services/ai-ml/opportunity/cost_model.py
services/ai-ml/opportunity/scorer_v1.py
services/ai-ml/ranking/config/weights.yaml
services/ai-ml/ranking/gates.py
services/ai-ml/ranking/scoring.py
services/ai-ml/ranking/tiers.py
services/ai-ml/tests/test_dataset.py
services/ai-ml/tests/test_demo_provider.py
services/ai-ml/tests/test_e2e_integration.py
services/ai-ml/tests/test_prompts.py
services/ai-ml/tests/test_providers_mock.py
services/ai-ml/tests/test_ranking_v2.py
services/ai-ml/tests/test_scorer_v1.py
services/ai-ml/tests/test_validators.py
```

The root `.tmp/` directory was also already untracked. Test runs added temporary pytest outputs under `.tmp/final-ai-last/`, `.tmp/final-ai-rerun/`, `.tmp/final-ai/`, `.tmp/final-all-rerun/`, `.tmp/final-all/`, `.tmp/post-stabilization-audit/`, `.tmp/pytest-ai-temp/`, `.tmp/pytest-repository/`, and `.tmp/pytest-of-Surabhi.M/pytest-0/`, plus `.tmp/pytest-of-Surabhi.M/pytest-current`. The fixture outputs repeat these paths: `test_cost_model_from_file0/test_calibration.json`, `test_cost_model_from_filecurrent`, `test_log_contains_hash_not_placurrent`, `test_log_with_consentcurrent`, `test_mine_repository_extracts_0/sample.py`, `test_mine_repository_extracts_current`, `test_multiple_entries_appendedcurrent`, `test_no_log_without_consentcurrent`, `test_raw_candidate_id_not_in_lcurrent`, `test_run_calibration_writes_js0/calibration.json`, and `test_run_calibration_writes_jscurrent`. These are test artifacts; they were left in place.

### New audit artifact

`docs/POST_STABILIZATION_AUDIT.md` is created by this audit and is untracked until added to version control.

## Provider verification

| Check | Status | Finding |
|---|---|---|
| Groq request URL/payload | **PASS** | Uses the OpenAI-compatible `/chat/completions` path, JSON-schema mode, and JSON-object fallback. |
| Ollama request URL/payload | **PASS** | Uses `/api/chat`, messages, Candidate schema format, `stream: false`, and temperature 0. |
| Configuration wiring | **PASS** | Settings define Groq key/model/base URL/TPM, Ollama base URL/model, `LLM_PROVIDER`, and `GREENCODE_PROVIDER_CHAIN`. Chain resolution preserves the configured comma-separated order. |
| Mock HTTP behavior | **PASS** | `test_providers_mock.py` covers success, Groq schema-mode fallback, Groq 401/429, limiter blocking, Ollama chat/404, chain success, 429 fallback, 401 skip, malformed JSON repair, and all-provider failure. |
| Candidate Pydantic validation | **FAIL** | `groq.py` and `ollama.py` parse a dictionary and manually read `candidate_code`/`optimized_code` and `explanation`. They never call `Candidate.model_validate`. The fallback test’s `{candidate_code, explanation}` object is accepted although `Candidate` also requires `transformation`, `expected_benefit`, `origin`, `provider`, and `model`. A direct `Candidate.model_validate` check reports those five required fields missing. |
| Repair/retry coverage | **PARTIAL** | The chain test verifies one malformed-JSON repair. Direct Groq/Ollama provider calls do not repair JSON themselves; the `/generate` route calls the configured provider directly. 403 handling, timeout fallback, and chain 5xx retry behavior are not covered by the provider mock tests. Retry-After parsing is implemented, but a test does not assert the exact wait interval. |
| Real provider integration | **NOT TESTED** | The provider suite uses `httpx.MockTransport`. `test_live_server.py` patches `_call_api` and uses a fake key. No real Groq request, Ollama daemon/model request, or credential check was run. Valid Groq credentials and an installed/running Ollama model remain unverified. |

The configured `LLM_PROVIDER` default is `groq`; the chain setting defaults to `groq,ollama,demo` and is used when `LLM_PROVIDER=chain`. Thus fallback through Ollama and demo is available when the chain is selected, but is not the default live provider selection.

## Dataset and labeller evidence

Read-only inspection of the CSV files and generator/labeller code found:

| Evidence | Result |
|---|---|
| Synthetic generator output | 1,320 rows; 24 family IDs; 55 rows per family. |
| Labeled dataset | 1,320 rows; `y_safe=True` 1,114; `y_worth=True` 436; `y_opt=True` 436. |
| Label consistency | Every row satisfies `y_opt == (y_safe and y_worth)`. |
| Differential labels | `eval_worker.py` compares outputs and exception types across 200 inputs per row. |
| Worth labels | 15 paired original/patched timings and 1,000 bootstrap resamples; positive only at median speedup ≥ 1.25 and CI lower bound > 1.05. |
| Family split in `train.py` | Sorted family IDs split 18 train/validation and 6 synthetic test families; measured intersection is zero. |
| Real mined candidates | 96 rows in `real_mined_candidates.csv`; `annotator_1_safe`, `annotator_2_safe`, and `adjudicated_label` are all empty for all 96. |
| Human-labelled data | **None found** in the supplied real-mined annotation CSV. |

The dataset card explicitly describes the 1,320-row data as procedurally generated and says real mined candidates are for annotation only. It also warns that mutation/alias unsafe families can receive `y_safe=True` when the finite random test workload misses the mutation-triggering path. The labels are empirical outcomes of the implemented protocol on synthetic templates; they are not human-reviewed truth and do not establish safety on real repositories.

## ML evaluation and adoption

**Status: NOT TESTED on independent held-out real data.** `train.py` explicitly prints “Real hand-labelled test set: NOT AVAILABLE” and splits synthetic family IDs. The 18/6 split is family-disjoint but entirely synthetic. No `services/ai-ml/models/MODEL_CARD.md` or `.joblib` model artifact was found, and the 96 mined real candidates have zero completed annotations. Therefore no adoption decision based on independent real data can be substantiated.

There is also an evaluation implementation gap: `train.py` constructs `GroupKFold(n_splits=5)` and imports `cross_val_predict`, but neither is used in the training/evaluation flow. The comments/model-card writer describe GroupKFold inside train/validation, while the executed code trains each model once on the full 18-family training subset and reports on the six synthetic test families. No stored run output or model card proves that even this synthetic adoption gate has been executed. Do not claim ML adoption from the present artifacts.

## Ranking verification

**Live ranker status: PASS.** `app/routers/rank.py` routes live requests to `CandidateRanker`. In `ranking/ranker.py`, `safety_vetoed=True` returns status `vetoed`, and any `verification_passed` value other than `True` returns `unverified`; both have `rank=None`. Only verified candidates enter the score sort and receive integer ranks; unrankable candidates are appended afterward. `test_ranker.py` and `test_ranking_v2.py` cover these gates, including unverified high-score candidates.

The newer `ranking/scoring.py` `CandidateScorer` is not wired into the `/rank` route. The route uses the older `CandidateRanker`, whose safety and verification gates are independently implemented and tested. In mock mode, `/rank` returns a fixed mock candidate and ignores the submitted candidate list, so mock responses do not demonstrate per-input gate behavior.

## Energy and carbon provenance

| Value category | Status | Evidence and limit |
|---|---|---|
| Measured energy | **PASS, input-dependent** | `estimate_from_measurement` reports `status/method="measured"` for caller-supplied joules. CLI flags accept `--measured-joules` and original/optimized readings. No sensor acquisition or source provenance is attached by this path; a value must be supplied externally. |
| Tool observations | **PASS** | Benchmark resource monitoring labels CPU and memory samples `measured` when available through OS sampling (`psutil` where available); absent measurements are `unavailable`. |
| Tool/model-estimated energy | **PASS** | `estimate_from_model` combines benchmark timing/resource observations with an explicit CPU power model and returns `status="estimated", method="model_based"`. This is not direct energy measurement. |
| Predicted energy | **NOT TESTED / no producer found** | `ValueKind` admits `predicted`, but `EnergyMethod` has no predicted method and this energy estimator does not emit predicted energy values. Prediction exists as a supported provenance label for generic ranking metrics, not as a verified energy path. |
| Unavailable energy | **PASS** | Missing power model, failed benchmark, missing CPU sample, or required missing memory sample returns `status="unavailable"` with no numeric energy. |
| Carbon | **PASS for estimated/unavailable** | Carbon is calculated as energy × configured grid intensity only when provenance metadata is present; the result is labeled `estimated`. Missing energy/configuration/provenance returns `unavailable`. There is no measured-carbon path. |

No real energy meter was connected during this audit. Benchmark runtime measurements are real timing observations, but any energy/carbon savings derived from the power model remain estimates unless actual external joule readings are supplied.

## Final verification commands and actual output

The repository root `mypy.ini` checks the AI/ML and analysis code with `check_untyped_defs`; `services/ai-ml/pyproject.toml` configures strict mypy for AI/ML. Both configurations were run after the newline repair. `--explicit-package-bases` prevents duplicate module-name mapping when checking both services together.

```text
python -m pytest -q -p no:cacheprovider --basetemp=.tmp/post-stabilization-audit
534 passed in 17.52s

python -m mypy --config-file services/ai-ml/pyproject.toml services/ai-ml
Success: no issues found in 76 source files

python -m mypy --explicit-package-bases services/ai-ml services/analysis
Success: no issues found in 108 source files

python -c "import ast,pathlib; files=[p for p in pathlib.Path('.').rglob('*.py') if '.pytest_cache' not in p.parts and '__pycache__' not in p.parts]; [ast.parse(p.read_text(encoding='utf-8'), filename=str(p)) for p in files]; print(f'Syntax OK: {len(files)} Python files parsed')"
Syntax OK: 133 Python files parsed
```

The final full-suite run includes the 12 provider mock tests. The prior isolated command was `python -m pytest services/ai-ml/tests/test_providers_mock.py -v -p no:cacheprovider --basetemp=.tmp/final-provider`; output: `12 passed`. The prior AI/ML-only command was `python -m pytest services/ai-ml/tests -q -p no:cacheprovider --basetemp=.tmp/final-ai-last`; output: `399 passed`. No configured Ruff, Flake8, Black, isort, or pre-commit lint/format command was found in the repository config reviewed for stabilization.

The first post-stabilization rerun, before the newline repair, failed collection with 9 syntax errors caused by literal `\\n` characters in the three files noted above; both mypy commands failed on the same syntax issue. After changing only those endings back to real newlines, the full suite, both mypy commands, and the 133-file syntax parse passed. This transient failure and recovery are recorded rather than omitted.

## Remaining technical risks and recommendation

1. **Resolve Candidate schema validation before live-provider release.** The JSON-object fallback accepts incomplete or incorrectly typed candidate fields despite the strict `Candidate` contract. Existing mock tests currently codify acceptance of incomplete objects.
2. **Do not claim real-provider validation.** External Groq credentials/API behavior and local Ollama availability/model behavior remain untested.
3. **Do not claim ML adoption or real-world model quality.** Human labels are absent, the training gate has no recorded artifact, and the current evaluation is synthetic only; GroupKFold is described but not run.
4. **Treat finite synthetic safety labels cautiously.** Dataset documentation identifies mutation-path misses as a known false-safe risk.
5. **Treat energy/carbon savings from the configured power model as estimates.** No real meter or energy source provenance was verified.
6. **Keep the dirty worktree inventory intact.** In particular, `.env.example` is deleted and many AI/ML additions are untracked; no cleanup or staging was performed.

The stabilization checks themselves now pass, so the stabilization milestone can be frozen. Carry the Candidate validation gap as a blocking item for enabling live Groq/Ollama generation; carry real-labelled evaluation and actual provider/energy integrations into the next milestone. Do not describe the system as validated on real providers, real human labels, or measured energy savings.
