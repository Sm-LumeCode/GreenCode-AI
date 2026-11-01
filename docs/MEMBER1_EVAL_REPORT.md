# GreenCode AI — Member 1 Provider Bake-Off & Evaluation Report

**Evaluation Date**: 2026-11-01
**Dataset**: `services/ai-ml/evaluation/dataset/dataset_labeled.csv` (1,320 rows, 24 families)
**Sample**: $N = 30$ deterministically seeded snippets (`seed=42`)
**Artifacts Generated**: [`services/ai-ml/evaluation/bakeoff_results.json`](file:///d:/GreenCode-AI/services/ai-ml/evaluation/bakeoff_results.json)

---

> **Evidence qualification**: This report's provider table is based on the recorded bake-off artifact. Mock transport tests are separate evidence and do not establish real provider operation. A configured provider does not mean connected or authenticated. Synthetic evaluation is not evidence of real-code generalization. The ML adoption gate rejected the model; rules remain authoritative. Unavailable verification, benchmark, energy, and carbon values must remain unavailable. Member 3 owns complete Member 1–Member 2 orchestration. Historical audit counts are superseded by current verification output.

## 1. Executive Summary

This report documents the empirical evaluation of Member 1's candidate generation engine across three distinct execution pathways:
1. **DemoProvider**: Local, deterministic template rewriter for PY-MEM-001 (membership check in a loop).
2. **GroqProvider**: Cloud-hosted LLM (`llama3-8b-8192`) via OpenAI-compatible endpoints with strict JSON schema decoding and token-bucket rate limiting (`GROQ_TPM=8000`).
3. **OllamaProvider**: Local open-weights LLM (`codellama`) via `/api/chat` with structured schema enforcement.

Each provider was evaluated against $N = 30$ representative, seeded code snippets containing both safe loop-membership candidates and adversarial/unsafe patterns (such as unhashable types, container mutation inside loops, and non-trivial loop structures).

---

## 2. Quantitative Evaluation Table ($N = 30$ Seeded Cases)

| Metric | Demo Provider | Groq (`llama3-8b-8192`) | Ollama (`codellama`) |
|---|---|---|---|
| **Provider calls attempted** | 30 | 30 | 30 |
| **Successful provider responses** | 30 | 0 | 0 |
| **Provider call failures** | 0 | 30 | 30 |
| **JSON / Schema Validity among successful responses** | **100.0%** (30/30) | N/A (0 successful responses)* | N/A (0 successful responses)** |
| **Gate 1 Cheap Guards Pass Rate** | **70.0%** (21/30) | N/A (no successful responses) | N/A (no successful responses) |
| **Differential Correctness Pass** | **66.7%** (20/30) | N/A (no successful responses) | N/A (no successful responses) |
| **Median Generation Latency** | **0.50 ms** | N/A (Failed fast) | N/A (Failed fast) |
| **Generated-candidate benchmark speedup** | Not measured by this bake-off | N/A (no successful responses) | N/A (no successful responses) |
| **Primary Failure Modes** | 9 Refusal/Unsafe, 1 TypeError | 30 `ProviderError` (401 Auth) | 30 `ProviderError` (Offline) |

*\* Note: Groq was attempted 30 times and all calls failed with `ProviderError` / 401 authentication failure. This is failed provider execution, not successful provider validation. Mock transport tests are separate and do not validate the real Groq service.*
*\*\* Note: Ollama was attempted 30 times and all calls failed with `ProviderError` because the server was unavailable. This is not successful provider validation.*

---

## 3. Detailed Failure Analysis

### 3.1 Demo Provider (20 Passed, 10 Refused / Guarded)
- **9 Generation Refusals (`generation_refusal_or_empty`)**:
  The Demo provider's built-in AST pre-checks successfully identified unsafe patterns in 9 snippets (e.g. `is_safe_variant=False`, mutation within the loop body, or unhashable dictionary/list elements). In these cases, the provider refused to generate a rewrite, returning an empty patch and setting `status="rejected"`.
- **1 Execution TypeError (`execution_error_TypeError`)**:
  In one case involving user-defined classes without `__hash__`, `set()` instantiation raised `TypeError: unhashable type`. This demonstrates why Member 2's isolated verification runner (Gate 2) is essential as a safety backstop.

### 3.2 Groq & Ollama Fallback Behavior
- When Groq or Ollama fail due to network errors, missing authentication, or server unreachability, the `ProviderChain` seamlessly falls back to subsequent providers according to `GREENCODE_PROVIDER_CHAIN="groq,ollama,demo"`.
- In production, when external cloud or local daemon models are unreachable, the pipeline falls back to `DemoProvider`, ensuring zero service downtime for developers.

---

## 4. Limitations of the Evaluation

1. **Synthetic Bias**: The 30 seeded cases originate from our procedural 24-family generator. While parameterized across loop structures, container types, and mutation hazards, real-world codebases contain higher stylistic variety and broader framework interactions.
2. **Local Machine Calibration**: Micro-benchmarking timings ($c_l, c_b, c_h, w$) were calibrated on an Intel Core Ultra processor on Windows 11. Absolute latency and speedup values vary across operating systems and CPU architectures.
3. **LLM Pacing Delays**: With `GROQ_TPM=8000`, cloud generation across 30 batch cases requires token-bucket replenishment pauses.

---

## 5. What We Do Not Claim

To maintain scientific integrity and prevent misleading optimization claims, GreenCode AI explicitly states:

1. **We do not claim that converting lists to sets is always faster**:
   For small containers ($n < L^*$) or short loops ($L \le 3$), creating a temporary set introduces an $O(n)$ allocation overhead that exceeds the linear scan cost. The cost model and benchmark runner enforce an evidence-based dead-zone (`[-0.05, 0.05]`) where marginal speedups receive zero score.

2. **We do not claim that LLM candidates are correct without verification**:
   No LLM output is trusted. Every candidate must pass:
   - Gate 1: Cheap syntactic guards (AST denylist, diff boundaries, syntax validity).
   - Gate 2: Isolated test execution in a sub-process with differential input verification.
   - Gate 3: Empirical multi-objective ranking.

3. **We do not claim machine learning detector superiority**:
   In Phase 2, our empirical ML evaluation showed that HistGradientBoosting achieved a Macro-F1 of $0.6306$ compared to the transparent rule baseline's $0.8277$ ($\Delta F_1 = -0.1971$). Because it failed the adoption gate ($\Delta F_1 \ge 0.03$), **we rejected the ML model and preserved the rule-based baseline in production**.

4. **We do not claim physical energy measurement when only estimating**:
   Energy savings are strictly reported as `value_kind="estimated"` unless physically measured on calibrated hardware (e.g. RAPL / Intel Power Gadget). We never represent analytical proxy calculations as direct joule measurements.

