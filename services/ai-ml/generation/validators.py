"""
GreenCode AI — Candidate Generation Cheap Guard Validators.

Implements fast, deterministic pre-execution guard rails for AI/ML-generated
patches prior to formal verification:
1. JSON and schema validation
2. Non-empty replacement and single target line range
3. ast.parse of the patched file
4. AST denylist:
   - Newly introduced imports (disallowed unless in original source)
   - exec
   - eval
   - compile
   - __import__
   - os.system
   - subprocess
   - socket
   - requests, urllib, http
   - open() in write modes (mode containing w, a, x, +)
5. Diff check: only the intended line range changed.

These are cheap guards, not verification (Member 2 performs formal verification).
Each failure returns a typed reason code.
"""
from __future__ import annotations

import ast
import json
import re
from enum import Enum
from typing import Any, Optional, Set, Union

from pydantic import BaseModel, Field
from app.schemas.models import CandidateResponse


# ---------------------------------------------------------------------------
# Typed Validation Reason Codes
# ---------------------------------------------------------------------------

class ValidationReasonCode(str, Enum):
    """Typed failure reason codes for all candidate generation guard rails."""
    # Guard 1: JSON & Schema
    INVALID_JSON = "INVALID_JSON"
    SCHEMA_VIOLATION = "SCHEMA_VIOLATION"

    # Guard 2: Replacement & Range
    EMPTY_REPLACEMENT = "EMPTY_REPLACEMENT"
    INVALID_TARGET_RANGE = "INVALID_TARGET_RANGE"

    # Guard 3: Syntax
    SYNTAX_ERROR = "SYNTAX_ERROR"

    # Guard 4: AST Denylist
    DISALLOWED_NEW_IMPORT = "DISALLOWED_NEW_IMPORT"
    FORBIDDEN_EXEC = "FORBIDDEN_EXEC"
    FORBIDDEN_EVAL = "FORBIDDEN_EVAL"
    FORBIDDEN_COMPILE = "FORBIDDEN_COMPILE"
    FORBIDDEN_DUNDER_IMPORT = "FORBIDDEN_DUNDER_IMPORT"
    FORBIDDEN_OS_SYSTEM = "FORBIDDEN_OS_SYSTEM"
    FORBIDDEN_SUBPROCESS = "FORBIDDEN_SUBPROCESS"
    FORBIDDEN_SOCKET = "FORBIDDEN_SOCKET"
    FORBIDDEN_NETWORK = "FORBIDDEN_NETWORK"
    FORBIDDEN_OPEN_WRITE = "FORBIDDEN_OPEN_WRITE"

    # Guard 5: Diff Range
    DIFF_OUTSIDE_RANGE = "DIFF_OUTSIDE_RANGE"


# ---------------------------------------------------------------------------
# Validation Result Model
# ---------------------------------------------------------------------------

class ValidationResult(BaseModel):
    """Result returned by generation guards."""
    is_valid: bool
    reason_code: Optional[ValidationReasonCode] = None
    message: str = ""
    details: dict[str, Any] = Field(default_factory=dict)


def _valid() -> ValidationResult:
    return ValidationResult(is_valid=True)


def _invalid(
    reason_code: ValidationReasonCode,
    message: str,
    details: Optional[dict[str, Any]] = None,
) -> ValidationResult:
    return ValidationResult(
        is_valid=False,
        reason_code=reason_code,
        message=message,
        details=details or {},
    )


# ---------------------------------------------------------------------------
# Guard 1: JSON and Schema Validation
# ---------------------------------------------------------------------------

def _strip_markdown_fences(text: str) -> str:
    """Strip markdown code fences (e.g. ```json ... ```) from LLM output."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


def validate_json_schema(
    raw_payload: Union[str, dict[str, Any]],
    required_keys: Optional[dict[str, type]] = None,
) -> ValidationResult:
    """
    Validate incoming raw generation output:
    1. Parses JSON if string.
    2. Validates object schema structure and required keys/types.
    """
    if required_keys is None:
        required_keys = {"optimized_code": str, "explanation": str}

    parsed: Any
    if isinstance(raw_payload, str):
        cleaned = _strip_markdown_fences(raw_payload)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            return _invalid(
                ValidationReasonCode.INVALID_JSON,
                f"Malformed JSON payload: {exc.msg} at line {exc.lineno} col {exc.colno}",
                {"error": str(exc), "lineno": exc.lineno, "colno": exc.colno},
            )
    elif isinstance(raw_payload, dict):
        parsed = raw_payload
    else:
        return _invalid(
            ValidationReasonCode.SCHEMA_VIOLATION,
            f"Expected JSON object or dict, got {type(raw_payload).__name__}",
        )

    if not isinstance(parsed, dict):
        return _invalid(
            ValidationReasonCode.SCHEMA_VIOLATION,
            f"Expected top-level JSON object (dict), got {type(parsed).__name__}",
        )

    for key, expected_type in required_keys.items():
        if key not in parsed:
            return _invalid(
                ValidationReasonCode.SCHEMA_VIOLATION,
                f"Missing mandatory schema key: '{key}'",
                {"missing_key": key},
            )
        value = parsed[key]
        if not isinstance(value, expected_type):
            return _invalid(
                ValidationReasonCode.SCHEMA_VIOLATION,
                f"Field '{key}' must be of type {expected_type.__name__}, got {type(value).__name__}",
                {"field": key, "expected": expected_type.__name__, "actual": type(value).__name__},
            )

    if required_keys == {"optimized_code": str, "explanation": str}:
        try:
            candidate = {
                "service_version": "0.1.0",
                "candidate_id": "00000000-0000-0000-0000-000000000000",
                "opportunity_id": "validation",
                "origin": "llm",
                "provider": "validation",
                **parsed,
            }
            CandidateResponse.model_validate(candidate)
        except Exception as exc:
            return _invalid(
                ValidationReasonCode.SCHEMA_VIOLATION,
                f"Candidate response schema validation failed: {exc}",
            )

    for key, expected_type in required_keys.items():
        if key not in parsed:
            return _invalid(
                ValidationReasonCode.SCHEMA_VIOLATION,
                f"Missing mandatory schema key: '{key}'",
                {"missing_key": key},
            )
        val = parsed[key]
        if not isinstance(val, expected_type):
            return _invalid(
                ValidationReasonCode.SCHEMA_VIOLATION,
                f"Field '{key}' must be of type {expected_type.__name__}, got {type(val).__name__}",
                {"field": key, "expected": expected_type.__name__, "actual": type(val).__name__},
            )

    return _valid()


# ---------------------------------------------------------------------------
# Guard 2: Non-empty replacement and single target range
# ---------------------------------------------------------------------------

def validate_replacement_and_range(
    replacement: str,
    start_line: int,
    end_line: int,
) -> ValidationResult:
    """
    Validate that replacement code is non-empty and line range is a valid single span.
    """
    if not isinstance(replacement, str) or not replacement.strip():
        return _invalid(
            ValidationReasonCode.EMPTY_REPLACEMENT,
            "Replacement code cannot be empty or whitespace-only.",
        )

    if not isinstance(start_line, int) or not isinstance(end_line, int) or start_line < 1:
        return _invalid(
            ValidationReasonCode.INVALID_TARGET_RANGE,
            f"Target start_line must be an integer >= 1 (got start_line={start_line}).",
            {"start_line": start_line, "end_line": end_line},
        )

    if end_line < start_line:
        return _invalid(
            ValidationReasonCode.INVALID_TARGET_RANGE,
            f"Target end_line ({end_line}) cannot be less than start_line ({start_line}).",
            {"start_line": start_line, "end_line": end_line},
        )

    return _valid()


# ---------------------------------------------------------------------------
# Guard 3: ast.parse of the patched file
# ---------------------------------------------------------------------------

def validate_syntax(source: str) -> ValidationResult:
    """
    Validate that the full patched file compiles cleanly with ast.parse.
    """
    try:
        ast.parse(source)
    except SyntaxError as exc:
        return _invalid(
            ValidationReasonCode.SYNTAX_ERROR,
            f"Syntax error in patched file: {exc.msg} (line {exc.lineno})",
            {"lineno": exc.lineno, "offset": exc.offset, "msg": exc.msg},
        )
    return _valid()


# ---------------------------------------------------------------------------
# Guard 4: AST Denylist
# ---------------------------------------------------------------------------

_FORBIDDEN_CALL_NAMES = frozenset({
    "exec",
    "eval",
    "compile",
    "__import__",
})

_NETWORK_MODULES = frozenset({
    "requests",
    "urllib",
    "http",
    "httpx",
    "aiohttp",
})

_WRITE_MODE_CHARS = frozenset({"w", "a", "x", "+"})


def _extract_imported_modules(tree: ast.AST) -> Set[str]:
    """Collect top-level module names imported in an AST tree."""
    modules: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                modules.add(node.module.split(".")[0])
    return modules


def _is_write_mode(mode: str) -> bool:
    """Check if file open mode string allows writing or modifying."""
    return any(c in mode for c in _WRITE_MODE_CHARS)


def validate_ast_denylist(
    patched_source: str,
    original_source: str = "",
) -> ValidationResult:
    """
    Check patched source against safety denylist:
    - Disallows newly introduced imports not present in original_source.
    - Disallows exec, eval, compile, __import__.
    - Disallows os.system, subprocess, socket, requests/urllib/http.
    - Disallows open() in write modes (w, a, x, +) or dynamic unproven modes.
    - Tracks import aliases (e.g. import os as operating_system, from os import system as sys_call).
    - Detects variable aliasing of dangerous builtins (e.g. my_exec = exec).
    """
    try:
        patched_tree = ast.parse(patched_source)
    except SyntaxError as exc:
        return _invalid(
            ValidationReasonCode.SYNTAX_ERROR,
            f"Cannot inspect AST due to syntax error: {exc.msg} at line {exc.lineno}",
            {"lineno": exc.lineno},
        )

    # 1. Audit newly introduced imports
    if original_source:
        try:
            orig_tree = ast.parse(original_source)
            orig_imports = _extract_imported_modules(orig_tree)
        except SyntaxError:
            orig_imports = set()
    else:
        orig_imports = set()

    patched_imports = _extract_imported_modules(patched_tree)
    new_imports = patched_imports - orig_imports
    if new_imports:
        return _invalid(
            ValidationReasonCode.DISALLOWED_NEW_IMPORT,
            f"Patched code introduced disallowed new imports: {sorted(new_imports)}",
            {"new_imports": sorted(new_imports)},
        )

    # 2. Build symbol and alias table for patched source
    module_aliases: dict[str, str] = {}
    func_aliases: dict[str, tuple[str, str]] = {}
    for node in ast.walk(patched_tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_name = alias.name.split(".")[0]
                bound_name = alias.asname or alias.name
                module_aliases[bound_name] = root_name
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root_name = node.module.split(".")[0]
                for alias in node.names:
                    bound_name = alias.asname or alias.name
                    func_aliases[bound_name] = (root_name, alias.name)

    # 3. Walk AST to detect forbidden calls, attributes, aliasing, and write modes
    for node in ast.walk(patched_tree):
        # Detect variable aliasing: my_exec = exec, my_eval = eval
        if isinstance(node, ast.Assign):
            if isinstance(node.value, ast.Name) and node.value.id in _FORBIDDEN_CALL_NAMES:
                fn_name = node.value.id
                code_map = {
                    "exec": ValidationReasonCode.FORBIDDEN_EXEC,
                    "eval": ValidationReasonCode.FORBIDDEN_EVAL,
                    "compile": ValidationReasonCode.FORBIDDEN_COMPILE,
                    "__import__": ValidationReasonCode.FORBIDDEN_DUNDER_IMPORT,
                }
                return _invalid(
                    code_map[fn_name],
                    f"Forbidden aliasing of {fn_name}() detected at line {node.lineno}",
                    {"lineno": node.lineno, "target": fn_name},
                )

        if isinstance(node, ast.Call):
            # Plain function calls: eval(), exec(), compile(), __import__(), or aliased calls
            if isinstance(node.func, ast.Name):
                fid = node.func.id

                # Check if this name is an alias from an import
                if fid in func_aliases:
                    mod, orig_func = func_aliases[fid]
                    if mod == "os" and orig_func in ("system", "popen"):
                        return _invalid(
                            ValidationReasonCode.FORBIDDEN_OS_SYSTEM,
                            f"Forbidden call to aliased os.{orig_func}() detected via '{fid}' at line {node.lineno}",
                            {"lineno": node.lineno, "alias": fid, "target": f"os.{orig_func}"},
                        )
                    if mod == "subprocess":
                        return _invalid(
                            ValidationReasonCode.FORBIDDEN_SUBPROCESS,
                            f"Forbidden call to subprocess.{orig_func}() detected via '{fid}' at line {node.lineno}",
                            {"lineno": node.lineno, "alias": fid, "target": f"subprocess.{orig_func}"},
                        )
                    if mod == "socket":
                        return _invalid(
                            ValidationReasonCode.FORBIDDEN_SOCKET,
                            f"Forbidden call to socket.{orig_func}() detected via '{fid}' at line {node.lineno}",
                            {"lineno": node.lineno, "alias": fid, "target": f"socket.{orig_func}"},
                        )
                    if mod in _NETWORK_MODULES:
                        return _invalid(
                            ValidationReasonCode.FORBIDDEN_NETWORK,
                            f"Forbidden network call to {mod}.{orig_func}() detected via '{fid}' at line {node.lineno}",
                            {"lineno": node.lineno, "alias": fid, "target": f"{mod}.{orig_func}"},
                        )
                    if mod in ("builtins", "__builtins__"):
                        if orig_func == "exec":
                            return _invalid(ValidationReasonCode.FORBIDDEN_EXEC, f"Forbidden call to exec() via alias '{fid}' at line {node.lineno}", {"lineno": node.lineno})
                        if orig_func == "eval":
                            return _invalid(ValidationReasonCode.FORBIDDEN_EVAL, f"Forbidden call to eval() via alias '{fid}' at line {node.lineno}", {"lineno": node.lineno})
                        if orig_func == "compile":
                            return _invalid(ValidationReasonCode.FORBIDDEN_COMPILE, f"Forbidden call to compile() via alias '{fid}' at line {node.lineno}", {"lineno": node.lineno})
                        if orig_func == "__import__":
                            return _invalid(ValidationReasonCode.FORBIDDEN_DUNDER_IMPORT, f"Forbidden call to __import__() via alias '{fid}' at line {node.lineno}", {"lineno": node.lineno})

                # Direct built-in names
                if fid == "exec":
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_EXEC,
                        f"Forbidden call to exec() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if fid == "eval":
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_EVAL,
                        f"Forbidden call to eval() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if fid == "compile":
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_COMPILE,
                        f"Forbidden call to compile() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if fid == "__import__":
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_DUNDER_IMPORT,
                        f"Forbidden call to __import__() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if fid in ("system", "popen"):
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_OS_SYSTEM,
                        f"Forbidden call to {fid}() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if fid == "open":
                    # Check write mode in open()
                    mode_node: Optional[ast.AST] = None
                    if len(node.args) >= 2:
                        mode_node = node.args[1]
                    for kw in node.keywords:
                        if kw.arg == "mode":
                            mode_node = kw.value

                    if mode_node is not None:
                        if isinstance(mode_node, ast.Constant) and isinstance(mode_node.value, str):
                            if _is_write_mode(mode_node.value):
                                return _invalid(
                                    ValidationReasonCode.FORBIDDEN_OPEN_WRITE,
                                    f"Forbidden open() with write mode '{mode_node.value}' at line {node.lineno}",
                                    {"lineno": node.lineno, "mode": mode_node.value},
                                )
                        else:
                            # Dynamic or compound mode (e.g. BinOp "w" + "b", variable, or function call)
                            for subnode in ast.walk(mode_node):
                                if isinstance(subnode, ast.Constant) and isinstance(subnode.value, str):
                                    if _is_write_mode(subnode.value):
                                        return _invalid(
                                            ValidationReasonCode.FORBIDDEN_OPEN_WRITE,
                                            f"Forbidden open() with write mode character in mode expression at line {node.lineno}",
                                            {"lineno": node.lineno},
                                        )
                            return _invalid(
                                ValidationReasonCode.FORBIDDEN_OPEN_WRITE,
                                f"Forbidden open() with dynamic mode expression at line {node.lineno}; mode cannot be statically verified as read-only.",
                                {"lineno": node.lineno},
                            )

            # Attribute calls: os.system(), subprocess.*, socket.*, requests.*, builtins.exec(), etc.
            elif isinstance(node.func, ast.Attribute):
                caller = node.func.value
                caller_name = ""
                if isinstance(caller, ast.Name):
                    caller_name = caller.id
                elif isinstance(caller, ast.Attribute) and isinstance(caller.value, ast.Name):
                    caller_name = caller.value.id

                canonical_mod = module_aliases.get(caller_name, caller_name)
                method = node.func.attr

                if canonical_mod == "os" and method in ("system", "popen"):
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_OS_SYSTEM,
                        f"Forbidden call to os.{method}() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if canonical_mod == "subprocess":
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_SUBPROCESS,
                        f"Forbidden call to subprocess.{method}() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if canonical_mod == "socket":
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_SOCKET,
                        f"Forbidden call to socket.{method}() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if canonical_mod in _NETWORK_MODULES:
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_NETWORK,
                        f"Forbidden network call to {canonical_mod}.{method}() detected at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if canonical_mod in ("builtins", "__builtins__"):
                    if method == "exec":
                        return _invalid(ValidationReasonCode.FORBIDDEN_EXEC, f"Forbidden call to builtins.exec() at line {node.lineno}", {"lineno": node.lineno})
                    if method == "eval":
                        return _invalid(ValidationReasonCode.FORBIDDEN_EVAL, f"Forbidden call to builtins.eval() at line {node.lineno}", {"lineno": node.lineno})
                    if method == "compile":
                        return _invalid(ValidationReasonCode.FORBIDDEN_COMPILE, f"Forbidden call to builtins.compile() at line {node.lineno}", {"lineno": node.lineno})
                    if method == "__import__":
                        return _invalid(ValidationReasonCode.FORBIDDEN_DUNDER_IMPORT, f"Forbidden call to builtins.__import__() at line {node.lineno}", {"lineno": node.lineno})

        # Attribute access / import usage without direct call
        elif isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name):
                val_id = module_aliases.get(node.value.id, node.value.id)
                if val_id == "subprocess":
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_SUBPROCESS,
                        f"Forbidden usage of subprocess attribute at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if val_id == "socket":
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_SOCKET,
                        f"Forbidden usage of socket attribute at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if val_id in _NETWORK_MODULES:
                    return _invalid(
                        ValidationReasonCode.FORBIDDEN_NETWORK,
                        f"Forbidden network module attribute access '{val_id}.{node.attr}' at line {node.lineno}",
                        {"lineno": node.lineno},
                    )
                if val_id in ("builtins", "__builtins__") and node.attr in _FORBIDDEN_CALL_NAMES:
                    code_map = {
                        "exec": ValidationReasonCode.FORBIDDEN_EXEC,
                        "eval": ValidationReasonCode.FORBIDDEN_EVAL,
                        "compile": ValidationReasonCode.FORBIDDEN_COMPILE,
                        "__import__": ValidationReasonCode.FORBIDDEN_DUNDER_IMPORT,
                    }
                    return _invalid(
                        code_map[node.attr],
                        f"Forbidden access to builtins.{node.attr} at line {node.lineno}",
                        {"lineno": node.lineno},
                    )

    return _valid()


# ---------------------------------------------------------------------------
# Guard 5: Diff check that only the intended range changed
# ---------------------------------------------------------------------------

def validate_diff_range(
    original_source: str,
    patched_source: str,
    start_line: int,
    end_line: int,
    replacement: Optional[str] = None,
) -> ValidationResult:
    """
    Verify that nothing outside the target line range [start_line, end_line] changed.

    If *replacement* is provided:
        Performs strict 3-way partition check verifying that pre-lines, replacement lines,
        and post-lines precisely correspond without any shifted or injected code.

    If *replacement* is not provided:
        Verifies that lines preceding start_line and trailing lines after end_line
        are identically preserved in the patched source.
    """
    orig_lines = original_source.splitlines()
    patched_lines = patched_source.splitlines()

    if start_line < 1 or end_line < start_line:
        return _invalid(
            ValidationReasonCode.INVALID_TARGET_RANGE,
            f"Invalid target range [{start_line}, {end_line}]: start_line must be >= 1 and end_line >= start_line.",
            {"start_line": start_line, "end_line": end_line},
        )

    if start_line > len(orig_lines):
        return _invalid(
            ValidationReasonCode.INVALID_TARGET_RANGE,
            f"Target start_line ({start_line}) exceeds total lines in original source ({len(orig_lines)}).",
            {"start_line": start_line, "total_lines": len(orig_lines)},
        )

    pre_count = start_line - 1
    post_count = max(0, len(orig_lines) - end_line)

    # 1. Check lines before target range
    if len(patched_lines) < pre_count:
        return _invalid(
            ValidationReasonCode.DIFF_OUTSIDE_RANGE,
            f"Patched source has fewer lines ({len(patched_lines)}) than start_line ({start_line}).",
            {"patched_lines": len(patched_lines), "start_line": start_line},
        )

    for i in range(pre_count):
        if orig_lines[i] != patched_lines[i]:
            return _invalid(
                ValidationReasonCode.DIFF_OUTSIDE_RANGE,
                f"Modification detected before target range at line {i + 1} (target range starts at {start_line}).",
                {"line_number": i + 1, "original": orig_lines[i], "patched": patched_lines[i]},
            )

    # 2. Strict 3-way partition if replacement is provided
    if replacement is not None:
        if not replacement.strip():
            return _invalid(
                ValidationReasonCode.EMPTY_REPLACEMENT,
                "Replacement code cannot be empty or whitespace-only.",
            )
        repl_lines = replacement.splitlines()
        expected_len = pre_count + len(repl_lines) + post_count
        if len(patched_lines) != expected_len:
            return _invalid(
                ValidationReasonCode.DIFF_OUTSIDE_RANGE,
                f"Patched source has {len(patched_lines)} lines, but expected {expected_len} "
                f"({pre_count} pre + {len(repl_lines)} replacement + {post_count} post).",
                {"actual": len(patched_lines), "expected": expected_len},
            )

        # Check replacement lines
        for r_idx, repl_line in enumerate(repl_lines):
            p_idx = pre_count + r_idx
            if patched_lines[p_idx] != repl_line:
                return _invalid(
                    ValidationReasonCode.DIFF_OUTSIDE_RANGE,
                    f"Patched replacement line at {p_idx + 1} does not match expected replacement.",
                    {"line_number": p_idx + 1, "patched": patched_lines[p_idx], "expected": repl_line},
                )

        # Check post lines
        for j in range(post_count):
            orig_idx = end_line + j
            p_idx = pre_count + len(repl_lines) + j
            if orig_lines[orig_idx] != patched_lines[p_idx]:
                orig_line_num = orig_idx + 1
                return _invalid(
                    ValidationReasonCode.DIFF_OUTSIDE_RANGE,
                    f"Modification detected after target range at original line {orig_line_num} (target range ended at {end_line}).",
                    {"line_number": orig_line_num, "original": orig_lines[orig_idx], "patched": patched_lines[p_idx]},
                )
        return _valid()

    # 3. Check lines after target range (when replacement is not supplied)
    if post_count > 0:
        if len(patched_lines) < pre_count + post_count:
            return _invalid(
                ValidationReasonCode.DIFF_OUTSIDE_RANGE,
                "Patched source is missing trailing lines outside the target range.",
                {"expected_trailing_lines": post_count},
            )

        orig_tail = orig_lines[end_line:]
        patched_tail = patched_lines[len(patched_lines) - post_count :]

        for j in range(post_count):
            if orig_tail[j] != patched_tail[j]:
                orig_line_num = end_line + 1 + j
                return _invalid(
                    ValidationReasonCode.DIFF_OUTSIDE_RANGE,
                    f"Modification detected after target range at original line {orig_line_num} (target range ended at {end_line}).",
                    {"line_number": orig_line_num, "original": orig_tail[j], "patched": patched_tail[j]},
                )

    return _valid()


# ---------------------------------------------------------------------------
# Composite Candidate Validator
# ---------------------------------------------------------------------------

def validate_candidate_guards(
    *,
    raw_payload: Optional[Union[str, dict[str, Any]]] = None,
    replacement: Optional[str] = None,
    original_source: str = "",
    patched_source: Optional[str] = None,
    start_line: int = 1,
    end_line: int = 1,
) -> ValidationResult:
    """
    Run all cheap generation guards in order of computational cost:
    1. JSON and schema validation (if raw_payload provided)
    2. Replacement and range validation (if replacement provided)
    3. Syntax validation on patched source (if patched_source provided)
    4. AST denylist validation (if patched_source provided)
    5. Diff range validation (if original_source and patched_source provided)

    Stops and returns immediately on the first encountered failure.
    """
    # Guard 1: JSON and Schema
    if raw_payload is not None:
        res = validate_json_schema(raw_payload)
        if not res.is_valid:
            return res

    # Guard 2: Replacement and Target Range
    if replacement is not None:
        res = validate_replacement_and_range(replacement, start_line, end_line)
        if not res.is_valid:
            return res

    # Guard 3: Syntax
    if patched_source is not None:
        res = validate_syntax(patched_source)
        if not res.is_valid:
            return res

    # Guard 4: AST Denylist
    if patched_source is not None:
        res = validate_ast_denylist(patched_source, original_source)
        if not res.is_valid:
            return res

    # Guard 5: Diff Range
    if patched_source is not None and original_source:
        res = validate_diff_range(
            original_source=original_source,
            patched_source=patched_source,
            start_line=start_line,
            end_line=end_line,
            replacement=replacement,
        )
        if not res.is_valid:
            return res

    return _valid()

