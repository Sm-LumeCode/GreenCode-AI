# GreenCode AI: Extension <-> Python Backend JSON Contracts

This document specifies the communication protocol and JSON data contracts between the GreenCode AI VS Code Extension (TypeScript) and the GreenCode AI Python engine (`greencode`).

---

## 1. Architectural Strategy

To adhere strictly to the principle of **zero modifications to existing Python backend modules** and avoid inventing fake REST APIs:
- Communication occurs via a lightweight Python bridge (`extension/python/bridge.py`) executed as a subprocess over standard I/O (stdin/stdout) with UTF-8 encoding.
- Diagnostic and log outputs are streamed to `stderr` and rendered into the dedicated **GreenCode AI** VS Code Output Channel.
- Structured payloads are printed cleanly to `stdout` as single-line or pretty-printed JSON.
- This contract is designed to map directly to the **Language Server Protocol (LSP)** for subsequent architectural phases.

---

## 2. Environment & Health Check Contract

### Command
```bash
python extension/python/bridge.py check-env [--backend-path <path>]
```

### Response Schema (`stdout`)
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "EnvCheckResponse",
  "type": "object",
  "required": ["status", "data"],
  "properties": {
    "status": {
      "type": "string",
      "enum": ["success", "warning", "error"]
    },
    "data": {
      "type": "object",
      "required": ["python_version", "executable", "repo_path_found", "ready"],
      "properties": {
        "python_version": { "type": "string" },
        "executable": { "type": "string" },
        "repo_path_found": { "type": "boolean" },
        "repo_path": { "type": "string" },
        "dependencies": {
          "type": "object",
          "properties": {
            "sklearn": {
              "type": "object",
              "properties": {
                "available": { "type": "boolean" },
                "version": { "type": "string" }
              }
            },
            "psutil": {
              "type": "object",
              "properties": {
                "available": { "type": "boolean" },
                "version": { "type": "string" }
              }
            },
            "numpy": {
              "type": "object",
              "properties": {
                "available": { "type": "boolean" },
                "version": { "type": "string" }
              }
            }
          }
        },
        "greencode_modules": {
          "type": "object",
          "properties": {
            "adapter": { "type": "boolean" },
            "detector": { "type": "boolean" },
            "ai_provider": { "type": "boolean" }
          }
        },
        "ready": { "type": "boolean" }
      }
    }
  }
}
```

---

## 3. File Analysis Contract

Analyzes a single source file, computes AST feature vectors, executes the `MLOptimizationDetector`, and produces candidate patches via `BaseAIProvider`.

### Command
```bash
python extension/python/bridge.py analyze --file <path> [--stdin] [--backend-path <path>]
```
- If `--stdin` is set, code text is read from standard input (enables real-time analysis of unsaved/dirty editor buffers).

### Success Response Schema (`stdout`)
```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "AnalysisResponse",
  "type": "object",
  "required": ["status", "file", "language", "summary", "opportunities"],
  "properties": {
    "status": {
      "type": "string",
      "enum": ["success"]
    },
    "file": { "type": "string" },
    "language": { "type": "string", "example": "Python" },
    "summary": {
      "type": "object",
      "required": ["total_functions_analyzed", "opportunities_found"],
      "properties": {
        "total_functions_analyzed": { "type": "integer" },
        "opportunities_found": { "type": "integer" }
      }
    },
    "opportunities": {
      "type": "array",
      "items": {
        "type": "object",
        "required": [
          "id",
          "function_name",
          "line_start",
          "line_end",
          "category",
          "priority",
          "confidence",
          "reason",
          "features",
          "patch"
        ],
        "properties": {
          "id": { "type": "string" },
          "function_name": { "type": "string" },
          "line_start": { "type": "integer" },
          "line_end": { "type": "integer" },
          "category": {
            "type": "string",
            "enum": [
              "REPEATED_COMPUTATION",
              "INEFFICIENT_LOOP",
              "ALGORITHMIC_COMPLEXITY",
              "EXCESSIVE_ALLOCATION",
              "REDUNDANT_IO",
              "N_PLUS_ONE_QUERY",
              "GENERAL"
            ]
          },
          "priority": {
            "type": "string",
            "enum": ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
          },
          "confidence": { "type": "number", "minimum": 0.0, "maximum": 1.0 },
          "reason": { "type": "string" },
          "features": {
            "type": "object",
            "properties": {
              "cyclomatic_complexity": { "type": "integer" },
              "loop_depth": { "type": "integer" },
              "nested_loops": { "type": "integer" },
              "function_calls": { "type": "integer" },
              "memory_allocations": { "type": "integer" },
              "io_operations": { "type": "integer" },
              "db_calls": { "type": "integer" },
              "code_size_loc": { "type": "integer" },
              "repeated_computations": { "type": "integer" },
              "raw_ast_tokens": { "type": "integer" }
            }
          },
          "patch": {
            "type": "object",
            "required": [
              "line_start",
              "line_end",
              "original_code",
              "optimized_code",
              "explanation",
              "category",
              "confidence"
            ],
            "properties": {
              "line_start": { "type": "integer" },
              "line_end": { "type": "integer" },
              "original_code": { "type": "string" },
              "optimized_code": { "type": "string" },
              "explanation": { "type": "string" },
              "category": { "type": "string" },
              "confidence": { "type": "number" }
            }
          }
        }
      }
    },
    "all_features": {
      "type": "array",
      "items": { "type": "object" }
    }
  }
}
```

### Error Response Schema (`stdout`)
```json
{
  "status": "error",
  "error_code": "SYNTAX_ERROR" | "BACKEND_NOT_FOUND" | "FILE_NOT_FOUND" | "IMPORT_ERROR",
  "message": "Human-readable description of the error."
}
```

---

## 4. Verification & Benchmark Contract (Extended Pipeline)

Validates candidate code patches inside an isolated temporary sandbox (`SandboxVerificationEngine`), measures empirical resource consumption (`EmpiricalBenchmarkEngine`), and calculates SCI TDP energy and operational carbon savings (`SCIEnergyEstimator`, `OperationalCarbonEstimator`).

### Proposed JSON Payload
```json
{
  "status": "success",
  "file": "calculator.py",
  "opportunity_id": "opp-0-compute_totals",
  "verification": {
    "passed": true,
    "total_tests": 1,
    "passed_tests": 1,
    "failed_tests": 0,
    "output": "Ran 1 test in 0.002s\nOK"
  },
  "benchmarking": {
    "original": {
      "median_time_ms": 59.75,
      "cpu_percent": 12.4,
      "peak_memory_mb": 7.8,
      "runs": 3
    },
    "optimized": {
      "median_time_ms": 23.90,
      "cpu_percent": 10.1,
      "peak_memory_mb": 7.8,
      "runs": 3
    },
    "runtime_diff_pct": 60.0
  },
  "energy_estimation": {
    "methodology": "SCI TDP Model (CPU 45W + RAM 0.38W/GB)",
    "original_energy_joules": 0.1346,
    "optimized_energy_joules": 0.0538,
    "energy_diff_pct": 60.0,
    "is_estimated": true
  },
  "carbon_estimation": {
    "grid_intensity_g_kwh": 475.0,
    "original_carbon_g_co2": 0.000018,
    "optimized_carbon_g_co2": 0.000007,
    "carbon_diff_pct": 60.0,
    "is_estimated": true
  },
  "rank_score": 53.5
}
```

---

## 5. Learning Loop & Experiment Feedback Contract

When a developer reviews a proposed optimization and clicks **[Accept]** or **[Reject]**, the decision and associated metrics are recorded into `ExperimentStore` (`greencode_experiments.db`).

### Command
```bash
python extension/python/bridge.py record-feedback \
  --file <filepath> \
  --decision <accept|reject> \
  --category <category> \
  --confidence <float> \
  --explanation <string> \
  --line-start <int> \
  --line-end <int>
```

### Response Schema
```json
{
  "status": "success",
  "stats": {
    "total_experiments": 5,
    "accepted_optimizations": 4
  }
}
```

---

## 6. Mapping to VS Code Extension Features

| Python Backend Artifact | Extension Representation | User Experience |
|-------------------------|--------------------------|-----------------|
| `CodeFeatureVector` | Diagnostics Data | Inspect complexity, depth, allocations in hover/tooltips |
| `DetectionResult` | Editor Squiggles & CodeLens | `🌿 GreenCode: REPEATED_COMPUTATION (90% conf)` |
| `CandidatePatch` | `vscode.diff` Provider | Side-by-side Green Diff with unified highlighting |
| Accept Action | `WorkspaceEdit` & File Save | One-click patch application + SQLite feedback logging |
| Reject Action | Feedback Logging | Retains original code + records negative sample for ML retraining |
