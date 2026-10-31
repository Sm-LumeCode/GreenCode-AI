# GreenCode AI — Analysis & Verification Engine (`services/analysis`)

The `services/analysis` module represents the core static analysis, patch reconstruction, candidate verification, empirical benchmarking, and energy/carbon estimation engine for the **GreenCode AI** sustainable software platform.

It operates under the foundational principle:
$$\textbf{AI proposes} \longrightarrow \textbf{Verification validates} \longrightarrow \textbf{Measurement evaluates} \longrightarrow \textbf{Developer decides}$$

---

## 1. Module Architecture & Responsibilities

The analysis service is structured into modular subpackages with clear boundaries:

```text
services/analysis/
├── __init__.py                  # Public exports and interface definitions
├── cli.py                       # CLI entry point (analyze, scan, benchmark, verify)
├── schemas.py                   # Pydantic v2 data models and contracts
├── language_adapters/           # Multi-language AST parsing & feature extraction
│   ├── base.py                  # Abstract BaseLanguageAdapter interface
│   └── python_adapter.py        # Native Python AST parser, PEP 263 decoder & complexity
├── location_mapper/             # Accurate coordinate mapping (AST 1-based <-> LSP 0-based)
│   └── mapper.py                # CoordinateMapper (UTF-8, UTF-16 surrogate pairs, CRLF)
├── detectors/                   # Static optimization opportunity detectors
│   ├── base.py                  # Abstract BaseOptimizationDetector interface
│   ├── safety_checker.py        # Conservative safety verifier (Uncertainty Principle)
│   └── list_to_set_detector.py  # Repeated list membership in loop detector (R-LOOP-LIST-MEMBERSHIP)
├── verification/                # Milestone 4: Candidate verification & safety
│   ├── patch_builder.py         # Line-level patch reconstruction & unified diff generation
│   ├── validator.py             # Syntax, 5-kind signature matching & safety vetoes
│   └── runner.py                # Isolated execution runner, path traversal defense & sanitization
├── benchmarking/                # Milestone 2: Empirical measurement engine
│   ├── collector.py             # High-precision time.perf_counter_ns & psutil polling
│   └── engine.py                # Isolated execution, warmup, process-tree termination
├── energy/                      # Milestone 3: SCI energy & carbon estimation
│   ├── estimator.py             # SCI TDP CPU/RAM energy model & carbon calculations
│   └── registry.py              # Provenance-backed regional grid carbon intensity registry
└── tests/                       # Complete automated test suite (129 tests)
    ├── conftest.py              # Test fixtures and shared code samples
    ├── test_cli.py              # CLI subcommand unit tests
    ├── test_python_adapter.py   # AST parsing, PEP 263 encoding & complexity tests
    ├── test_location_mapper.py  # Coordinate mapper & UTF-16 surrogate pair tests
    ├── test_list_to_set_detector.py # Detector & safety checker tests
    ├── test_benchmarking.py     # Timing, memory, process termination & timeout tests
    ├── test_energy_estimation.py# SCI power model, registry provenance & conversion tests
    ├── test_verification.py     # Patch builder, signature validator & runner tests
    └── test_pipeline_integration.py # Automated end-to-end pipeline integration tests
```

### Core Responsibilities
1. **Source Parsing & Feature Extraction**: Parse source code with encoding detection, compute McCabe cyclomatic complexity, loop nesting depth, memory allocation patterns, and export `CodeFeatureVector`s matching Member 1 (AI/ML) `POST /detect`.
2. **Opportunity Detection & Safety Analysis**: Statically identify algorithmic inefficiencies (such as $O(N)$ repeated lookups in $O(M)$ loops) and classify safety under the Uncertainty Principle as `safe`, `uncertain`, or `unsafe`.
3. **Patch Reconstruction**: Replace target code ranges at the function or block level while preserving surrounding code, comments, and line ending conventions (CRLF/LF).
4. **Candidate Verification**: Statically validate snippet and full-file syntax, verify parameter signatures across all 5 Python parameter kinds, veto hazardous constructs (`eval`, `exec`, `os.system`, `subprocess`), and run optional isolated test commands.
5. **Empirical Benchmarking**: Execute isolated original and candidate implementations, measuring execution time across warmup and measured repetitions, polling peak RSS and CPU utilization, with strict timeout and process-tree termination.
6. **Energy & Carbon Estimation**: Estimate energy consumption using direct hardware readings or SCI-aligned TDP CPU + DRAM power models, and calculate carbon emissions using official regional grid provenance presets.

---

## 2. Installation & Dependencies

### Python Version
* Python **3.8+** (tested and validated on Python 3.11).

### Core Dependencies
```bash
pip install "pydantic>=2.0" "psutil>=5.8.0" "tabulate>=0.8.9"
```

### Testing Dependencies
```bash
pip install "pytest>=7.0"
```

---

## 3. CLI Commands & Working Examples

The service provides a unified CLI via `python -m services.analysis.cli` with four primary subcommands: `analyze`, `scan`, `benchmark`, and `verify`.

> [!NOTE]
> All CLI commands strictly output pure, machine-readable JSON to **`stdout`**. All diagnostic logs, progress messages, and error traces are directed to **`stderr`**.

### 1. `analyze` — Analyze a Single File
Analyzes a Python source file (or code from standard input), computes AST features, and detects optimization opportunities.

```bash
# Analyze a file on disk
python -m services.analysis.cli analyze --file path/to/script.py

# Analyze dirty / unsaved editor content from stdin
cat script.py | python -m services.analysis.cli analyze --file script.py --stdin
```

### 2. `scan` — Scan an Entire Directory
Recursively scans a workspace directory for Python files, ignoring `.git`, `node_modules`, `__pycache__`, and virtual environments.

```bash
python -m services.analysis.cli scan --dir path/to/project
```

### 3. `verify` — Validate an Optimization Candidate Patch
Reconstructs the full source file with candidate code spliced into the specified line range, performs syntax, structural signature, and safety checks, and optionally executes a dynamic test suite in an isolated temporary directory.

```bash
# Verify a function optimization snippet
python -m services.analysis.cli verify \
  --file path/to/calculator.py \
  --optimized-code "def fast_sum(items): return sum(items)" \
  --start-line 10 \
  --end-line 14 \
  --candidate-id "cand-001" \
  --opportunity-id "opp-001"

# Verify with dynamic test execution in repository context
python -m services.analysis.cli verify \
  --file path/to/calculator.py \
  --optimized-file path/to/opt_snippet.py \
  --start-line 10 \
  --end-line 14 \
  --repo-path path/to/project \
  --test-command "python -m unittest discover tests" \
  --timeout 15.0
```

### 4. `benchmark` — Benchmark Performance, Energy & Carbon
Measures execution timing, CPU utilization, and peak memory. Supports single-candidate measurement or comparative evaluation (`--original` vs `--optimized`) with SCI power modeling and grid carbon intensity options.

```bash
# Comparative benchmark with verified grid carbon preset (US national average)
python -m services.analysis.cli benchmark \
  --original path/to/orig.py \
  --optimized path/to/opt.py \
  --iterations 5 \
  --warmup 1 \
  --timeout 5.0 \
  --cpu-power 45.0 \
  --cpu-idle-power 5.0 \
  --ram-power-per-gb 0.38 \
  --grid-preset US

# Comparative benchmark with explicit custom grid intensity & mandatory provenance
python -m services.analysis.cli benchmark \
  --original path/to/orig.py \
  --optimized path/to/opt.py \
  --cpu-power 65.0 \
  --grid-intensity 420.0 \
  --grid-source "Custom Utility Provider 2023" \
  --grid-region "US-ERCOT" \
  --grid-period "2023" \
  --grid-metric "CO2e"

# Single-file benchmark with direct hardware energy reading (Joules)
python -m services.analysis.cli benchmark \
  --file path/to/script.py \
  --iterations 3 \
  --measured-joules 12.45 \
  --grid-preset US-CA
```

### CLI Exit Codes
* `0`: Success (analysis succeeded, verification passed, or benchmark comparison completed).
* `1`: Operational error (file not found, invalid parameter, verification checks failed, test command failed).
* `2`: Syntax error (analyzed code or candidate snippet contains Python syntax errors).

---

## 4. Key Input & Output Schemas

All schemas are defined in [`schemas.py`](file:///c:/Users/Swetha%20D/OneDrive/Desktop/AIML_EL/GreenCode-AI/services/analysis/schemas.py) using Pydantic v2.

### Value-Kind Guarantees
Every numeric measurement or calculation carries an explicit provenance status:
* `"measured"`: Direct empirical observation (e.g. `time.perf_counter_ns` timing, OS API memory sampling, hardware energy readings).
* `"estimated"`: Derived through defensible mathematical models (e.g. SCI TDP power formulas, carbon intensity multiplications).
* `"predicted"`: Generated via static heuristics or ML classifiers.
* `"unavailable"`: Required inputs were missing, unmeasurable, or failed.

### Core Schemas

#### `AnalysisFinding`
Represents a detected optimization opportunity:
```json
{
  "finding_id": "opp-0001",
  "file_path": "src/processor.py",
  "symbol": "process_records",
  "language": "python",
  "rule_id": "R-LOOP-LIST-MEMBERSHIP",
  "category": "REPEATED_COMPUTATION",
  "range": {
    "start_line": 15,
    "start_col": 9,
    "end_line": 15,
    "end_col": 35,
    "vscode_start": { "line": 14, "character": 8 },
    "vscode_end": { "line": 14, "character": 34 }
  },
  "snippet": "if record.id in target_ids:",
  "description": "Repeated linear membership search in list inside loop.",
  "safety": {
    "is_safe": false,
    "status": "uncertain",
    "reasons": ["Collection origin is external parameter; elements cannot be statically verified as hashable."],
    "assumptions": ["target_ids contains hashable elements and is immutable during loop iteration."]
  }
}
```

#### `VerificationResult`
Represents candidate validation outcome consumed by Member 1 (`POST /rank` Gate 2) and Member 3 (diff viewer):
```json
{
  "status": "passed",
  "verification_passed": true,
  "checks": [
    { "check_name": "snippet_syntax", "passed": true, "message": "Optimized snippet is syntactically valid Python.", "severity": "error" },
    { "check_name": "full_file_syntax", "passed": true, "message": "Reconstructed patched file is syntactically valid Python.", "severity": "error" },
    { "check_name": "signature_preserved", "passed": true, "message": "Function parameter names and kinds preserved for: process_records.", "severity": "error" },
    { "check_name": "no_dangerous_constructs", "passed": true, "message": "No forbidden hazardous calls detected.", "severity": "error" },
    { "check_name": "no_new_external_imports", "passed": true, "message": "No new modules imported in candidate snippet.", "severity": "warning" }
  ],
  "reconstructed_patch": {
    "start_line": 10,
    "end_line": 22,
    "unified_diff": "--- original\n+++ patched\n@@ -12,3 +12,3 @@\n-    target_ids = list(id_source)\n+    target_ids = set(id_source)"
  },
  "test_execution": {
    "status": "passed",
    "exit_code": 0,
    "duration_seconds": 0.42
  },
  "limitations": [
    "Static verification cannot guarantee runtime semantic equivalence.",
    "Dynamic test execution only validates scenarios covered by the test suite."
  ]
}
```

#### `BenchmarkComparison`
Represents comparative performance, energy, and carbon metrics:
```json
{
  "status": "completed",
  "is_valid_comparison": true,
  "speedup": 2.45,
  "time_improvement_percent": 59.18,
  "memory_improvement_percent": 4.12,
  "energy_comparison": {
    "is_valid_comparison": true,
    "energy_savings_joules": 0.0825,
    "energy_savings_kwh": 0.0000000229,
    "energy_savings_percent": 59.18
  },
  "carbon_comparison": {
    "is_valid_comparison": true,
    "carbon_savings_gco2e": 0.00854,
    "carbon_savings_percent": 59.18
  },
  "comparison_summary": "Optimized code is 2.45x as fast (59.2% time reduction). Saved 0.0825 J (59.2%) and 0.0085 gCO2e."
}
```

---

## 5. Source Coordinate Conventions

To eliminate off-by-one errors across tools and language servers:
* **AST / Human Coordinates**:
  - `start_line` and `end_line`: 1-based line numbers ($1, 2, 3, \dots$).
  - `start_col` and `end_col`: 1-based Unicode character columns ($1, 2, 3, \dots$).
* **LSP / VS Code Coordinates**:
  - `vscode_start.line` and `vscode_end.line`: 0-based line indices ($0, 1, 2, \dots$).
  - `vscode_start.character` and `vscode_end.character`: 0-based UTF-16 code unit offsets, matching the Language Server Protocol (LSP) specification.
* **Coordinate Mapping Guarantee**:
  - Handled by `CoordinateMapper` in `location_mapper/mapper.py`. Correctly translates multi-byte UTF-8, astral-plane Unicode characters (e.g. emojis mapped to two UTF-16 code units), tab characters, and CRLF (`\r\n`) line endings.

---

## 6. Candidate Verification & Structural Validation

Candidate patches are verified using a rigorous multi-gate approach:

1. **Line-Level Patch Reconstruction**:
   `reconstruct_patch()` in `verification/patch_builder.py` splices the optimized snippet precisely between `start_line` and `end_line`, preserving all surrounding code, functions, classes, and comments without overwriting untouched portions of the source file.
2. **Syntax Validation**:
   Verifies that both the isolated snippet and the reconstructed full source file parse into valid Python ASTs via `ast.parse`. Indented code blocks are automatically normalized via dedent fallback.
3. **Comprehensive Signature Matching**:
   `CandidateValidator` in `verification/validator.py` inspects AST function definitions and compares all **5 Python parameter kinds**:
   - Positional-only (`posonlyargs`)
   - Standard positional / keyword (`args`)
   - Var-positional (`*args`)
   - Keyword-only (`kwonlyargs`)
   - Var-keyword (`**kwargs`)
   Any alteration in parameter names or parameter kinds causes verification to fail. *(Note: type annotations and default values are intentionally not verified by this check).*
4. **Static Safety Checks**:
   Prohibits hazardous and arbitrary execution calls:
   - Dynamic evaluation: `eval()`, `exec()`, `compile()`
   - Dynamic imports: `__import__()`, `importlib`
   - Process / system execution: `os.system()`, `subprocess.*`, `pty.*`
   - Introduction of new external package imports generates a warning.
5. **Static Verification Limitations**:
   Static checks cannot guarantee runtime semantic equivalence under arbitrary inputs. Verification passes indicate structural conformity and absence of known dangerous patterns, not formal mathematical correctness.

---

## 7. Execution Isolation & Security Warnings

> [!WARNING]
> **A temporary working directory is NOT an operating-system security sandbox.**
> Code executed during benchmarking or dynamic test runs executes with the current host user's OS permissions.

To minimize risks when executing tests on candidate code:
1. **Secret & Credential Exclusion**:
   When copying a repository into an isolated workspace, `SECRET_AND_BUILD_IGNORE_PATTERNS` excludes sensitive files:
   - VCS & metadata: `.git`, `.hg`, `.svn`
   - Environments & secrets: `.env`, `.env.*`, `*.pem`, `*.key`, `id_rsa`, `id_ed25519`, `credentials.json`, `*.credentials`
   - Cloud & SSH configs: `.aws`, `.ssh`
2. **Environment Variable Sanitization**:
   Before launching child test processes, `_sanitize_environment()` purges sensitive environment variables matching:
   `*KEY*`, `*SECRET*`, `*TOKEN*`, `*PASSWORD*`, `*PASSWD*`, `*AUTH*`, `*CREDENTIAL*`, `*PRIVATE*`.
3. **Path Traversal Protection**:
   `runner.py` canonicalizes repository and destination file paths using `os.path.realpath(os.path.abspath(...))` and `os.path.commonpath(...)`. Paths with `..` traversal segments or absolute paths escaping the repository root are rejected immediately.
4. **Shell Execution**:
   When dynamic test execution commands are provided (`--test-command`), commands run via system shell. Test commands must originate from trusted developers or configuration files.

---

## 8. Benchmarking Methodology

`BenchmarkEngine` in `benchmarking/engine.py` provides high-precision measurement:

* **Warmup Repetitions (Default: 1)**:
  Executes unmeasured initial runs to prime CPU caches, Python module caches, and system memory.
* **Measured Repetitions (Default: 5)**:
  Executes configured iterations, calculating `mean_ms`, `median_ms`, `min_ms`, `max_ms`, and sample standard deviation `std_dev_ms`. The **median** is selected as the primary metric to minimize outlier sensitivity.
* **Exclusion of Python Startup Overhead**:
  Target scripts are executed via an inline measurement wrapper utilizing `time.perf_counter_ns()`, measuring pure code execution time rather than the 30–50ms Python runtime startup overhead.
* **Resource Monitoring**:
  A background monitoring thread polls process resource utilization via `psutil` every 10ms, tracking peak Resident Set Size (RSS in MB) and average CPU utilization across the parent process and any child processes.
* **Process Tree Termination**:
  Timeout enforcement actively terminates child process trees recursively (`psutil.Process.children(recursive=True)` or Windows `taskkill /F /T /PID`) to prevent orphaned zombie processes.
* **Output Stream Caps**:
  Subprocess stdout and stderr are capped at 2KB for diagnostics, with an absolute 100KB streaming limit to protect against infinite print loops.

---

## 9. SCI-Based Energy Estimation Methodology

Energy consumption is modeled following the **Software Carbon Intensity (SCI)** specification:

$$E = (P_{\text{cpu}} + P_{\text{mem}}) \times t$$

### 1. Active CPU Power Model
$$P_{\text{cpu}} = P_{\text{cpu\_idle}} + \min\left(\frac{\text{CPU\_utilization}}{100}, 1.0\right) \times (P_{\text{cpu\_tdp}} - P_{\text{cpu\_idle}})$$

* **$P_{\text{cpu\_tdp}}$**: Thermal Design Power (TDP) or maximum active power in Watts (configured via `--cpu-power`).
* **$P_{\text{cpu\_idle}}$**: Baseline idle CPU power in Watts (default: 0.0W; configured via `--cpu-idle-power`). Must satisfy $P_{\text{cpu\_idle}} \le P_{\text{cpu\_tdp}}$.
* **Multi-Core Utilization Clamping**: Multi-core systems can report CPU utilization exceeding 100% (e.g. 200% for 2 fully loaded cores). Utilization is strictly clamped at 1.0 (100% of TDP capacity), ensuring calculated CPU power **never exceeds configured TDP**.

### 2. Memory (RAM) Power Model
$$P_{\text{mem}} = P_{\text{mem\_per\_gb}} \times \text{Memory\_GB}$$

* **$P_{\text{mem\_per\_gb}}$**: Memory power factor in Watts per GB of RAM (configured via `--ram-power-per-gb`, e.g. 0.38 W/GB for DDR4).
* **$\text{Memory\_GB}$**: Measured peak Resident Set Size in gigabytes ($\text{RSS\_MB} / 1024$).

### 3. Total Energy Calculation
$$E_{\text{Joules}} = (P_{\text{cpu}} + P_{\text{mem}}) \times \frac{\text{median\_ms}}{1000}$$
$$E_{\text{kWh}} = \frac{E_{\text{Joules}}}{3{,}600{,}000}$$

### 4. Direct Hardware Measurements
When hardware instrumentation readings are provided (via RAPL, perf, or physical meters), direct measurements override the power model and are tagged with `status="measured"` and `method="measured"`.

### 5. Energy Comparison Rules
* Comparisons are valid **only** when both original and optimized runs succeed.
* Comparisons between mixed methodologies (e.g. one measured, one model-estimated) are marked **invalid** to prevent invalid comparisons.

---

## 10. Carbon Intensity Registry & Provenance

Carbon emissions are calculated from energy consumption:

$$C = \frac{E_{\text{kWh}} \times I_{\text{grid}}}{1000} \quad [\text{kg emissions}]$$

### Mandatory Provenance Policy
 universal, undocumented, or fabricated carbon intensity values are prohibited. Every carbon calculation requires complete provenance:
1. **Source Authority**: Verifiable data source or publication.
2. **Region**: Geographic grid region code.
3. **Applicable Period**: Published calendar year or date range.
4. **Metric**: Explicit distinction between greenhouse gas equivalents (`CO2e`) and carbon dioxide only (`CO2`).

### Curated Regional Presets (`registry.py`)

| Preset Code | Region | Factor | Metric | Published Period | Data Source |
|:---|:---|:---:|:---:|:---:|:---|
| `US` | United States (National) | 373.35 g/kWh | **CO2** | 2022 | US EPA eGRID 2022 (823.1 lb CO2/MWh generation-based) |
| `US-CA` | California (CAMX Subregion) | 225.62 g/kWh | **CO2** | 2022 | US EPA eGRID 2022 (497.4 lb CO2/MWh generation-based) |
| `DE` | Germany (National Grid) | 380.00 g/kWh | **CO2** | 2023 | Umweltbundesamt (UBA) Direct Emissions Report 2023 |
| `FR` | France (Metropolitan Grid) | 32.40 g/kWh | **CO2e** | 2023 | RTE Bilan Électrique 2023 (Production Intensity) |
| `UK` | United Kingdom (National Grid) | 177.00 g/kWh | **CO2e** | 2023 | UK DESNZ Greenhouse Gas Reporting 2023 Generation Factor |
| `IN` | India (National Grid) | 715.00 g/kWh | **CO2** | 2022-2023 | Central Electricity Authority (CEA) CO2 Baseline Database v19 |

### Carbon Comparison Rules
* Candidates must use identical grid intensity factors, sources, regions, periods, and metrics.
* Any mismatch between candidate metrics or between a candidate's metric and its own provenance invalidates the comparison.

---

## 11. Interpreting Results

### Example: Running Comparative Benchmark
```bash
python -m services.analysis.cli benchmark \
  --original src/search_orig.py \
  --optimized src/search_opt.py \
  --cpu-power 65.0 \
  --grid-preset US
```

### JSON Response Analysis:
```json
{
  "status": "completed",
  "is_valid_comparison": true,
  "original": {
    "status": "success",
    "timing": { "median_ms": 120.4, "mean_ms": 122.1, "iterations": 5 },
    "resources": { "cpu_percent": 98.2, "peak_memory_mb": 14.5, "cpu_status": "measured" },
    "energy": { "status": "estimated", "method": "model_based", "joules": 7.6851 },
    "carbon": { "status": "estimated", "metric": "CO2", "g_co2e": 0.000797 }
  },
  "optimized": {
    "status": "success",
    "timing": { "median_ms": 40.1, "mean_ms": 40.5, "iterations": 5 },
    "resources": { "cpu_percent": 95.0, "peak_memory_mb": 14.2, "cpu_status": "measured" },
    "energy": { "status": "estimated", "method": "model_based", "joules": 2.4762 },
    "carbon": { "status": "estimated", "metric": "CO2", "g_co2e": 0.000257 }
  },
  "speedup": 3.0,
  "time_improvement_percent": 66.69,
  "energy_comparison": {
    "is_valid_comparison": true,
    "energy_savings_joules": 5.2089,
    "energy_savings_percent": 66.79
  },
  "carbon_comparison": {
    "is_valid_comparison": true,
    "carbon_savings_gco2e": 0.00054,
    "carbon_savings_percent": 66.79
  },
  "comparison_summary": "Optimized code is 3.00x as fast (66.7% time reduction). Saved 5.2089 J (66.8%) and 0.0005 gCO2 (US EPA eGRID 2022)."
}
```

* **Speedup**: $\frac{120.4\,\text{ms}}{40.1\,\text{ms}} = 3.00\times$ faster execution.
* **Energy Savings**: $7.6851\,\text{J} - 2.4762\,\text{J} = 5.2089\,\text{J}$ reduction ($66.8\%$).
* **Carbon Savings**: $0.00054\,\text{gCO}_2$ avoided using the official US EPA eGRID 2022 generation intensity ($373.35\,\text{gCO}_2/\text{kWh}$).
* **Actionability**: Candidate provides significant energy and latency gains with 100% verified syntax and signature preservation.

