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

Provider entries describe configuration only, not successful connection, authentication, or generation. Mock transport tests do not establish real Groq or Ollama operation. The ML detector is not adopted; rules are authoritative. Synthetic evaluation does not establish real-code generalization. Missing verification, benchmark, energy, or carbon values must remain unavailable. Member 3 owns complete Member 1–Member 2 application orchestration.

### Response `200 OK`

```json
{
  "service_version": "0.1.0",
  "status": "ok",
  "mode": "mock",
  "ml_model_loaded": false,
  "ml_adopted": false,
  "providers": {
    "demo": "configured (local deterministic provider)",
    "groq": "unconfigured (missing GROQ_API_KEY)",
    "ollama": "configured (connectivity not checked)"
  }
}
```

| Field | Type | Notes |
|---|---|---|
| `service_version` | `string` | Semver string |
| `status` | `"ok"` | Always `"ok"` if service is running |
| `mode` | `"mock" \| "live"` | Member 3 uses this to detect mock mode |
| `ml_model_loaded` | `boolean` | True only when an adopted, versioned, feature-compatible artifact loads successfully |
| `ml_adopted` | `boolean` | False unless a model passes the evaluation gate and runtime compatibility checks |
| `providers` | `object<string,string>` | Configuration status only; configured providers have not been connectivity-tested |

Generation `status` meanings: `ok` is a successful primary response; `fallback:<reason>` is a successful response after a provider error; `refused` is an explicit safety refusal and is not a successful candidate. `/generate` returns HTTP 200 with `status: "refused"`, an empty `optimized_code`, and the provider's `refusal` reason so callers can distinguish the refusal from a provider failure. Provider errors, timeouts, and malformed outputs produce an API error when no valid fallback candidate is available. An explicit refusal is preserved and stops fallback.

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
  "provider": "demo",
  "category": "RUNTIME",
  "target_start_line": 1,
  "target_end_line": 8
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| `opportunity_id` | `UUID` | ✓ | From `/detect` response |
| `original_code` | `string` | ✓ | Full source of the target function |
| `language` | `string` | ✓ | e.g. `"python"` |
| `pattern` | `string` | ✓ | Pattern from `/detect` |
| `provider` | `"demo" \| "groq" \| "ollama"` | — | Default: `"demo"` |
| `category` | `string \| null` | — | Optimization category included in the shared prompt |
| `target_start_line`, `target_end_line` | `int \| null` | — | Optional one-based source range; surrounding lines are context only |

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
      "quality_delta":     { "value": 0.03, "value_kind": "predicted" },
      "risk_score": 0.1,
      "complexity_score": 0.2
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
| `risk_score`, `complexity_score` | `float 0..1 \| null` | — | Optional assessed penalties; missing values are neutral |

Only safety-cleared, verified candidates with measured or estimated performance evidence and positive post-penalty score are ranked. Performance inputs are clipped to `[0,1]`; speed uses a `[-0.05, 0.05]` dead zone after subtracting baseline speedup. YAML weights are speed `0.55`, memory `0.15`, energy `0.25`, predicted quality delta `0.05`; penalties are risk `0.25` and complexity `0.10`. Missing metrics stay unavailable in the breakdown. The score is clipped to `[0,1]` and includes a text explanation.

### Response `200 OK`

```json
{
  "service_version": "0.1.0",
  "ranked": [
    {
      "candidate_id": "00000000-0000-0000-0000-000000000002",
      "status": "verified",
      "evidence_tier": "measured",
      "score": { "value": 0.4375, "value_kind": "predicted" },
      "score_breakdown": {
        "runtime_speedup":  { "value": 1.8,  "value_kind": "measured" },
        "memory_reduction": { "value": 0.12, "value_kind": "estimated" },
        "energy_saving":    { "value": 0.09, "value_kind": "estimated" },
        "quality_delta":    { "value": 0.03, "value_kind": "predicted" }
      },
      "rank": 1,
      "explanation": "Score 0.438 from normalized utility 0.482; risk penalty 0.025, complexity penalty 0.020."
    }
  ]
}
```

| Field | Type | Notes |
|---|---|---|
| `status` | `"verified" \| "unverified" \| "vetoed" \| "not_recommended"` | Gate and positive-utility outcome |
| `evidence_tier` | `"measured" \| "estimated" \| "demo_only" \| "none"` | Best evidence available |
| `score.value_kind` | `ValueKind` | Weakest kind among contributing metrics |
| `rank` | `int \| null` | `null` when vetoed, unverified, lacking evidence, or having no positive utility |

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

> **Privacy enforcement**: the server persists only explicit bounded scalar allowlists and drops unknown/sensitive feature values. Unknown top-level fields are rejected. The JSONL persistence layer generates a UUID v4 event ID and a UTC timestamp in canonical `YYYY-MM-DDTHH:MM:SS.ffffffZ` form immediately before append; caller-supplied IDs/timestamps are not accepted by this API or trusted by the direct logger. Raw code is never persisted, even with raw-code consent. Logging still requires server-side logging configuration and explicit consent. These are feedback logger guarantees, not a claim that the entire system is privacy-proof. Client-side stripping is recommended but is not trusted as the privacy boundary. The documented `code_region_hash` is a caller-supplied SHA-256 hash when available; absent hash is stored as unavailable, never synthesized from candidate identifiers.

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
