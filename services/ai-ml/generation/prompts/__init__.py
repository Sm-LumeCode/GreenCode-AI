"""
Generation Prompts module for GreenCode AI.

Provides versioned system prompts, deterministic few-shot retrieval, and
budget-aware prompt assembly.
"""
from generation.prompts.builder import PromptBuilder, PromptBundle
from generation.prompts.retriever import FewShotRetriever, PromptExample
from generation.prompts.system_prompt import PROMPT_VERSION, SYSTEM_PROMPT_V1

__all__ = [
    "PROMPT_VERSION",
    "SYSTEM_PROMPT_V1",
    "PromptBuilder",
    "PromptBundle",
    "FewShotRetriever",
    "PromptExample",
]

