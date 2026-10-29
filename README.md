# GreenCode AI

> **AI/ML-Based Cross-Language Sustainable Code Optimization**

GreenCode AI is a developer tool that analyzes software repositories to detect computationally inefficient code, generates candidate optimizations, verifies correctness via isolated sandboxes, empirically measures runtime/resource usage, estimates energy and carbon savings, and ranks proposals for developer review.

## Key Features

- **Genuine ML Opportunity Detector**: Scikit-Learn supervised model trained on AST feature vectors (cyclomatic complexity, loop depth, function call frequency, memory allocation, repeated computations).
- **Extensible Language Adapter Architecture**: Modular design supporting Python, JavaScript/TypeScript, SQL, Java, etc.
- **Provider-Agnostic AI Engine**: Clean `AIProvider` interface supporting LLMs and local optimization engines.
- **Strict Sandbox Verification**: Candidates are built and tested in isolated temporary worktrees. Patches that break tests are **immediately discarded**.
- **Empirical Benchmarking**: Real high-precision runtime measurements, CPU % utilization, and memory usage (MB) using `psutil`.
- **Software Carbon Intensity (SCI) Energy Modeling**: Defensible TDP-scaled energy (Joules/kWh) and operational carbon ($gCO_2$) impact estimates.
- **Interactive Green Diff**: Clean side-by-side diff with Accept/Reject workflow.
- **Learning Loop**: Experiment store (`SQLite`) tracking metrics and developer choices for continuous ML retraining.

---

## Quick Start

### 1. Installation
```bash
pip install -r requirements.txt
```

### 2. Run GreenCode AI Pipeline
```bash
python -m greencode.cli.main --repo examples/python_sample --test-cmd "python -m unittest test_calculator.py"
```

---

## Project Structure

- `greencode/core`: Abstract interfaces, dataclasses, and repository scanner.
- `greencode/adapters`: Language adapters (Python AST adapter implemented).
- `greencode/ml`: Scikit-learn detector and candidate ranker.
- `greencode/ai`: AI Code Optimization Engine.
- `greencode/verification`: Temporary worktree sandbox and test runner.
- `greencode/benchmarking`: High-precision measurement engine.
- `greencode/energy`: SCI-aligned energy and carbon impact estimators.
- `greencode/storage`: SQLite experiment feedback store.
- `greencode/cli`: CLI orchestrator.
- `extension`: VS Code extension (TypeScript) for inline diagnostics, CodeLens, Green Diff review, and feedback loop.
- `docs/ARCHITECTURE.md`: Complete architecture and technical specification.
