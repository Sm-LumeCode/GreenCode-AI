# GreenCode AI — Member 2 Completion Briefing & Integration Handover

**Author**: Member 2 (Code Analysis, Verification, Benchmarking & Energy Estimation)  
**Target Audience**: Member 1 (AI/ML Intelligence Service) & Member 3 (VS Code Extension)  
**Status**: Milestone 1–4 Completed, Validated & Frozen (129/129 Tests Passing)  
**Canonical Module Path**: `services/analysis/`  
**Date**: October 2026  

---

## 1. Executive Summary & Handover Overview

Member 2 has finalized the implementation of the core analytical, verification, and measurement engine for **GreenCode AI**. The module strictly enforces the project's central architectural invariant:

$$\textbf{AI proposes} \longrightarrow \textbf{Verification validates} \longrightarrow \textbf{Measurement evaluates} \longrightarrow \textbf{Developer decides}$$

### Key Facts at Handover
* **Total Automated Tests**: **129 passed** in 27.35 seconds (`pytest services/analysis/tests/ -q`).
* **Source Files**: 33 files in `services/analysis/`, packaged in `services_analysis_final_review.zip`.
* **Zero External Network Dependencies**: All static analysis, verification, benchmarking, and energy estimation run entirely locally on the developer's workstation.
* **Strict Provenance Guarantees**: Every numeric result emitted by Member 2 is tagged with a value-kind (`"measured"`, `"estimated"`, `"predicted"`, or `"unavailable"`). Fabricated, synthetic, or universal metrics are prohibited.
* **Non-Destructive Splicing**: Patch reconstruction replaces only target functions or blocks, strictly preserving surrounding imports, functions, comments, and line ending conventions (CRLF/LF).

---

## 2. Complete Technical Explanation of Member 2 Implementation

### Milestone 1 — Repository Analysis & Opportunity Detection

#### Purpose (Plain Language)
Before optimizing code, we must inspect the developer's repository, understand the structure of Python programs without executing them, detect known algorithmic inefficiencies, and locate exact character coordinates for VS Code diagnostics.

#### Technical Implementation
1. **Language Adapter (`language_adapters/python_adapter.py`)**:
   - Uses Python's native `ast` and `tokenize` modules to parse code into a `ParsedModule`.
   - **Encoding Resolution**: Automatically detects PEP 263 coding declarations (`# -*- coding: ... -*-`), decodes multibyte UTF-8, and safely falls back to latin-1 before raising `SourceEncodingError`.
   - **Feature Extraction**: Extracts all top-level functions, nested functions, and class methods. For each function, it computes:
     - McCabe Cyclomatic Complexity ($V(G) = E - N + 2P$).
     - Maximum loop nesting depth.
     - Boolean flags: `has_nested_loops`, `repeated_calls_in_loop`, `large_alloc_in_loop`, `has_unsafe_eval`, `has_side_effects`.
     - Lines of Code (`loc`).
   - Generates Member 1 compatible `CodeFeatureVector` objects via `FunctionMetadata.to_member1_feature_vector()`.
2. **Coordinate Mapping (`location_mapper/mapper.py`)**:
   - `CoordinateMapper` translates between **1-based AST human line/column numbers** and **0-based UTF-16 code unit offsets** required by the Language Server Protocol (LSP) and VS Code.
   - Correctly accounts for multi-byte UTF-8, astral-plane characters (e.g., emojis requiring surrogate pairs in UTF-16), tabs (`\t`), and Windows CRLF (`\r\n`) versus Unix LF (`\n`) line endings.
   - `SourceRange.to_lsp_dict()` directly emits `{"start": {"line": ..., "character": ...}, "end": {"line": ..., "character": ...}}`.
3. **Optimization Opportunity Detection (`detectors/list_to_set_detector.py`)**:
   - Implements rule `R-LOOP-LIST-MEMBERSHIP`: detects repeated linear membership tests (`item in target_collection`) inside `for` or `while` loops where the target collection is a `list`.
   - Sifts through the AST to determine the origin of the list (local literal, parameter, outer scope, or alias).
4. **Conservative Safety Analysis (`detectors/safety_checker.py`)**:
   - Under the **Uncertainty Principle**, an opportunity is classified as `"safe"` only if invariance and correctness can be statically proven.
   - If the list elements are unhashable (e.g., lists of dicts or nested mutable lists), the opportunity is flagged as `"unsafe"`.
   - If the list originates from a parameter, is modified within the loop, or escapes via external function calls, it is flagged as `"uncertain"`.
   - Generates an `AnalysisFinding` with detailed hazard explanations and explicit assumptions.

---

### Milestone 2 — Empirical Benchmarking

#### Purpose (Plain Language)
We never assume an AI-suggested optimization actually makes code faster. We empirically measure execution runtime, CPU utilization, and peak RAM consumption on the local hardware, running multiple iterations and comparing the original code against the optimized candidate.

#### Technical Implementation
1. **Isolated Execution Harness (`benchmarking/collector.py`, `benchmarking/engine.py`)**:
   - Generates an isolated temporary directory for execution.
   - Slices code into an execution wrapper that measures execution duration using `time.perf_counter_ns()`.
   - **Exclusion of Startup Overhead**: The inline wrapper measures only target code execution, completely excluding Python interpreter initialization overhead (typically 30–50ms).
2. **Warmup & Repetitions**:
   - Executes unmeasured warmup runs (default: 1) to prime CPU caches, OS page tables, and Python bytecode caches.
   - Executes measured iterations (default: 5), recording `raw_times_ms`.
   - Calculates arithmetic mean, minimum, maximum, sample standard deviation, and **median runtime** (selected as the primary defensible metric to resist host jitter).
3. **Resource Monitoring (`psutil`)**:
   - A background thread polls process memory (Resident Set Size in MB) and CPU percent every 10ms.
   - Aggregates resource usage across the entire process tree (parent and any child worker processes).
4. **Defensive Guards & Subprocess Control**:
   - **Timeout Enforcement**: Processes exceeding the configured timeout (default: 5.0s per run) are aggressively terminated.
   - **Recursive Process Tree Cleanup**: On Windows, dispatches `taskkill /F /T /PID`. On Unix, dispatches recursive `SIGKILL` to all children before the parent to avoid orphaned processes.
   - **Output Stream Caps**: Captures up to 2KB of stdout/stderr snippets for diagnostics; aborts execution immediately if output exceeds a 100KB hard limit to prevent memory exhaustion from infinite print loops.
5. **Comparison Generation (`BenchmarkComparison`)**:
   - Evaluates whether both original and optimized runs succeeded without syntax/runtime errors or timeouts (`is_valid_comparison: bool`).
   - Computes `speedup` ($\frac{\text{median\_orig}}{\text{median\_opt}}$) and `time_improvement_percent` ($\frac{\text{orig} - \text{opt}}{\text{orig}} \times 100$).
   - Computes `memory_improvement_percent` when memory measurements are available.

---

### Milestone 3 — SCI Energy & Regional Carbon Estimation

#### Purpose (Plain Language)
Execution time alone does not tell developers how much energy or carbon their software consumes. We convert empirical measurements into Joules, kilowatt-hours (kWh), and grams of $CO_2$ or $CO_2e$ emissions using the Software Carbon Intensity (SCI) specification and official regional grid carbon intensity data.

#### Technical Implementation
1. **SCI-Aligned TDP Power Model (`energy/estimator.py`)**:
   $$\text{Energy (Joules)} = (P_{\text{cpu}} + P_{\text{mem}}) \times t$$
   - **Active CPU Power ($P_{\text{cpu}}$)**:
     $$P_{\text{cpu}} = P_{\text{cpu\_idle}} + \min\left(\frac{\text{CPU\_utilization}}{100}, 1.0\right) \times (P_{\text{cpu\_tdp}} - P_{\text{cpu\_idle}})$$
     - Multi-core CPU utilization (e.g., 200% on 2 cores) is strictly clamped to 1.0 (100% of active TDP capacity) so calculated power never exceeds the hardware's rated TDP.
     - Enforces $P_{\text{cpu\_idle}} \le P_{\text{cpu\_tdp}}$.
   - **Memory Power ($P_{\text{mem}}$)**:
     $$P_{\text{mem}} = P_{\text{mem\_per\_gb}} \times \text{Memory\_GB}$$
     - Defaults to 0.38 W/GB for DDR4 when configured via `--ram-power-per-gb`.
   - **Duration ($t$)**:
     $$t = \frac{\text{median\_ms}}{1000} \quad [\text{seconds}]$$
2. **Direct Hardware Measurement Support**:
   - If direct physical readings or hardware counters (RAPL/perf) are provided, they take precedence and are tagged `status="measured"` and `method="measured"`.
   - Model-calculated energy is tagged `status="estimated"` and `method="model_based"`.
3. **Carbon Calculation**:
   $$\text{Emissions (g)} = E_{\text{kWh}} \times I_{\text{grid}}$$
   $$\text{Emissions (kg)} = \frac{\text{Emissions (g)}}{1000}$$
4. **Mandatory Provenance & Regional Registry (`energy/registry.py`)**:
   Universal or fabricated emission numbers are rejected. Every carbon calculation requires:
   - Data source authority.
   - Geographic region.
   - Published year / date period.
   - Greenhouse gas metric: **$CO_2$ (direct carbon dioxide only)** vs **$CO_2e$ (full $CO_2$ equivalent including methane and $N_2O$)**.
   
   *Curated Presets in Registry*:
   - `US`: 373.35 gCO2/kWh (EPA eGRID 2022, US national average, converted from 823.1 lb CO2/MWh).
   - `US-CA`: 225.62 gCO2/kWh (EPA eGRID 2022, California CAMX subregion, 497.4 lb CO2/MWh).
   - `DE`: 380.00 gCO2/kWh (German Federal Environment Agency UBA 2023 direct emissions).
   - `FR`: 32.40 gCO2e/kWh (RTE France 2023 production intensity).
   - `UK`: 177.00 gCO2e/kWh (UK DESNZ 2023 generation factor including imports).
   - `IN`: 715.00 gCO2/kWh (Central Electricity Authority India CEA 2022–2023 database).
5. **Comparison Validity Guardrails**:
   - Comparisons between mixed energy methods (e.g. one candidate measured, one modeled) are marked `is_valid_comparison = False`.
   - Carbon comparisons require matching intensity factors, provenance, and metric ($CO_2$ vs $CO_2e$) between candidates.

---

### Milestone 4 — Candidate Verification & Safety Validation

#### Purpose (Plain Language)
AI models frequently produce code that contains syntax errors, changes function argument names, introduces hazardous calls (`eval()`, `subprocess`), or accidentally deletes parts of the file. Milestone 4 reconstructs the source file safely, validates syntax and function signatures, blocks dangerous constructs, and tests the patch in an isolated temporary workspace.

#### Technical Implementation
1. **Safe Patch Reconstruction (`verification/patch_builder.py`)**:
   - `reconstruct_patch(candidate)` replaces lines `start_line` to `end_line` of the original file with `optimized_snippet`.
   - Preserves all surrounding imports, comments, indentation, and newline conventions (CRLF on Windows, LF on Unix).
   - Automatically computes a standard unified diff (`ReconstructedPatch.unified_diff`) consumed by Member 3's diff viewer.
2. **Syntax Validation**:
   - Validates the syntax of the isolated snippet (with automatic dedent fallback for indented function bodies).
   - Validates the syntax of the complete reconstructed file.
3. **Comprehensive Signature Matching (`verification/validator.py`)**:
   - Inspects AST function definitions before and after patching.
   - Compares all **5 Python parameter kinds**:
     1. Positional-only (`posonlyargs`)
     2. Standard positional / keyword (`args`)
     3. Var-positional (`*args`)
     4. Keyword-only (`kwonlyargs`)
     5. Var-keyword (`**kwargs`)
   - Rejects the patch if parameter names or parameter kinds are changed. *(Note: type annotations and defaults are not verified by this check).*
4. **Static Safety Checks**:
   - Vetoes hazardous execution calls: `eval()`, `exec()`, `compile()`, `__import__()`, `importlib.*`, `os.system()`, `subprocess.*`, `pty.*`.
   - Flags warnings if new external package imports are introduced.
5. **Isolated Test Execution & Path Traversal Defense (`verification/runner.py`)**:
   - Canonicalizes repository paths via `os.path.realpath(os.path.abspath(...))` and `os.path.commonpath(...)`.
   - Rejects relative path traversal (`../`) and absolute paths outside the repository root.
   - **Secret & Credential Exclusion**: Automatically excludes `.env`, `.env.*`, `*.pem`, `*.key`, `id_rsa`, `id_ed25519`, `credentials.json`, `*.credentials`, `.aws`, and `.ssh` when copying repository files to the temporary sandbox.
   - **Environment Sanitization**: Strips sensitive host environment variables containing `*KEY*`, `*SECRET*`, `*TOKEN*`, `*PASSWORD*`, `*AUTH*`, `*CREDENTIAL*` prior to spawning test subprocesses.
   - Executes optional test command (e.g. `pytest`, `python -m unittest`) with strict timeout handling.
6. **Security Limitation Notice**:
   - Explicitly documents that a temporary directory is **not an OS-level sandbox** and arbitrary execution runs with current user OS permissions.
   - Documents that static verification cannot mathematically guarantee semantic runtime equivalence.

---

### Final Testing, Documentation & CLI

* **Documentation**: Full architecture, schema, security, and formula guide in [`services/analysis/README.md`](file:///c:/Users/Swetha%20D/OneDrive/Desktop/AIML_EL/GreenCode-AI/services/analysis/README.md).
* **Automated Tests**: 129 tests passing across 8 test suites:
  - `test_cli.py` (4 tests)
  - `test_python_adapter.py` (6 tests)
  - `test_location_mapper.py` (21 tests)
  - `test_list_to_set_detector.py` (13 tests)
  - `test_benchmarking.py` (20 tests)
  - `test_energy_estimation.py` (29 tests)
  - `test_verification.py` (32 tests)
  - `test_pipeline_integration.py` (4 tests: full end-to-end pipeline, eval safety veto, signature mismatch rejection, and isolated test execution).
* **Test Command**:
  ```powershell
  Set-Location 'c:\Users\Swetha D\OneDrive\Desktop\AIML_EL\GreenCode-AI'; python -m pytest services/analysis/tests/ -q
  ```
* **CLI Subcommands**:
  ```bash
  # Analyze single file
  python -m services.analysis.cli analyze --file <path> [--stdin]
  
  # Scan directory
  python -m services.analysis.cli scan --dir <path>
  
  # Verify candidate patch
  python -m services.analysis.cli verify --file <path> --optimized-code "<snippet>" --start-line <int> --end-line <int> [--test-command "<cmd>"]
  
  # Benchmark comparison with SCI model and grid carbon preset
  python -m services.analysis.cli benchmark --original <file> --optimized <file> --cpu-power 45.0 --grid-preset US
  ```

---

## 3. How Members 1 and 3 Should Use Member 2's Work

### Guide for Member 1 (AI/ML Intelligence Service)

Member 1 operates a FastAPI service on `http://localhost:8001`. Here is the exact contract mapping:

```
[Member 2 AST Parser] ──(CodeFeatureVector)──> [Member 1 POST /detect]
                                                      │
                                          (DetectResponse: opportunity_id)
                                                      │
                                                      ▼
[Member 1 POST /generate] <───────────────────────────┘
         │
  (optimized_code snippet)
         │
         ▼
[Member 2 verify_candidate_patch()] ──(VerificationResult)──┐
         │                                                  │
[Member 2 BenchmarkEngine.compare()] ──(BenchmarkComparison)─┼─> [Member 1 POST /rank]
                                                            │           │
                                                            │   (RankedCandidate[])
                                                            ▼           ▼
                                                       [Member 3 VS Code UI]
```

#### 1. Ingestion of Feature Vectors into Member 1 `POST /detect`
* **Member 1 Endpoint**: `POST http://localhost:8001/detect`
* **Input Schema**: `DetectRequest(features=CodeFeatureVector)`
* **Member 2 Provider**: Call `fn_meta.to_member1_feature_vector(file_path)` on any `FunctionMetadata` parsed by `PythonLanguageAdapter`.
* **Field Comparison**:
  | Member 1 Schema Field (`app/schemas/models.py`) | Member 2 Output (`language_adapters/python_adapter.py`) | Compatibility Status |
  |---|---|---|
  | `file_path: str` | `file_path: str` | 100% Match |
  | `symbol: str` | `qualified_name: str` | 100% Match |
  | `language: str = "python"` | `"python"` | 100% Match |
  | `cyclomatic_complexity: int` | `cyclomatic_complexity: int` | 100% Match |
  | `loop_depth: int` | `loop_depth: int` | 100% Match |
  | `has_nested_loops: bool` | `has_nested_loops: bool` | 100% Match |
  | `repeated_calls_in_loop: bool` | `repeated_calls_in_loop: bool` | 100% Match |
  | `large_alloc_in_loop: bool` | `large_alloc_in_loop: bool` | 100% Match |
  | `has_unsafe_eval: bool` | `has_unsafe_eval: bool` | 100% Match |
  | `has_side_effects: bool` | `has_side_effects: bool` | 100% Match |
  | `loc: int` | `loc: int` | 100% Match |
  | `source_range: {start_line, end_line}` | `Member1SourceRange(start_line, end_line)` | 100% Match |

#### 2. Feeding Generated Candidates to Member 2 Verification
* **Member 1 Output from `POST /generate`**: `CandidateResponse` containing:
  - `opportunity_id: str`
  - `candidate_id: str`
  - `optimized_code: str` (Function snippet or block)
* **Member 2 Ingestion**: Instantiate `PatchCandidate`:
  ```python
  candidate = PatchCandidate(
      original_source=full_source_of_file,
      optimized_snippet=candidate_response.optimized_code,
      file_path=file_path,
      start_line=opportunity.source_range.start_line,
      end_line=opportunity.source_range.end_line,
      candidate_id=candidate_response.candidate_id,
      opportunity_id=candidate_response.opportunity_id
  )
  verification_result = verify_candidate_patch(candidate, test_command=optional_test_cmd)
  ```

#### 3. Mapping Verification & Benchmark Results to Member 1 `POST /rank`
* **Member 1 Endpoint**: `POST http://localhost:8001/rank`
* **Input Schema**: `RankRequest(candidates=[CandidateRankInput])`
* **Exact Field Mapping**:
  | Member 1 `CandidateRankInput` Field | Member 2 Source Value | ValueKind Tag | Notes |
  |---|---|---|---|
  | `candidate_id` | `candidate.candidate_id` | — | Direct passthrough |
  | `opportunity_id` | `candidate.opportunity_id` | — | Direct passthrough |
  | `safety_vetoed` | `not verification_result.verification_passed` | — | Gate 1 veto |
  | `verification_passed` | `verification_result.verification_passed` | — | Gate 2 flag (`True` or `False`) |
  | `runtime_speedup` | `MetricValue(value=comparison.speedup, value_kind="measured")` | `"measured"` | Ratio ($>1.0$ is faster) |
  | `memory_reduction` | `MetricValue(value=comparison.memory_improvement_percent / 100.0, value_kind="measured")` | `"measured"` or `"unavailable"` | Converted from % to ratio (0.0 to 1.0) |
  | `energy_saving` | `MetricValue(value=comparison.energy_comparison.energy_savings_percent / 100.0, value_kind="estimated")` | `"estimated"` or `"measured"` | Converted from % to ratio |
  | `quality_delta` | Computed by Member 1 (Radon / Halstead delta) | `"predicted"` | Member 1 internal metric |

---

### Guide for Member 3 (VS Code Extension)

Member 3 coordinates developer interactions in VS Code via TypeScript and the Python bridge.

#### 1. Calling Member 2 CLI Subcommands
Member 3's `extension/src/services/pythonService.ts` should invoke Member 2 directly via subprocess:

```typescript
// Example: Invoking analysis via Member 2 CLI
const pythonProcess = spawn(pythonPath, [
  '-m', 'services.analysis.cli', 'analyze',
  '--file', targetFilePath
]);
```

#### 2. Source Coordinate Compatibility
* **LSP Standard**: VS Code positions are 0-based lines and 0-based UTF-16 code units.
* **Member 2 Guarantee**: In every `AnalysisFinding.range`, Member 2 provides `vscode_start` and `vscode_end`.
* In TypeScript:
  ```typescript
  const range = new vscode.Range(
    new vscode.Position(finding.range.vscode_start.line, finding.range.vscode_start.character),
    new vscode.Position(finding.range.vscode_end.line, finding.range.vscode_end.character)
  );
  ```
  This guarantees exact underlining on words, emojis, and indented lines without off-by-one errors.

#### 3. Field Translation Matrix (`services/analysis` $\leftrightarrow$ `extension/src/contracts/types.ts`)
Member 3 currently maintains a TypeScript schema that expects legacy field names. Member 3's bridge should map Member 2's output as follows:

| Member 2 Field (`schemas.py`) | Member 3 Expected Field (`types.ts`) | Translation Action Needed |
|---|---|---|
| `FileAnalysisResponse.file_path` | `AnalysisResponse.file` | Alias `file_path` to `file` |
| `FileAnalysisResponse.findings` | `AnalysisResponse.opportunities` | Alias `findings` array to `opportunities` |
| `AnalysisFinding.finding_id` | `OptimizationOpportunity.id` | Alias `finding_id` to `id` |
| `AnalysisFinding.symbol` | `OptimizationOpportunity.function_name` | Alias `symbol` to `function_name` |
| `AnalysisFinding.description` | `OptimizationOpportunity.reason` | Alias `description` to `reason` |
| `AnalysisFinding.range.start_line` | `OptimizationOpportunity.line_start` | Flat copy from `range.start_line` |
| `AnalysisFinding.range.end_line` | `OptimizationOpportunity.line_end` | Flat copy from `range.end_line` |
| `ReconstructedPatch.unified_diff` | Virtual document for diff editor | Render directly in VS Code diff provider |

---

## 4. Practical Step-by-Step Integration Plan

The complete end-to-end integration workflow spans all three members:

```
[Developer in VS Code]
         │
         │ (1. Open file or Scan Workspace)
         ▼
[Member 3 Extension] ──(CLI: analyze)──> [Member 2 Analysis Engine]
                                                    │
                                           (CodeFeatureVector)
                                                    │
                                                    ▼
[Member 1 AI Service] <──(POST /detect)─────────────┘
         │
         │ (3. POST /generate)
         ▼
[Member 1 LLM Engine] ──(Candidate Snippet)──> [Member 2 Verification CLI]
                                                         │
                                               (verify & benchmark)
                                                         │
                                                         ▼
[Member 1 POST /rank] <──(Benchmark & Energy Metrics)────┘
         │
         │ (Ranked Candidates)
         ▼
[Member 3 Diff Webview] ──(Developer Accept)──> [Member 1 POST /feedback]
                                                         │
                                                 (Experiment Logged)
```

### Detailed Integration Sequence

| Step | Action & Workflow Phase | Responsible Member | Files / Modules Involved | Input Expected | Output Expected | Verification / Test Method | Dependencies |
|:---:|:---|:---:|:---|:---|:---|:---|:---|
| **1** | **Scan Workspace / File** | **Member 3** | `extension/src/commands/scanWorkspace.ts`, `pythonService.ts` | Target workspace directory or active Python document | Invokes `python -m services.analysis.cli scan --dir <path>` or `analyze --file <path>` | Check VS Code Output Channel displays pure JSON output | Depends on Member 2 CLI availability |
| **2** | **Parse AST & Extract Features** | **Member 2** | `services/analysis/cli.py`, `language_adapters/python_adapter.py` | Python source file on disk or via `--stdin` | `FileAnalysisResponse` containing `findings` and `CodeFeatureVector`s | Unit tests in `test_cli.py`, `test_python_adapter.py` | None (Independent) |
| **3** | **Detect AI Opportunity** | **Member 1** | `services/ai-ml/app/routers/detect.py` | `DetectRequest(features=CodeFeatureVector)` from Step 2 | `DetectResponse` (`opportunity_id`, `pattern`, `confidence`, `safety_vetoed`) | Run `pytest services/ai-ml/tests/test_detector.py` | Depends on Member 2 feature vector format |
| **4** | **Generate Optimized Candidate** | **Member 1** | `services/ai-ml/app/routers/generate.py`, `generation/providers/` | `GenerateRequest(opportunity_id, original_code, pattern, provider)` | `CandidateResponse` (`candidate_id`, `optimized_code` snippet, `explanation`) | Run `pytest services/ai-ml/tests/test_generation.py` | Depends on Member 1 Step 3 |
| **5** | **Reconstruct Patch & Verify** | **Member 2** | `services/analysis/cli.py verify`, `verification/runner.py` | Original source + Member 1 snippet + `start_line` / `end_line` | `VerificationResult` (`verification_passed: bool`, `reconstructed_patch.unified_diff`, limitations) | Run `python -m services.analysis.cli verify ...` | Depends on Member 1 Step 4 |
| **6** | **Empirical Benchmarking** | **Member 2** | `services/analysis/cli.py benchmark`, `benchmarking/engine.py` | Original file vs Reconstructed file from Step 5 | `BenchmarkComparison` (`speedup`, `runtime_diff_pct`, `resources`) | Run `python -m services.analysis.cli benchmark ...` | Depends on Member 2 Step 5 |
| **7** | **Energy & Carbon Estimation** | **Member 2** | `services/analysis/energy/estimator.py` | Benchmark timing + power model (`--cpu-power`) + grid preset (`--grid-preset`) | `EnergyComparison` (Joules, kWh, %) and `CarbonComparison` ($gCO_2$ / $gCO_2e$) | Tested in `test_energy_estimation.py` | Automatically executed during Step 6 |
| **8** | **Multi-Objective Candidate Ranking** | **Member 1** | `services/ai-ml/app/routers/rank.py` | `RankRequest` assembled from Steps 5, 6, 7 | `RankResponse` with candidates sorted by weighted efficiency score | Run `pytest services/ai-ml/tests/test_ranker.py` | Depends on Member 2 Steps 5, 6, 7 |
| **9** | **Review Green Diff & Metrics** | **Member 3** | `extension/src/diff/diffManager.ts`, `codelens/` | Ranked candidates + unified diff + energy metrics | VS Code side-by-side diff view with energy/carbon badge | Verify diff editor opens with accurate replacement preview | Depends on Member 1 Step 8 & Member 2 unified diff |
| **10** | **Record Developer Decision** | **Member 1 & 3** | `extension/src/commands/`, `services/ai-ml/app/routers/feedback.py` | `FeedbackRequest(candidate_id, decision: "accept"|"reject", consent: true)` | Feedback logged in SQLite (`experiments.db`) for ML retraining loop | Run `pytest services/ai-ml/tests/test_feedback.py` | Triggered by user action in VS Code |

---

## 5. Honest Status & System Boundaries

### A. Already Implemented & Tested (Member 2 Deliverable)
* Native Python AST parser with PEP 263 encoding detection and fallback decoding.
* Cyclomatic complexity, loop depth, and AST feature vector generation.
* Exact coordinate mapping between 1-based AST coordinates and 0-based UTF-16 LSP code units.
* Opportunity detection for repeated list membership in loops (`R-LOOP-LIST-MEMBERSHIP`).
* Conservative safety analysis under the Uncertainty Principle (`safe`, `uncertain`, `unsafe`).
* Non-destructive line-level patch reconstruction with CRLF/LF preservation and unified diffs.
* Multi-gate candidate verification: syntax, all 5 parameter kinds, static safety vetoes (`eval`, `exec`, `subprocess`, `os.system`).
* Isolated test runner with canonical path traversal defense, secret file exclusion, and environment variable sanitization.
* High-precision empirical benchmarking with startup overhead exclusion, `psutil` process-tree tracking, and recursive process termination.
* SCI-aligned TDP CPU (with multi-core clamping) and RAM power model.
* Curated regional grid carbon intensity registry with official provenance (US, US-CA, DE, FR, UK, IN) and strict $CO_2$ vs $CO_2e$ metric validation.
* Pure JSON CLI on `stdout` with exit codes (`0`, `1`, `2`) and diagnostics on `stderr`.
* Complete automated test suite: **129 passed in 27.35s**.

### B. Implemented Independently But Not Yet Tested Across Processes
* Calling Member 2 CLI subcommands (`verify` and `benchmark`) from Member 3's TypeScript extension over stdin/stdout.
* Passing live LLM outputs from Member 1 (`POST /generate`) into Member 2's `verify_candidate_patch()`.
* Piping live Member 2 `BenchmarkComparison` JSON payloads over HTTP into Member 1's `POST /rank`.
* *(Note: An automated cross-milestone integration test simulating this data flow was implemented and passed in `test_pipeline_integration.py`, but live process-to-process HTTP calls between running servers remain to be executed by Members 1 and 3).*

### C. Missing or Incompatible Interfaces
1. **Member 3 Bridge Separation**:
   - Member 3 currently maintains a legacy mock implementation in `extension/python/greencode/` and `extension/python/bridge.py`.
   - `bridge.py` does not currently invoke Member 2's canonical `services.analysis.cli` subcommands (`verify`, `benchmark`).
2. **Schema Field Naming Discrepancies**:
   - Member 3's TypeScript types expect `file` instead of `file_path`, `opportunities` instead of `findings`, `id` instead of `finding_id`, and `function_name` instead of `symbol`.
   - Member 3's bridge must implement field translation (see Table in Section 3.2).
3. **Metric Unit Scaling**:
   - Member 2 emits speedup as a ratio ($>1.0$) and improvements as percentages ($0.0 \dots 100.0\%$).
   - Member 1's ranker (`app/schemas/models.py`) expects improvements as normalized ratios ($0.0 \dots 1.0$). Member 3 or the orchestrating bridge must divide Member 2 percentage values by `100.0` before posting to `/rank`.

### D. Work Remaining for Each Member

#### Member 1 (AI/ML)
- [ ] Connect `POST /generate` to a live Ollama or Groq API provider (currently defaults to `demo` provider).
- [ ] Ensure `POST /detect` gracefully handles `CodeFeatureVector` inputs from Member 2's real repository scans.
- [ ] Validate multi-objective weights in `ranking/ranker.py` using live empirical benchmarks.

#### Member 3 (VS Code Extension)
- [ ] Update `extension/python/bridge.py` to route commands to `python -m services.analysis.cli` instead of the local mock folder.
- [ ] Add TypeScript UI actions for triggering candidate verification and comparative benchmarking.
- [ ] Display Member 2's unified diff (`reconstructed_patch.unified_diff`) in VS Code's side-by-side diff editor.
- [ ] Render the energy savings badge (Joules, kWh, and $gCO_2e$) in the extension webview.

---

## 6. Verification Statement & File Locations

* **Generated Handover Document**: [`docs/MEMBER_2_COMPLETION_AND_INTEGRATION_HANDOVER.md`](file:///c:/Users/Swetha%20D/OneDrive/Desktop/AIML_EL/GreenCode-AI/docs/MEMBER_2_COMPLETION_AND_INTEGRATION_HANDOVER.md)
* **Member 2 Module Documentation**: [`services/analysis/README.md`](file:///c:/Users/Swetha%20D/OneDrive/Desktop/AIML_EL/GreenCode-AI/services/analysis/README.md)
* **Deliverable Archive**: [`services_analysis_final_review.zip`](file:///c:/Users/Swetha%20D/OneDrive/Desktop/AIML_EL/GreenCode-AI/services_analysis_final_review.zip) (33 files, 97,905 bytes)

Member 2's assigned scope is complete, frozen, verified, and ready for full-system integration.

