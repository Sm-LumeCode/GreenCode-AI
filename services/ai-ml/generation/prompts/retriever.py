"""
Deterministic Few-Shot Example Retriever for Code Optimization Prompts.

Loads verified before/after examples from generation/prompts/examples/*.json
and retrieves the 1–3 most relevant examples based on feature similarity.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from api.models import Candidate

_EXAMPLES_DIR = Path(__file__).resolve().parent / "examples"


class PromptExample(BaseModel):
    """Structured verified prompt example."""
    example_id: str
    pattern: str
    category: str
    language: str = "python"
    loop_form: str = "for"
    element_type: str = "int"
    has_calls: bool = False
    before_code: str
    target_snippet: str
    candidate_output: Dict[str, Any]

    def validate_candidate_schema(self) -> Candidate:
        """Validate that candidate_output conforms to the canonical Candidate schema."""
        return Candidate.model_validate(self.candidate_output)


class FewShotRetriever:
    """
    Deterministic retriever for few-shot prompt examples.
    """

    def __init__(self, examples_dir: Optional[Path] = None) -> None:
        self.examples_dir = examples_dir or _EXAMPLES_DIR
        self._examples: List[PromptExample] = []
        self._load_examples()

    def _load_examples(self) -> None:
        if not self.examples_dir.exists():
            return
        json_files = sorted(self.examples_dir.glob("*.json"))
        for path in json_files:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                example = PromptExample.model_validate(data)
                # Verify schema compliance
                example.validate_candidate_schema()
                self._examples.append(example)
            except Exception as exc:
                # Log or ignore corrupted files
                continue

    @property
    def total_examples(self) -> int:
        return len(self._examples)

    def retrieve(
        self,
        *,
        pattern: str = "PY-MEM-001",
        loop_form: str = "for",
        element_type: str = "int",
        has_calls: bool = False,
        prefer_refusal: bool = False,
        k: int = 2,
    ) -> List[PromptExample]:
        """
        Deterministically retrieve 1 to 3 examples matching code structure features.
        Ties are broken deterministically by example_id.
        """
        k = max(1, min(3, k))
        if not self._examples:
            return []

        scored: List[tuple[float, str, PromptExample]] = []

        for ex in self._examples:
            score = 0.0

            # Pattern match (high weight)
            if ex.pattern.lower() == pattern.lower():
                score += 3.0

            # Refusal preference
            is_refusal = bool(ex.candidate_output.get("refusal"))
            if prefer_refusal and is_refusal:
                score += 4.0
            elif not prefer_refusal and not is_refusal:
                score += 2.0

            # Structural loop form match
            if ex.loop_form.lower() == loop_form.lower():
                score += 2.0

            # Element type match
            if ex.element_type.lower() == element_type.lower():
                score += 1.5

            # Call invocation similarity
            if ex.has_calls == has_calls:
                score += 0.5

            # Append negative score for min-heap/descending sort with deterministic tie-breaker
            scored.append((-score, ex.example_id, ex))

        # Sort by (-score, example_id)
        scored.sort(key=lambda t: (t[0], t[1]))

        return [item[2] for item in scored[:k]]

