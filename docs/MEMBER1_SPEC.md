# MEMBER 1 SPEC — AI/ML Intelligence
## GreenCode AI · `services/ai-ml/`

> **Owner**: Member 1 — Senior Python/ML Engineer
> **Principle**: *AI proposes → Verification validates → Measurement evaluates → Developer decides.*
> **Last updated**: 2026-10-29

> **Evidence status (2026-11-01)**: The evaluated ML model failed adoption and is not loaded; deterministic rules remain authoritative. Its nine synthetic training features do not match the eight runtime AST/API features, so versioned artifact loading rejects incompatible schemas. Synthetic evaluation does not establish real-code generalization. The 96 mined candidates have no completed human annotations. Provider configuration is not connectivity evidence; mock tests do not establish real provider operation. Unavailable metrics remain unavailable. Member 3 owns full Member 1–Member 2 orchestration.

> **Prompt traceability limitation**: The repository contains this specification but no separate original Member 1 implementation guide or source document for Prompts 0–16. Prompt-by-prompt traceability to that missing source is unverified; no missing requirements are inferred here.

---

## 1. Ownership Boundary

Member 1 owns **`services/ai-ml/`** exclusively.
No code outside this directory is written, modified, or deleted by Member 1.

```
services/ai-ml/
├── app/
│   ├── main.py                  # FastAPI application entry-point
│   ├── routers/
│   │   ├── detect.py            # POST /detect   — opportunity detection
│   │   ├── generate.py          # POST /generate  — candidate generation
│   │   ├── rank.py              # POST /rank      — candidate ranking
│   │   └── feedback.py          # POST /feedback  — opt-in feedback logging
│   ├── components/
│   │   ├── detector/
│   │   │   ├── rules.py         # Rule-based opportunity detector (primary)
│   │   │   ├── model.py         # scikit-learn model wrapper (secondary)
│   │   │   └── pipeline.py      # Orchestrates rules → [model] → result
│   │   ├── llm_engine/
│   │   │   ├── base.py          # Abstract AIProvider interface
│   │   │   ├── demo_provider.py # Deterministic demo (no external calls)
│   │   │   ├── groq_provider.py # Groq cloud LLM provider
│   │   │   └── ollama_provider.py # Local Ollama provider
│   │   ├── ranker/
│   │   │   └── ranker.py        # Gate → evidence tier → weighted score
│   │   └── feedback/
│   │       └── logger.py        # Opt-in feedback logger (hash+features only)
│   ├── schemas/
│   │   └── models.py            # Pydantic v2 request/response models
│   └── config.py                # Settings (loaded from .env)
├── models/                      # Versioned scikit-learn artifacts; none currently adopted
├── tests/
│   ├── test_detector.py
│   ├── test_llm_engine.py
│   ├── test_ranker.py
│   └── test_feedback.py
├── .env.example                 # Template; no secrets committed
├── requirements.txt
└── README.md
```

---

## 2. Technology Stack

| Concern | Library / Version |
|---|---|
| Runtime | Python 3.11 |
| HTTP framework | FastAPI (latest stable) |
| Data validation | Pydantic v2 |
| ML / feature engineering | scikit-learn, radon |
| HTTP client (provider calls) | httpx (async) |
| Testing | pytest, pytest-asyncio, httpx (test client) |
| Model serialisation | joblib |
| Environment config | python-dotenv |

---

## 3. Sub-Components

### 3A — Opportunity Detector

**Primary path: transparent rule-based detection**

Rules evaluate AST features supplied by Member 2's code-analysis service.
Rules are expressed as typed Python functions — no black box, fully auditable.

| Rule ID | Pattern | Veto? |
|---|---|---|
| `R-LOOP-NESTED` | Nested loop depth ≥ 2 | No |
| `R-COMPLEXITY-HIGH` | Cyclomatic complexity ≥ 10 (radon) | No |
| `R-REPEATED-CALL` | Same expensive call inside loop body | No |
| `R-MEMORY-ALLOC` | Large allocation inside hot loop | No |
| `R-UNSAFE-EVAL` | `eval()`/`exec()` in optimisation target | **Safety veto** |
| `R-SIDE-EFFECT` | I/O or DB mutation in candidate scope | **Safety veto** |

**Safety vetoes are absolute**: a vetoed opportunity is never passed to the LLM engine, and the ML model cannot override a veto.

**Secondary path: scikit-learn model** (conditional)

- Intended activation only after rule ambiguity and artifact compatibility checks.
- Runtime feature input is the Member 1 `CodeFeatureVector` contract.
- Current training uses synthetic tabular features and is not compatible with runtime feature schema.
- Evaluation metrics describe held-out synthetic families, not runtime measurements or real-code generalization.
- Current model failed the adoption gate; rules are authoritative and artifacts are rejected unless format, schema, dimensions, version, and evaluation gate all match.

**Detection response schema** (abbreviated):

```json
{
  "opportunity_id": "uuid4",
  "file_path": "src/calc.py",
  "symbol": "process_batch",
  "pattern": "R-LOOP-NESTED",
  "confidence": 0.87,
  "confidence_kind": "predicted | rule_based",
  "safety_vetoed": false,
  "features": { "cyclomatic_complexity": 12, "loop_depth": 3 }
}
```

---

### 3B — LLM Optimization Engine

**Providers** (all implement `AIProvider` abstract base):

| Provider | Key | Notes |
|---|---|---|
| `demo` | none | Deterministic template; label `"Demo Candidate"` in `origin` |
| `groq` | `GROQ_API_KEY` | Cloud Groq API via `httpx` async |
| `ollama` | none | Local HTTP to `OLLAMA_BASE_URL` |

**Hard constraints on all providers**:

1. The system prompt always demands **strict JSON** output only.
2. `candidate.origin` and `candidate.provider` are **set by our code** after the model responds — never trusted from model output.
3. Demo candidates carry `origin: "demo"` and a human-readable label `"Demo Candidate"`.
4. If the model returns non-JSON or malformed JSON, the engine retries once then raises `ProviderError`; the caller receives an error response — no fabricated fallback.

**Optimization request schema** (abbreviated):

```json
{
  "opportunity_id": "uuid4",
  "original_code": "def process(items):\n  ...",
  "language": "python",
  "pattern": "R-LOOP-NESTED",
  "provider": "groq"
}
```

**Candidate response schema** (abbreviated):

```json
{
  "candidate_id": "uuid4",
  "opportunity_id": "uuid4",
  "optimized_code": "def process(items):\n  ...",
  "explanation": "Replaced nested loop with vectorised operation.",
  "origin": "groq",
  "provider": "groq",
  "label": null,
  "value_kind": "unavailable"
}
```

> `value_kind` is always `unavailable` at this stage; it becomes `measured` or `estimated` only after Member 2's benchmarking/energy steps.

---

### 3C — Candidate Ranker

Ranking is a **three-gate pipeline**; a candidate must pass every gate in order:

```
Gate 1 — Safety veto check
  └─ FAIL → status: "vetoed", rank: null
Gate 2 — Verification gate (set by Member 2's VerificationResult)
  └─ FAIL/UNVERIFIED → status: "unverified", rank: null
Gate 3 — Evidence tier assignment
  └─ tier: "measured" | "estimated" | "demo_only"
      └─ Weighted score → final rank (float 0–1)
```

**Score formula** (transparent, no ML model; `ranking/scoring.py` is authoritative):

```
u_speed  = clip(speedup - 1, dead-zone [-0.05, 0.05], range [0, 1])
u_memory = clip(memory_reduction_ratio, range [0, 1])
u_energy = clip(energy_saving_ratio, range [0, 1])
u_quality = clip(predicted positive quality delta, range [0, 1])
utility  = weighted mean over available performance metrics and predicted quality
score    = clip(utility - 0.25 * risk_score - 0.10 * complexity_score, range [0, 1])
```

Weights are loaded from `ranking/config/weights.yaml` (`speed=0.55`, `memory=0.15`, `energy=0.25`, `quality=0.05`). Risk and complexity inputs are optional bounded assessments (`0..1`); absent signals are neutral and are not represented as measured. A candidate requires verified status and at least one measured/estimated performance metric with positive post-penalty score. Values retain their individual `value_kind`; unavailable values remain unavailable. The response includes a plain-language score explanation. Legacy `RANKER_WEIGHT_*` settings remain accepted for configuration compatibility but do not override the authoritative YAML weights.

**Ranking response schema** (abbreviated):

```json
{
  "candidate_id": "uuid4",
  "status": "verified",
  "evidence_tier": "measured",
  "score": 0.4825,
  "score_breakdown": {
    "runtime_speedup": { "value": 1.8, "value_kind": "measured" },
    "memory_reduction": { "value": 0.12, "value_kind": "estimated" },
    "energy_saving": { "value": 0.09, "value_kind": "estimated" },
    "quality_delta": { "value": 0.03, "value_kind": "predicted" }
  },
  "rank": 1
}
```

---

### 3D — Feedback Logger

- **Opt-in only**: logging is enabled only when the caller sets `"consent": true`.
- **What is stored**: SHA-256 hash of the original code, anonymised feature vector, detected pattern, candidate score, developer decision (`accept | reject`), timestamp.
- **What is never stored**: raw source code, file paths, symbol names, personal data.
- **Persistence metadata**: the logger generates a UUID v4 event ID and canonical UTC timestamp (`YYYY-MM-DDTHH:MM:SS.ffffffZ`) immediately before append; caller-supplied values are not persisted. Raw code is never persisted even if raw-code consent is set. Consent and bounded field allowlists still gate the feedback record.
- **Persistence**: append to a local JSONL file (`feedback.jsonl`); future phases may write to a shared DB.
- **Purpose**: accumulate labelled examples to retrain/bootstrap the ML detector in 3A.

---

## 4. HTTP API Surface (FastAPI)

| Method | Path | Description |
|---|---|---|
| POST | `/detect` | Detect inefficiency opportunities |
| POST | `/generate` | Generate optimized candidates via configured provider |
| POST | `/rank` | Rank a list of verified candidates |
| POST | `/feedback` | Log opt-in developer decision |

All requests and responses are validated by Pydantic v2 models.
Current API responses include `service_version`; numeric metrics use `value_kind` where defined by the relevant schema. There is no universal `api_version` response field.

---

## 5. Integration Contracts

### Member 2 → Member 1 (inputs we consume)
- `CodeFeatureVector`: AST features, cyclomatic complexity, loop depth, exact source ranges.
- `VerificationResult`: `passed: bool`, `test_output`, `verified_at`.
- `BenchmarkMetrics`: `median_runtime_ns`, `cpu_percent`, `peak_memory_mb` (all `value_kind: measured`).
- `EnergyEstimate`: `joules`, `kwh`, `gco2eq` (all `value_kind: estimated`).

### Member 1 → Member 3 (outputs we produce)
- `DetectionResult` list (via `/detect`).
- `CandidatePatch` with `origin` and `provider` (via `/generate`).
- Ranked `CandidateList` with scores and `value_kind` tags (via `/rank`).

---

## 6. Hard Rules (non-negotiable)

1. **No fabricated data**: benchmarks, model metrics, and API responses must reflect real measured or estimated values only.
2. **Every numeric result carries `value_kind`**: `measured | estimated | predicted | unavailable`.
3. **`candidate.origin` and `candidate.provider` are set by our code**, never by the model.
4. **Demo output is labelled `"Demo Candidate"`** with `origin: "demo"`.
5. **Rule-based safety vetoes are never overridden by ML**.
6. **Failed or unverified candidates never receive a rank** (`rank: null`, `status: "unverified"`).
7. **No secrets in git**: `.env.example` is committed; `.env` is gitignored.
8. **Feedback logging is opt-in**: stores hashes and features, never raw source.
9. **Small typed modules with tests**: every component has a corresponding `tests/test_*.py`.
10. **Do not claim a task is done without running tests and pasting real output**.

---

## 7. Out of Scope for Member 1

| Concern | Owned by |
|---|---|
| AST parsing, source ranges, syntax validation | Member 2 |
| Sandbox verification (worktree, test runner) | Member 2 |
| Empirical benchmarking (`perf_counter_ns`, psutil) | Member 2 |
| Energy / carbon estimation (SCI model) | Member 2 |
| VS Code extension UI, Accept/Reject workflow | Member 3 |
| API calls to Member 1's service | Member 3 |

---

## 8. Definition of Done (per component)

A component is complete when:
- [ ] Module is typed (`mypy --strict` passes).
- [ ] Unit tests exist and pass (`pytest -v` output pasted).
- [ ] No fabricated values in any test fixture.
- [ ] `.env.example` covers every env var the component reads.
- [ ] `value_kind` is present on every numeric field in the response.
- [ ] Code review checklist in this spec is satisfied.
