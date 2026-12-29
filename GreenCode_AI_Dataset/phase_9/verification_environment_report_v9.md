# Phase 9 verification environment report

## Supported Python and repository evidence

Python **3.14.0** was used. `services/ai-ml/pyproject.toml` declares `requires-python = ">=3.11"` and does not cap the upper version. Its mypy target is 3.11, which is a type-check target rather than a runtime ceiling. Existing benchmark result metadata also records Python 3.14.0. No `.python-version`, tox config, setup.py/setup.cfg Python pin, or CI workflow selecting a different runtime was present in the repository inventory. The root `requirements.txt` has no Hypothesis entry. `GreenCode_AI_Dataset/BENCHMARKING.md` explicitly instructs installing Hypothesis separately; the canonical verifier imports Hypothesis at module import time.

Python 3.14 is therefore within the declared support range. The earlier failure was a missing isolated dependency, not evidence that 3.14 is unsupported.

## Isolated environment

Created only under `GreenCode_AI_Dataset/phase_9/.venv_verify/`. No global interpreter, production source, dependency file, or lockfile was changed.

Commands used (PowerShell from repository root):

```powershell
python -m venv GreenCode_AI_Dataset/phase_9/.venv_verify
GreenCode_AI_Dataset/phase_9/.venv_verify/Scripts/python.exe -m pip install "hypothesis" "pydantic>=2.7.0" "pytest>=8.2.0"
GreenCode_AI_Dataset/phase_9/.venv_verify/Scripts/python.exe -m pip install "psutil>=5.8.0" "pytest-asyncio>=0.23.0"
```

The second install supplied the process-tree helper in root `requirements.txt` and async pytest plugin in the service dev extras. The first install attempt was blocked by sandbox networking; the same install then succeeded with network permission into the Phase 9 venv only.

Installed versions:

| Package | Version |
|---|---:|
| Python | 3.14.0 |
| hypothesis | 6.179.0 |
| pydantic | 2.14.4 |
| pydantic-core | 2.50.5 |
| psutil | 7.2.2 |
| pytest | 9.2.0 |
| pytest-asyncio | 1.5.0 |
| sortedcontainers | 2.4.0 |

Other transitive versions are captured by the environment’s `pip freeze`; no project dependency file was written or updated.

## Test results

- Canonical static and dynamic verification module tests: `python -m pytest -p no:cacheprovider services/analysis/tests/test_verification.py -q` — **32 passed**. The initial run before installing `psutil` had 31 passed and one timeout cleanup failure; after adding the declared process-tree dependency, the full suite passed.
- Phase 9 adapter tests: `python -m pytest -p no:cacheprovider GreenCode_AI_Dataset/phase_9/tests/test_phase9_pipeline.py -q` — **4 passed**.
- Hypothesis import check succeeded and reported version 6.179.0.

## Existing candidate verification

Only two generated attempts were eligible: their source, contract, and candidate SHA-256 values match current frozen records, and neither attempt is listed in the invalidation ledger. Both records refer to the same deterministic candidate bytes and same family; they count as two attempt records, **not two independent variants or families**. Four early attempts were excluded as invalidated. Pattern-rejected attempts had no candidate to verify.

Both eligible attempts passed the unchanged canonical `verify_candidates.worker` through the Phase 9 family-aware subprocess adapter:

- Exact function name and arguments matched.
- Static validator: passed.
- Deterministic edge cases plus **500 seeded generated cases**: 503 total, zero failures, zero review-only differences.
- Hypothesis: no failure in up to **1,500 examples**.
- Worker subprocess timeout: 180 seconds; worker completed.
- Source, contract, and candidate hashes were recorded and matched the immutable attempt.

Results are in `verification_environment_results_v9_rerun.jsonl`. Earlier `verification_environment_results_v9.jsonl` records are preserved; those first used an adapter placeholder for seeded random cases that repeated an empty argument tuple. The family-aware random builder was corrected, and the results above come from the rerun using real deterministic workload-builder cases. No candidate implementation was edited or regenerated.

Static checks, canonical return/exception/argument-state/stdout behavior comparison, property execution, subprocess isolation, and timeout gates remain active. Benchmarking was not run, so no performance label was created.

## Remaining blockers

- Only `P9_LTS_001` has a provider-generated candidate. Its two eligible attempt records are duplicate bytes from the same family, not independent evidence.
- Existing canonical prompt recipes still do not match the nested-loop, loop-invariant, and repeated-lookup contracts. They remain safely blocked at preflight.
- No benchmark observations were collected. Correctness passing is not a performance result.

## Files created or modified

Created within `GreenCode_AI_Dataset/phase_9/`:

- `.venv_verify/` — isolated Python environment and installed packages.
- `verify_existing_phase9.py` — read-only hash gate and canonical-worker adapter for existing attempts.
- `verification_environment_results_v9.jsonl` — initial verifier results, retained to show adapter evolution.
- `verification_environment_results_v9_rerun.jsonl` — results from the corrected seeded-random adapter.
- `_verify_spec_<attempt_id>.json` — exact family edge inputs and source/candidate paths supplied to each canonical worker subprocess.
- `verification_environment_report_v9.md` — this report.

Modified within Phase 9:

- `_verify_child.py` — changed its Phase 9 `SPECS.random` adapter from repeated empty tuples to deterministic, seeded cases from each family’s workload builder.

No candidate/source/contract files, attempt ledger, invalidation ledger, canonical verifier or generation code, Phase 8 files, v3/v4 datasets, model artifacts, production code, or dependency files were modified. No model training, candidate generation, benchmark run, or label assignment occurred.
