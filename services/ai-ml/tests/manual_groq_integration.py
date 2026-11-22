"""One-request real Groq smoke test; opt in with GREENCODE_RUN_LIVE_GROQ=1."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
import argparse
import ast
from typing import Callable, cast

SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVICE_ROOT.parents[1]
DEMO_FILE = Path(os.environ.get("GREENCODE_SMOKE_FILE", str(Path(__file__).resolve().parents[3] / "demo" / "demo_1_collections" / "example_2.py")))
os.environ["GREENCODE_MODE"] = "live"
os.environ["LLM_PROVIDER"] = "groq"
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.config import settings
from extension.python.bridge import _analyze_code_content


def main() -> int:
    if os.environ.get("GREENCODE_RUN_LIVE_GROQ") != "1":
        print(json.dumps({"provider": "groq", "mode": "live", "status": "not_run", "reason": "Set GREENCODE_RUN_LIVE_GROQ=1 to allow one real network request."}))
        return 2

    if not settings.get_groq_api_key().strip():
        print(json.dumps({"provider": "groq", "status": "not_run", "reason": "GROQ_API_KEY is not configured"}))
        return 2

    if not DEMO_FILE.is_file():
        print(json.dumps({"provider": "groq", "mode": "live", "status": "not_run", "reason": f"Demo file not found: {DEMO_FILE}"}))
        return 2
    original = DEMO_FILE.read_text(encoding="utf-8")
    try:
        result = _analyze_code_content(str(REPO_ROOT), str(DEMO_FILE), original)
    except Exception as exc:
        # Provider errors are classified; redact the configured credential defensively.
        message = str(exc)
        key = settings.get_groq_api_key().strip()
        if key:
            message = message.replace(key, "***[REDACTED]***")
        message = re.sub(r"gsk_[A-Za-z0-9_-]{20,}", "gsk_***[REDACTED]***", message)
        print(json.dumps({"provider": "groq", "mode": "live", "status": "request_or_validation_failed", "error": message}))
        return 1

    opportunity = next(iter(result.get("opportunities", [])), None)
    if opportunity is None:
        print(json.dumps({"provider": "groq", "mode": "live", "status": result.get("status"), "reason": result.get("message", "No candidate returned")}))
        return 1
    optimized = opportunity["patch"]["optimized_code"]
    function_name = opportunity.get("function_name")
    try:
        original_fn = _function_only(original, function_name)
        candidate_fn = _function_only(optimized, function_name)
        original_ns: dict[str, object] = {}
        candidate_ns: dict[str, object] = {}
        exec(compile(original_fn, "original_demo_function.py", "exec"), original_ns)
        exec(compile(candidate_fn, "candidate_demo_function.py", "exec"), candidate_ns)
        original_fn = cast(Callable[[], object], original_ns[function_name])
        candidate_fn = cast(Callable[[], object], candidate_ns[function_name])
        output_equivalent = original_fn() == candidate_fn()
    except Exception:
        output_equivalent = False
    print(json.dumps({
        "provider": opportunity["patch"]["provider"],
        "origin": opportunity["patch"]["origin"],
        "mode": "live",
        "status": opportunity["patch"]["generation_status"],
        "candidate_changed": optimized.strip() != original.strip(),
        "verification_passed": opportunity["verification_passed"],
        "candidate_chars": len(optimized),
        "syntax_validation": "passed" if opportunity["verification_passed"] else "failed",
        "static_safety_verification": "passed" if opportunity["verification_passed"] else "failed",
        "demo_function_output_equivalent": output_equivalent,
    }))
    return 0 if (opportunity["patch"]["provider"] == "groq"
                 and opportunity["patch"]["generation_status"] == "ok"
                 and opportunity["verification_passed"] is True
                 and output_equivalent) else 1


def _function_only(source: str, function_name: str) -> ast.Module:
    tree = ast.parse(source)
    function = next(node for node in tree.body
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == function_name)
    return ast.Module(body=[function], type_ignores=[])


if __name__ == "__main__":
    raise SystemExit(main())
