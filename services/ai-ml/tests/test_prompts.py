"""
Tests for Prompt Templates and Few-Shot Retrieval (PART B).

Verifies:
1. All 8 verified examples strictly conform to the Candidate JSON schema.
2. Few-shot retrieval is deterministic with identical ranking on repeated calls.
3. Prompt budget (3500 tokens) is respected.
4. Trimming logic trims surrounding context first before target code.
5. Refusal paths and examples are correctly retrieved and formatted.
"""
from __future__ import annotations

import json
from pathlib import Path
import pytest

from api.models import Candidate
from generation.prompts.builder import PromptBuilder
from generation.prompts.retriever import FewShotRetriever, _EXAMPLES_DIR
from generation.prompts.system_prompt import PROMPT_VERSION, SYSTEM_PROMPT_V1


class TestPromptExamplesSchema:
    def test_all_examples_load_and_validate(self):
        """All 8 JSON examples must parse and strictly validate against the Candidate schema."""
        retriever = FewShotRetriever()
        assert retriever.total_examples == 8, f"Expected 8 verified examples, found {retriever.total_examples}"

        json_files = list(_EXAMPLES_DIR.glob("*.json"))
        assert len(json_files) == 8

        refusal_count = 0
        for path in json_files:
            data = json.loads(path.read_text(encoding="utf-8"))
            candidate_dict = data["candidate_output"]

            # Validate against Candidate Pydantic model
            candidate = Candidate.model_validate(candidate_dict)
            assert candidate.origin in ("llm", "demo_template")
            assert candidate.provider != ""
            assert candidate.model != ""

            if candidate.refusal:
                refusal_count += 1
                assert candidate.status == "rejected"
                assert candidate.candidate_code == ""
            else:
                assert candidate.status == "ok"
                assert candidate.candidate_code != ""

        # Verify exactly 2 refusal examples as specified
        assert refusal_count == 2, f"Expected exactly 2 refusal examples, got {refusal_count}"


class TestDeterministicRetrieval:
    def test_retrieval_is_deterministic(self):
        """Identical queries produce identical results in the exact same order."""
        retriever = FewShotRetriever()

        res1 = retriever.retrieve(pattern="PY-MEM-001", loop_form="for", element_type="int", k=2)
        res2 = retriever.retrieve(pattern="PY-MEM-001", loop_form="for", element_type="int", k=2)

        ids1 = [ex.example_id for ex in res1]
        ids2 = [ex.example_id for ex in res2]
        assert ids1 == ids2
        assert len(ids1) == 2

    def test_retrieval_prioritizes_refusal_when_requested(self):
        """When prefer_refusal is True, refusal examples are prioritized."""
        retriever = FewShotRetriever()
        res = retriever.retrieve(pattern="PY-MEM-001", prefer_refusal=True, k=2)
        example_ids = [ex.example_id for ex in res]

        assert any("refusal" in eid for eid in example_ids)
        assert res[0].candidate_output.get("refusal") is not None

    def test_retrieval_matches_loop_form(self):
        """Querying for while loop retrieves the while loop example."""
        retriever = FewShotRetriever()
        res = retriever.retrieve(pattern="PY-MEM-001", loop_form="while", k=1)
        assert res[0].example_id == "ex_03_while_loop"


class TestPromptBuilderAndBudget:
    def test_prompt_budget_normal_case(self):
        """Standard prompt fits comfortably within 3500 token budget."""
        builder = PromptBuilder()
        target = "for x in items:\n    if x in valid:\n        pass"
        bundle = builder.build(
            target_code=target,
            full_source=f"header = 1\n{target}\nfooter = 2",
            target_start_line=2,
            target_end_line=4,
            k_examples=2,
        )

        assert bundle.estimated_tokens <= 3500
        assert not bundle.was_trimmed
        assert len(bundle.retrieved_example_ids) == 2
        assert "MANDATORY CONSTRAINTS" in bundle.system_prompt
        assert PROMPT_VERSION in bundle.system_prompt or "GreenCode AI" in bundle.system_prompt

    def test_prompt_budget_trims_context_when_budget_exceeded(self):
        """When large surrounding context causes budget overflow, surrounding context is trimmed first."""
        builder = PromptBuilder()
        # Generate 60 genuinely long context lines (500 chars each = 30,000 chars = ~7,500 tokens)
        long_context_lines = [f"var_{i} = 'padding_long_filler_text_{i}_" + ("x" * 450) + "'" for i in range(60)]
        full_source = "\n".join(long_context_lines[:30]) + "\nfor x in items:\n    if x in valid: pass\n" + "\n".join(long_context_lines[30:])

        bundle = builder.build(
            target_code="for x in items:\n    if x in valid: pass",
            full_source=full_source,
            target_start_line=31,
            target_end_line=32,
            k_examples=2,
        )

        assert bundle.estimated_tokens <= 3500
        assert bundle.was_trimmed is True
        # Target code remains preserved in prompt
        assert "for x in items:\n    if x in valid: pass" in bundle.user_prompt
