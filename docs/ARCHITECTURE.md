# GreenCode AI Architecture & Design Specification

## System Overview

**GreenCode AI** is an AI/ML-driven cross-language sustainable code optimization tool designed to analyze software repositories, identify computational bottlenecks, propose candidate optimizations, verify correctness via isolated sandbox execution, empirically measure performance gains, estimate operational energy and carbon savings, and learn from developer feedback.

Core Principle: **AI proposes -> Verification validates -> Measurement evaluates -> Developer decides.**

---

## Folder Structure

```text
d:\GreenCode-AI\
├── docs/
│   └── ARCHITECTURE.md          # Full architectural specification
├── greencode/
│   ├── __init__.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── interfaces.py        # Abstract base classes & contracts
│   │   ├── types.py             # Data structs (FeatureVector, Metrics, Candidates)
│   │   └── scanner.py           # Repository scanner & dependency graph
│   ├── adapters/
│   │   ├── __init__.py
│   │   ├── base.py              # Extensible LanguageAdapter interface
│   │   └── python_adapter.py    # AST parser & feature extractor for Python
│   ├── ai/
│   │   ├── __init__.py
│   │   └── provider.py          # Provider-agnostic LLM/Code Optimization Engine
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── detector.py          # Supervised ML model (RandomForest) for opportunity detection
│   │   └── ranker.py            # Multi-objective candidate ranking model
│   ├── verification/
│   │   ├── __init__.py
│   │   └── sandbox.py           # Worktree isolation & test validation engine
│   ├── benchmarking/
│   │   ├── __init__.py
│   │   └── engine.py            # High-precision runtime, CPU & memory measurement engine
│   ├── energy/
│   │   ├── __init__.py
│   │   └── estimator.py         # SCI-aligned TDP Energy & Carbon impact estimators
│   ├── storage/
│   │   ├── __init__.py
│   │   └── database.py          # SQLite experiment database for ML retraining loop
│   └── cli/
│       ├── __init__.py
│       └── main.py              # CLI entrypoint & pipeline orchestrator
├── examples/
│   └── python_sample/           # End-to-end executable test repository
│       ├── calculator.py
│       └── test_calculator.py
├── requirements.txt             # Project dependencies
└── README.md                    # Setup and usage guide
```

---

## Core Component Interfaces

1. **`LanguageAdapter`**:
   - `detect_language(filepath: str) -> bool`
   - `parse_ast(code: str) -> AST`
   - `extract_features(filepath: str, code: str) -> List[CodeFeatureVector]`
   - `validate_syntax(code: str) -> bool`

2. **`OptimizationDetector`**:
   - `predict_opportunity(features: CodeFeatureVector) -> DetectionResult`

3. **`AIProvider`**:
   - `generate_optimization(...) -> CandidatePatch`
   - `explain_optimization(...) -> str`

4. **`VerificationEngine`**:
   - `verify_candidate(repo_path, rel_filepath, original_code, candidate_patch, test_command) -> TestResult`

5. **`BenchmarkEngine`**:
   - `benchmark(command_or_script, iterations, cwd) -> BenchmarkMetrics`

6. **`EnergyEstimator` & `CarbonEstimator`**:
   - `estimate_energy(metrics: BenchmarkMetrics) -> EnergyEstimate`
   - `estimate_carbon(energy: EnergyEstimate, grid_intensity: float) -> CarbonEstimate`

7. **`OptimizationRanker`**:
   - `rank_candidates(candidates: List[VerifiedCandidate]) -> List[VerifiedCandidate]`

---

## Technology Decisions

- **Language / Runtime**: Python 3.14+ (Optimal for ML modeling, AST analysis, and cross-platform hardware metrics collection).
- **AST Parsing**: Native `ast` module for Python; modular adapter pattern for JS/TS (Babel/Esprima), SQL (sqlglot), and Java (javalang).
- **ML Detection Model**: `scikit-learn` `RandomForestClassifier` trained on AST metrics (cyclomatic complexity, loop depth, nested loops, function call frequency, memory allocations, IO/DB operations).
- **Benchmarking Engine**: High-precision `time.perf_counter_ns()` with process resource polling via `psutil`.
- **Energy Estimation**: Software Carbon Intensity (SCI) framework utilizing TDP-scaled CPU and RAM power models:
  $$E = (P_{\text{cpu\_max}} \times \text{CPU\_util} + P_{\text{mem\_per\_gb}} \times \text{Mem\_GB}) \times \text{Time\_seconds}$$
- **Carbon Impact Model**: $C = E \times \text{Grid\_Carbon\_Intensity}$ (default $475\,\text{gCO}_2/\text{kWh}$).
- **Database / Learning Loop**: SQLite database (`greencode_experiments.db`) recording feature vectors, metrics diffs, test pass/fail results, and developer Accept/Reject actions.

---

## End-to-End Pipeline Workflow

```
Repository
   │
   ▼
[ 1. Repository Scanner ] ──> Language detection & layer mapping
   │
   ▼
[ 2. Feature Extraction ] ──> AST feature vector (complexity, loops, allocations)
   │
   ▼
[ 3. ML Opportunity Detector ] ──> Supervised prediction & opportunity categorization
   │
   ▼
[ 4. AI Candidate Engine ] ──> Generates optimized candidate patch
   │
   ▼
[ 5. Sandbox Verification ] ──> Copies repo to temp worktree & executes test suite
   │                           (DISCARD IF TESTS FAIL)
   ▼
[ 6. Empirical Benchmarking ] ──> Measures median runtime, CPU %, peak RAM (MB)
   │
   ▼
[ 7. Energy & Carbon Estimation ] ──> Calculates Joules, kWh & gCO2eq savings
   │
   ▼
[ 8. ML Candidate Ranking ] ──> Ranks candidates by multi-objective score
   │
   ▼
[ 9. Green Diff Review ] ──> Developer reviews Green Diff & decides [ACCEPT] / [REJECT]
   │
   ▼
[ 10. Learning Loop ] ──> Applies patch if accepted & logs data to SQLite for ML retraining
```

---

## How to Run

### Installation
```bash
pip install -r requirements.txt
```

### Run End-to-End Analysis on Sample Python Project
```bash
python -m greencode.cli.main --repo examples/python_sample --test-cmd "python -m unittest test_calculator.py"
```

---

## What Remains to be Implemented in Subsequent Phases

1. **JS/TS, SQL, Java Adapters**: Implement AST parsers for JavaScript, TypeScript, and SQL using AST libraries.
2. **LLM Provider API Integration**: Add OpenAI / Anthropic / Ollama adapters under `greencode.ai.provider.AIProvider`.
3. **Cross-Layer Optimization Graph**: Map API endpoints (Frontend) to Backend controllers and DB queries for N+1 cross-layer transformations.
4. **Developer Web / Extension Dashboard**: Build a modern web interface displaying interactive Green Diffs and project-wide impact stats.
5. **Continuous Model Retraining**: Trigger `scikit-learn` model retraining runs automatically as `greencode_experiments.db` accumulates feedback samples.

---

## Known Limitations

- Energy and operational carbon values are calculated via defensible SCI TDP-based software models and labelled explicitly as **estimates**.
- Benchmarks depend on host system CPU load and should be executed in quiet test environments for maximum stability.
