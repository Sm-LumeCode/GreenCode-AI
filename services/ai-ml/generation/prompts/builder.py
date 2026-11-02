"""
Prompt Builder for GreenCode AI Code Optimization.

Assembles versioned system prompt, deterministic few-shot examples, target code
regions, surrounding context (up to 60 lines), and Candidate JSON Schema.
Enforces a strict 3500 token budget, trimming surrounding context first.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, List, Optional
from pydantic import BaseModel, Field

from api.models import Candidate, strict_json_schema
from generation.prompts.retriever import FewShotRetriever, PromptExample
from generation.prompts.system_prompt import PROMPT_VERSION, SYSTEM_PROMPT_V1


class PromptBundle(BaseModel):
    """Assembled prompt payload ready for LLM consumption."""
    system_prompt: str
    user_prompt: str
    estimated_tokens: int
    retrieved_example_ids: List[str] = Field(default_factory=list)
    context_lines_included: int = 0
    was_trimmed: bool = False


class PromptBuilder:
    """
    Budget-aware prompt constructor.
    """

    MAX_TOKEN_BUDGET: int = 3500
    CHARS_PER_TOKEN: int = 4
    MAX_CONTEXT_LINES: int = 60

    def __init__(self, retriever: Optional[FewShotRetriever] = None) -> None:
        self.retriever = retriever or FewShotRetriever()

    def build(
        self,
        *,
        language: str = "python",
        pattern: str = "PY-MEM-001",
        category: str = "REPEATED_COMPUTATION",
        target_code: str,
        full_source: str = "",
        target_start_line: int = 1,
        target_end_line: int = 1,
        loop_form: str = "for",
        element_type: str = "int",
        has_calls: bool = False,
        prefer_refusal: bool = False,
        k_examples: int = 2,
        output_schema: Optional[dict[str, Any]] = None,
    ) -> PromptBundle:
        """
        Assemble the complete optimization prompt bundle enforcing token budget.
        """
        schema = output_schema or strict_json_schema(Candidate)
        schema_str = json.dumps(schema, indent=2)

        # 1. Retrieve 1–3 few-shot examples
        examples = self.retriever.retrieve(
            pattern=pattern,
            loop_form=loop_form,
            element_type=element_type,
            has_calls=has_calls,
            prefer_refusal=prefer_refusal,
            k=k_examples,
        )
        example_ids = [ex.example_id for ex in examples]

        # 2. Extract surrounding context lines (up to MAX_CONTEXT_LINES)
        surrounding_pre, surrounding_post, context_line_count = self._extract_surrounding_context(
            full_source=full_source,
            start_line=target_start_line,
            end_line=target_end_line,
            max_lines=self.MAX_CONTEXT_LINES,
        )

        system_prompt = f"{SYSTEM_PROMPT_V1}\n\nPrompt template version: {PROMPT_VERSION}"
        was_trimmed = False

        # 3. Assemble and budget-check
        user_prompt = self._format_user_prompt(
            language=language,
            pattern=pattern,
            category=category,
            target_code=target_code,
            surrounding_pre=surrounding_pre,
            surrounding_post=surrounding_post,
            schema_str=schema_str,
            examples=examples,
        )

        total_chars = len(system_prompt) + len(user_prompt)
        estimated_tokens = total_chars // self.CHARS_PER_TOKEN

        # 4. If over budget: trim surrounding context first
        while estimated_tokens > self.MAX_TOKEN_BUDGET and (surrounding_pre or surrounding_post):
            was_trimmed = True
            # Cut context lines in half (at least 1 line each iteration to ensure convergence)
            if surrounding_pre:
                cut_pre = max(1, len(surrounding_pre) // 2)
                surrounding_pre = surrounding_pre[cut_pre:]
            if surrounding_post:
                cut_post = max(1, len(surrounding_post) // 2)
                surrounding_post = surrounding_post[:-cut_post]

            user_prompt = self._format_user_prompt(
                language=language,
                pattern=pattern,
                category=category,
                target_code=target_code,
                surrounding_pre=surrounding_pre,
                surrounding_post=surrounding_post,
                schema_str=schema_str,
                examples=examples,
            )
            estimated_tokens = (len(system_prompt) + len(user_prompt)) // self.CHARS_PER_TOKEN

        # 5. If still over budget, reduce examples
        while estimated_tokens > self.MAX_TOKEN_BUDGET and len(examples) > 1:
            was_trimmed = True
            examples.pop()
            example_ids = [ex.example_id for ex in examples]
            user_prompt = self._format_user_prompt(
                language=language,
                pattern=pattern,
                category=category,
                target_code=target_code,
                surrounding_pre=surrounding_pre,
                surrounding_post=surrounding_post,
                schema_str=schema_str,
                examples=examples,
            )
            estimated_tokens = (len(system_prompt) + len(user_prompt)) // self.CHARS_PER_TOKEN

        return PromptBundle(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            estimated_tokens=estimated_tokens,
            retrieved_example_ids=example_ids,
            context_lines_included=len(surrounding_pre) + len(surrounding_post),
            was_trimmed=was_trimmed,
        )

    def _extract_surrounding_context(
        self,
        full_source: str,
        start_line: int,
        end_line: int,
        max_lines: int,
    ) -> tuple[list[str], list[str], int]:
        if not full_source:
            return [], [], 0

        lines = full_source.splitlines()
        pre_idx = max(0, start_line - 1)
        post_idx = min(len(lines), end_line)

        # Allocate at most half pre, half post
        half_max = max_lines // 2
        pre_start = max(0, pre_idx - half_max)
        post_end = min(len(lines), post_idx + half_max)

        pre_lines = lines[pre_start:pre_idx]
        post_lines = lines[post_idx:post_end]

        return pre_lines, post_lines, len(pre_lines) + len(post_lines)

    def _format_user_prompt(
        self,
        language: str,
        pattern: str,
        category: str,
        target_code: str,
        surrounding_pre: list[str],
        surrounding_post: list[str],
        schema_str: str,
        examples: list[PromptExample],
    ) -> str:
        parts: list[str] = [
            f"# Optimization Request: {pattern} ({category}) in {language}",
            "",
            "## Few-Shot Verified Examples:",
        ]

        for ex in examples:
            parts.extend([
                f"### Example {ex.example_id}:",
                "```python",
                ex.before_code,
                "```",
                "Desired Candidate JSON Response:",
                json.dumps(ex.candidate_output, indent=2),
                "",
            ])

        parts.extend([
            "## Target Code to Optimize:",
            "Modify only the target range below. Surrounding context is provided for reference.",
        ])

        if surrounding_pre:
            parts.extend([
                "// --- Surrounding Context (Before) ---",
                "\n".join(surrounding_pre),
            ])

        parts.extend([
            "// --- Target Region (MUST OPTIMIZE ONLY THIS SPAN) ---",
            target_code,
        ])

        if surrounding_post:
            parts.extend([
                "// --- Surrounding Context (After) ---",
                "\n".join(surrounding_post),
            ])

        parts.extend([
            "",
            "## Required Candidate JSON Schema:",
            schema_str,
            "",
            "Respond ONLY with the strictly valid JSON object conforming to the schema above.",
        ])

        return "\n".join(parts)
