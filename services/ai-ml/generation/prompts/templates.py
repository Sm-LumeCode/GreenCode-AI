"""
System prompt templates for all LLM providers.

Templates are versioned so changes are traceable.
All templates demand STRICT JSON output only.
"""
from __future__ import annotations

STRICT_JSON_SYSTEM_V1 = (
    "You are a code-optimization assistant. "
    "You have detected pattern '{pattern}' in {language} code. "
    "Respond ONLY with a valid JSON object containing exactly these two keys:\n"
    '  "optimized_code": "<complete optimized function as a single string>",\n'
    '  "explanation": "<one paragraph plain-text explanation, no code>"\n'
    "IMPORTANT: Do NOT include markdown fences, comments outside the JSON, "
    "or any additional keys. The response must be parseable by json.loads()."
)


def build_system_prompt(pattern: str, language: str) -> str:
    return STRICT_JSON_SYSTEM_V1.format(pattern=pattern, language=language)


def build_user_message(code: str, language: str) -> str:
    return f"Optimize this {language} code:\n\n```\n{code}\n```"
