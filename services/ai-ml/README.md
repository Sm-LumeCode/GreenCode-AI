# GreenCode AI — Member 1: AI/ML Intelligence Service

> Stack: Python 3.11 · FastAPI · Pydantic v2 · scikit-learn · radon · httpx

## Quick Start

```bash
# 1. Install dependencies
cd services/ai-ml
pip install -e ".[dev]"

# 2. Configure environment
cp .env.example .env
# Edit .env — set GREENCODE_MODE=mock for instant integration

# 3. Start the server (mock mode by default)
uvicorn app.main:app --reload --port 8001

# 4. Open interactive docs
# http://localhost:8001/docs

# 5. Run tests
pytest -v
```

## Operating Modes

| `GREENCODE_MODE` | Behaviour |
|---|---|
| `mock` | Fixed, correctly-shaped responses. No LLM keys needed. `/health` reports `mode: mock`. |
| `live` | Rule-based detector + configured provider invocation. Configuration does not mean a provider is reachable or authenticated. |

Mock transport tests verify request construction and error handling only; they do not establish real Groq or Ollama operation. The current bake-off records Groq authentication failures and an unavailable Ollama server.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness check; reports `mode` and `service_version` |
| POST | `/detect` | Detect inefficiency opportunities from a feature vector |
| POST | `/generate` | Generate an optimized candidate via LLM provider |
| POST | `/rank` | Rank a list of verified candidates (three-gate pipeline) |
| POST | `/feedback` | Opt-in developer decision logging |

See `docs/API_CONTRACT_M1.md` for full request/response schemas.

## Directory Layout

```
services/ai-ml/
├── app/               FastAPI application (routers, schemas, config)
├── detector/          Rule-based detector + optional sklearn model
├── generation/        LLM providers (demo, groq, ollama) + prompt templates
├── ranking/           Three-gate candidate ranker
├── feedback/          Opt-in JSONL feedback logger
├── evaluation/        Radon-based code quality metrics
├── mock/              Fixed mock responses for Member 3 integration
├── features/          CodeFeatureVector type helpers
├── models/            Versioned detector artifacts and model card (no adopted artifact currently)
└── tests/             pytest test suite
```

## Hard Rules (enforced in code)

1. No fabricated data — every numeric result carries `value_kind`.
2. `candidate.origin` / `candidate.provider` set by our code, never by the model.
3. Safety vetoes (`R-UNSAFE-EVAL`, `R-SIDE-EFFECT`) cannot be overridden by ML.
4. Failed / unverified candidates always get `rank: null`.
5. No secrets in git — `.env.example` only.
6. Feedback is persisted only when server-side logging is enabled and the request has `consent: true`; server-side bounded allowlists govern stored fields. The logger generates UUID v4 event IDs and canonical UTC timestamps (`YYYY-MM-DDTHH:MM:SS.ffffffZ`) at append time; caller values are not trusted. Raw source is never persisted, even with raw-code consent. These guarantees apply to the feedback logger and do not imply system-wide privacy-proof behavior.
7. Synthetic ML evaluation does not establish generalization to real code. The evaluated model failed the adoption gate; rules remain authoritative.
8. Missing verification, benchmark, energy, and carbon metrics remain unavailable. Member 3 owns complete Member 1–Member 2 orchestration.
