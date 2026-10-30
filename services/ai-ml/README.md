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
| `live` | Real rule-based detector + real LLM provider calls. |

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
├── ml_models/         Trained .joblib artefacts (gitignored except .gitkeep)
└── tests/             pytest test suite
```

## Hard Rules (enforced in code)

1. No fabricated data — every numeric result carries `value_kind`.
2. `candidate.origin` / `candidate.provider` set by our code, never by the model.
3. Safety vetoes (`R-UNSAFE-EVAL`, `R-SIDE-EFFECT`) cannot be overridden by ML.
4. Failed / unverified candidates always get `rank: null`.
5. No secrets in git — `.env.example` only.
6. Feedback is opt-in (`consent: true`) and stores hashes, never raw source.
