# GreenCode AI

> **AI/ML-Based Cross-Language Sustainable Code Optimization**

GreenCode AI is a developer tool that analyzes software repositories to detect computationally inefficient code, generates candidate optimizations, verifies correctness via isolated sandboxes, empirically measures runtime/resource usage, estimates energy and carbon savings, and ranks proposals for developer review.

The Member 1 API supplies detection, candidate-generation, ranking, and feedback interfaces. Member 3 owns the complete Member 1–Member 2 application orchestration. Provider configuration and mock transport tests do not prove real provider connectivity or operation. Synthetic evaluation does not prove generalization to real code; unavailable measurements remain unavailable.

## Key Features

- **Rule-based Opportunity Detector**: deterministic rules are authoritative. The evaluated ML model failed the adoption gate and is not adopted; synthetic evaluation does not establish real-code generalization.
- **Extensible Language Adapter Architecture**: Modular design supporting Python, JavaScript/TypeScript, SQL, Java, etc.
- **Provider-Agnostic AI Engine**: Clean `AIProvider` interface supporting LLMs (Groq, Ollama) and local template engines.
- **Strict Sandbox Verification**: Candidates are built and tested in isolated temporary worktrees. Patches that break tests are **immediately discarded**.
- **Empirical Benchmarking**: Real high-precision runtime measurements, CPU % utilization, and memory usage (MB) using `psutil`.
- **Energy and carbon estimates**: metrics are reported only when supported by the relevant model inputs. Unavailable metrics remain unavailable; estimates are not physical measurements.
- **Interactive Green Diff**: Clean side-by-side diff with Accept/Reject workflow.
- **Learning Loop**: Experiment store (`SQLite` / opt-in JSONL) tracking metrics and developer choices for continuous ML retraining.

---

## Architecture & API Data Models

The service API models are implemented using **Pydantic v2** in [`services/ai-ml/api/models.py`](file:///d:/GreenCode-AI/services/ai-ml/api/models.py):

| Schema / Model | Description |
|---|---|
| `ValueKind` (Enum) | Numeric measurement provenance: `measured`, `estimated`, `predicted`, `unavailable`. |
| `Finding` | Detected code smell or optimization opportunity with line ranges, severity, and rule veto flags. |
| `DetectRequest` / `DetectResponse` | Inefficiency opportunity detection payload and AST feature vector analysis. |
| `GenerateRequest` | AI optimization request specifying opportunity ID, source snippet, language, and pattern. |
| `Candidate` | Strict optimization patch contract including `candidate_code`, `transformation`, `explanation`, `preconditions`, `assumptions`, `expected_benefit`, `risks`, `required_verification`, `origin` (`demo_template` \| `llm`), `provider`, `model`, `status`. |
| `RankRequest` / `RankResponse` | Candidate metric bundles ranked through a defensible three-gate pipeline (Safety Veto $\rightarrow$ Verification $\rightarrow$ Weighted Scoring). |
| `FeedbackRecord` | Opt-in developer decision tracking (`accept` \| `reject`) with source hashing for privacy. |
| `ErrorResponse` | Structured standard error reporting with error codes and diagnostics. |

### Groq Structured Outputs (`strict_json_schema`)

To guarantee 100% schema compliance with Groq and OpenAI JSON Schema modes, `services/ai-ml/api/models.py` provides `strict_json_schema(model)`:
- Enforces `additionalProperties: false` on every object schema.
- Ensures all defined properties are included in the `required` array.
- Converts optional/nullable fields to union types like `type: [x, "null"]`.
- Strips unsupported validation keywords (e.g., `default`, `pattern`, `minLength`, `minimum`, `maxItems`).

---

## Environment & Secrets Setup

> [!IMPORTANT]
> **Zero Secrets in Git**: Actual credentials and API keys must NEVER be committed to Git. All `.env` files are strictly excluded via `.gitignore`. Only `.env.example` templates with placeholders are stored in version control.

### Setup Instructions

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Configure your execution mode in `.env`:
   - **Mock Mode (`GREENCODE_MODE=mock`)**: Requires NO external keys or external network calls. Returns pre-configured, correctly shaped responses for testing and UI integration.
   - **Live Mode (`GREENCODE_MODE=live`)**:
     - **Groq Cloud LLM (`LLM_PROVIDER=groq`)**: Requires your free Groq API key set in `GROQ_API_KEY`.
     - **Ollama Local LLM (`LLM_PROVIDER=ollama`)**: Runs completely locally; requires Ollama running (`ollama pull codellama`).
     - **Demo Engine (`LLM_PROVIDER=demo`)**: Uses deterministic optimization templates without any external API calls.

---

## Running Tests

Run the full automated test suite (including schema round-trip serialization, malformed payload rejection, and strict-schema invariant tests):

```bash
# Run all tests from repository root
python -m pytest

# Run specifically the API models test suite
python -m pytest services/ai-ml/tests/test_api_models.py -v
```

---

## Project Structure

- `services/ai-ml/`: AI/ML Intelligence Service (FastAPI, canonical Pydantic v2 schemas in `api/models.py`, rule detector, Groq/Ollama generation, three-gate ranker).
- `services/analysis/`: Code Analysis and Verification Service (AST adapters, verification runner, energy estimator, benchmarking).
- `examples/`: Sample test repositories and code snippets.
- `extension/`: VS Code extension for inline diagnostics, CodeLens, and Green Diff review.
- `docs/`: System documentation, architecture diagrams, and API contract specifications.
