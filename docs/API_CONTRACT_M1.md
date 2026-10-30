# API Contract — Member 1: AI/ML Intelligence Service

> **Base URL**: `http://localhost:8001`  
> **Version**: `0.1.0`  
> **Format**: JSON over HTTP. All responses include `service_version`.  
> **Value-kind guarantee**: every numeric field in every response carries a `value_kind` tag:  
> `"measured" | "estimated" | "predicted" | "unavailable"`

---

## GET `/health`

Liveness check. Always available in both mock and live mode.  
`/health` is the only endpoint that does not require a request body.

### Response `200 OK`

```json
{
  "service_version": "0.1.0",
  "status": "ok",
  "mode": "mock",
  "ml_model_loaded": false
}
```

| Field | Type | Notes |
|---|---|---|
| `service_version` | `string` | Semver string |
| `status` | `"ok"` | Always `"ok"` if service is running |
| `mode` | `"mock" \| "live"` | Member 3 uses this to detect mock mode |
| `ml_model_loaded` | `boolean` | True only when a `.joblib` artefact is present |

---

## POST `/detect`

Detect inefficiency opportunities from an AST feature vector supplied by Member 2.

### Request Body

```json
{
  "features": {
    "file_path": "src/example.py",
    "symbol": "process_batch",
    "language": "python",
    "cyclomatic_complexity": 12,
    "loop_depth": 3,
    "has_nested_loops": true,
    "repeated_calls_in_loop": true,
    "large_alloc_in_loop": false,
    "has_unsafe_eval": false,
    "has_side_effects": false,
    "loc": 45,
    "source_range": { "start_line": 10, "end_line": 55 }
  }
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `features.file_path` | `string` | ✓ | Relative path to the source file |
| `features.symbol` | `string` | ✓ | Function / method name |
| `features.language` | `string` | ✓ | e.g. `"python"` |
| `features.cyclomatic_complexity` | `int ≥ 0` | ✓ | McCabe CC from Member 2 |
| `features.loop_depth` | `int ≥ 0` | ✓ | Maximum nesting depth of loops |
| `features.has_nested_loops` | `bool` | ✓ | |
| `features.repeated_calls_in_loop` | `bool` | ✓ | |
| `features.large_alloc_in_loop` | `bool` | ✓ | |
| `features.has_unsafe_eval` | `bool` | ✓ | eval()/exec() present → safety veto |
| `features.has_side_effects` | `bool` | ✓ | I/O or DB mutation → safety veto |
| `features.loc` | `int ≥ 0` | ✓ | Lines of code |
| `features.source_range` | `object` | ✓ | `{ start_line, end_line }` |

### Response `200 OK`

```json
{
  "service_version": "0.1.0",
  "opportunity_id": "00000000-0000-0000-0000-000000000001",
  "file_path": "src/example.py",
  "symbol": "process_batch",
  "pattern": "R-LOOP-NESTED",
  "is_opportunity": true,
  "confidence": {
    "value": 0.92,
    "value_kind": "predicted"
  },
  "confidence_kind": "rule_based",
  "safety_vetoed": false,
  "veto_reason": null,
  "features": { "...": "echo of input features" }
}
```

| Field | Type | Notes |
|---|---|---|
| `opportunity_id` | `UUID` | Stable ID to pass to `/generate` and `/rank` |
| `pattern` | `string \| null` | Rule ID that fired (e.g. `"R-LOOP-NESTED"`) |
| `is_opportunity` | `bool` | `false` when safety-vetoed or no rule fires |
| `confidence.value` | `float 0–1` | Detection confidence |
| `confidence.value_kind` | `"predicted"` | Always predicted (static analysis) |
| `confidence_kind` | `"rule_based" \| "predicted"` | Source of confidence |
| `safety_vetoed` | `bool` | If `true`, do NOT call `/generate` |
| `veto_reason` | `string \| null` | Human-readable veto explanation |

### Safety Veto Example

```json
{
  "service_version": "0.1.0",
  "opportunity_id": "00000000-0000-0000-0000-000000000099",
  "file_path": "src/risky.py",
  "symbol": "run_script",
  "pattern": "R-UNSAFE-EVAL",
  "is_opportunity": false,
  "confidence": { "value": 1.0, "value_kind": "predicted" },
  "confidence_kind": "rule_based",
  "safety_vetoed": true,
  "veto_reason": "eval()/exec() detected in candidate scope.",
  "features": { "...": "..." }
}
```

---

## POST `/generate`

Generate an optimized candidate patch using the selected LLM provider.

> **Note**: Only call `/generate` when `detect.safety_vetoed == false`.

### Request Body

```json
{
  "opportunity_id": "00000000-0000-0000-0000-000000000001",
  "original_code": "def process_batch(items):\n    result = []\n    for group in items:\n        for item in group:\n            result.append(transform(item))\n    return result",
  "language": "python",
  "pattern": "R-LOOP-NESTED",
  "provider": "demo"
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `opportunity_id` | `UUID` | ✓ | From `/detect` response |
| `original_code` | `string` | ✓ | Full source of the target function |
| `language` | `string` | ✓ | e.g. `"python"` |
| `pattern` | `string` | ✓ | Pattern from `/detect` |
| `provider` | `"demo" \| "groq" \| "ollama"` | — | Default: `"demo"` |

### Response `200 OK`

```json
{
  "service_version": "0.1.0",
  "candidate_id": "00000000-0000-0000-0000-000000000002",
  "opportunity_id": "00000000-0000-0000-0000-000000000001",
  "optimized_code": "def process_batch(items):\n    return [transform(item) for group in items for item in group]",
  "explanation": "Replaced nested loop with a single-pass list comprehension, eliminating O(n²) allocation overhead.",
  "origin": "demo",
  "provider": "demo",
  "label": "Demo Candidate",
  "value_kind": "unavailable"
}
```

| Field | Type | Notes |
|---|---|---|
| `candidate_id` | `UUID` | Stable ID to pass to `/rank` |
| `origin` | `string` | Always set by our code — never from model |
| `provider` | `string` | Always set by our code — never from model |
| `label` | `"Demo Candidate" \| null` | Set only for `demo` provider |
| `value_kind` | `"unavailable"` | Always `unavailable` pre-benchmarking |

### Error `502 Bad Gateway`

```json
{ "detail": "Groq returned non-JSON after 2 attempts. Raw: ..." }
```

---

## POST `/rank`

Rank a list of candidates through the three-gate pipeline.  
Metrics come from Member 2 (benchmarking + energy estimation).

### Request Body

```json
{
  "candidates": [
    {
      "candidate_id": "00000000-0000-0000-0000-000000000002",
      "opportunity_id": "00000000-0000-0000-0000-000000000001",
      "safety_vetoed": false,
      "verification_passed": true,
      "runtime_speedup":   { "value": 1.8,  "value_kind": "measured" },
      "memory_reduction":  { "value": 0.12, "value_kind": "estimated" },
      "energy_saving":     { "value": 0.09, "value_kind": "estimated" },
      "quality_delta":     { "value": 0.03, "value_kind": "predicted" }
    }
  ]
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `safety_vetoed` | `bool` | ✓ | Gate 1 — vetoed → no rank |
| `verification_passed` | `bool \| null` | ✓ | Gate 2 — must be `true` to score |
| `runtime_speedup` | `MetricValue \| null` | — | From Member 2 benchmark |
| `memory_reduction` | `MetricValue \| null` | — | From Member 2 benchmark |
| `energy_saving` | `MetricValue \| null` | — | From Member 2 energy estimator |
| `quality_delta` | `MetricValue \| null` | — | From our radon evaluation |

### Response `200 OK`

```json
{
  "service_version": "0.1.0",
  "ranked": [
    {
      "candidate_id": "00000000-0000-0000-0000-000000000002",
      "status": "verified",
      "evidence_tier": "measured",
      "score": { "value": 0.7406, "value_kind": "estimated" },
      "score_breakdown": {
        "runtime_speedup":  { "value": 1.8,  "value_kind": "measured" },
        "memory_reduction": { "value": 0.12, "value_kind": "estimated" },
        "energy_saving":    { "value": 0.09, "value_kind": "estimated" },
        "quality_delta":    { "value": 0.03, "value_kind": "predicted" }
      },
      "rank": 1
    }
  ]
}
```

| Field | Type | Notes |
|---|---|---|
| `status` | `"verified" \| "unverified" \| "vetoed"` | Gate outcome |
| `evidence_tier` | `"measured" \| "estimated" \| "demo_only" \| "none"` | Best evidence available |
| `score.value_kind` | `ValueKind` | Weakest kind among contributing metrics |
| `rank` | `int \| null` | `null` when not rankable (vetoed/unverified) |

### Vetoed Candidate Example

```json
{
  "candidate_id": "...",
  "status": "vetoed",
  "evidence_tier": "none",
  "score": null,
  "score_breakdown": null,
  "rank": null
}
```

---

## POST `/feedback`

Log a developer Accept/Reject decision.  
**Nothing is stored unless `consent: true`.**

### Request Body

```json
{
  "candidate_id": "00000000-0000-0000-0000-000000000002",
  "opportunity_id": "00000000-0000-0000-0000-000000000001",
  "decision": "accept",
  "consent": true,
  "pattern": "R-LOOP-NESTED",
  "score": 0.74,
  "features_snapshot": {
    "cyclomatic_complexity": 12,
    "loop_depth": 3,
    "loc": 45
  }
}
```

| Field | Type | Required | Notes |
|---|---|---|---|
| `decision` | `"accept" \| "reject"` | ✓ | |
| `consent` | `bool` | ✓ | Nothing logged if `false` |
| `features_snapshot` | `object \| null` | — | Anonymised features only — NO raw source |

> ⚠️ **HARD RULE**: `features_snapshot` must NOT contain `file_path`, `symbol`, or raw source code. The caller is responsible for stripping these before sending.

### Response `200 OK` (with consent)

```json
{
  "service_version": "0.1.0",
  "logged": true,
  "message": "Feedback logged successfully."
}
```

### Response `200 OK` (without consent)

```json
{
  "service_version": "0.1.0",
  "logged": false,
  "message": "Feedback not logged: consent was not given."
}
```

---

## MetricValue Schema (shared)

Every numeric field uses this wrapper:

```json
{
  "value": 1.8,
  "value_kind": "measured"
}
```

| `value_kind` | Meaning |
|---|---|
| `measured` | Empirically measured by Member 2's benchmarking engine |
| `estimated` | Calculated via a model (SCI/TDP energy model) |
| `predicted` | Static analysis prediction (radon CC, ML model) |
| `unavailable` | Metric not yet available (pre-benchmarking) |

---

## Rule IDs Reference

| Rule ID | Pattern | Safety Veto? |
|---|---|---|
| `R-LOOP-NESTED` | Nested loop depth ≥ threshold | No |
| `R-COMPLEXITY-HIGH` | Cyclomatic complexity ≥ threshold | No |
| `R-REPEATED-CALL` | Same expensive call inside loop | No |
| `R-MEMORY-ALLOC` | Large allocation inside hot loop | No |
| `R-UNSAFE-EVAL` | `eval()`/`exec()` in scope | **Yes — absolute** |
| `R-SIDE-EFFECT` | I/O or DB mutation in scope | **Yes — absolute** |
