"""
Candidate Patch Validator for GreenCode AI - Member 2 (Milestone 4).

Performs multi-stage syntax, structural, and safety verification on candidate
patches prior to execution, benchmarking, or application:
1. Syntax Validation:
   - Standalone syntax validation of the optimized snippet.
   - Comprehensive full-file syntax validation of the reconstructed patched source.
2. Structural Validation:
   - Preservation of top-level function/class signatures (names, parameters).
   - Structural consistency with the replaced code fragment.
3. Safety Checks:
   - Static scanning for hazardous constructs: eval(), exec(), __import__(),
     raw subprocess/os.system invocations, or dangerous file deletions.
   - Auditing of newly introduced imports not present in the original source.
4. Defensibility & Explicit Verification Limitations:
   - Explicitly documents static verification limits (e.g. semantic equivalence
     cannot be guaranteed without formal proofs or dynamic test execution).
"""
from __future__ import annotations

import ast
import textwrap
from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple

from services.analysis.schemas import (
    CheckSeverity,
    ReconstructedPatch,
    VerificationCheck,
    VerificationResult,
    VerificationStatus,
)

# Standard limitations of static code verification
STATIC_VERIFICATION_LIMITATIONS: List[str] = [
    "Static verification cannot mathematically guarantee semantic equivalence between original and optimized implementations.",
    "Static analysis cannot detect runtime data-dependent exceptions, infinite loops, or numerical drift without dynamic test execution.",
    "Dynamic typing, reflection, and external library behaviors cannot be fully verified through static AST analysis alone.",
    "Verification does not measure execution efficiency; performance improvements must be evaluated via the benchmarking engine.",
    "A temporary working directory alone is not an OS-level security sandbox; test execution runs with the current user's OS permissions.",
]

# Hazardous functions and calls that trigger an immediate safety error
_DANGEROUS_CALL_NAMES: Set[str] = {
    "eval",
    "exec",
    "__import__",
    "compile",
}

_DANGEROUS_ATTR_CALLS: Set[Tuple[str, str]] = {
    ("os", "system"),
    ("os", "popen"),
    ("os", "remove"),
    ("os", "unlink"),
    ("os", "rmdir"),
    ("subprocess", "run"),
    ("subprocess", "Popen"),
    ("subprocess", "call"),
    ("subprocess", "check_call"),
    ("subprocess", "check_output"),
    ("shutil", "rmtree"),
}


@dataclass
class FunctionSignature:
    """
    Extracted function/class signature capturing parameter names across all Python parameter kinds.
    Explicitly does NOT check or claim to check parameter type annotations or default values.
    """
    name: str
    is_class: bool = False
    posonly_args: List[str] = field(default_factory=list)
    positional_args: List[str] = field(default_factory=list)
    vararg: Optional[str] = None
    kwonly_args: List[str] = field(default_factory=list)
    kwarg: Optional[str] = None


class _SafetyVisitor(ast.NodeVisitor):
    """AST visitor that checks for dangerous calls, attributes, or constructs."""

    def __init__(self) -> None:
        self.violations: List[str] = []

    def visit_Call(self, node: ast.Call) -> None:
        # 1. Plain calls: eval(...), exec(...)
        if isinstance(node.func, ast.Name):
            if node.func.id in _DANGEROUS_CALL_NAMES:
                self.violations.append(
                    f"Forbidden hazardous call '{node.func.id}()' at line {node.lineno}"
                )
        # 2. Attribute calls: os.system(...), subprocess.run(...)
        elif isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name):
                pair = (node.func.value.id, node.func.attr)
                if pair in _DANGEROUS_ATTR_CALLS:
                    self.violations.append(
                        f"Forbidden hazardous call '{pair[0]}.{pair[1]}()' at line {node.lineno}"
                    )
        self.generic_visit(node)


def _extract_imported_modules(tree: ast.AST) -> Set[str]:
    """Collects top-level module names imported in an AST tree."""
    modules: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                modules.add(node.module.split(".")[0])
    return modules


def _extract_signatures(tree: ast.AST) -> List[FunctionSignature]:
    """
    Extracts top-level function and class signatures from an AST tree.
    For functions, records parameter names across all Python parameter kinds:
    positional-only, positional, var-positional (*args), keyword-only, and var-keyword (**kwargs).
    Explicitly does NOT inspect or claim to verify parameter type annotations or default values.
    """
    signatures: List[FunctionSignature] = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            posonly = [a.arg for a in getattr(node.args, "posonlyargs", [])]
            positional = [a.arg for a in node.args.args]
            vararg = node.args.vararg.arg if node.args.vararg else None
            kwonly = [a.arg for a in getattr(node.args, "kwonlyargs", [])]
            kwarg = node.args.kwarg.arg if node.args.kwarg else None
            signatures.append(
                FunctionSignature(
                    name=node.name,
                    is_class=False,
                    posonly_args=posonly,
                    positional_args=positional,
                    vararg=vararg,
                    kwonly_args=kwonly,
                    kwarg=kwarg,
                )
            )
        elif isinstance(node, ast.ClassDef):
            signatures.append(
                FunctionSignature(
                    name=node.name,
                    is_class=True,
                )
            )
    return signatures


def validate_patch(
    reconstructed_patch: ReconstructedPatch,
    candidate_id: Optional[str] = None,
    opportunity_id: Optional[str] = None,
) -> VerificationResult:
    """
    Performs comprehensive static syntax, structural, and safety validation
    on a reconstructed patch.

    Returns a VerificationResult where verification_passed=True only if all
    error-severity checks pass.
    """
    checks: List[VerificationCheck] = []

    snippet_code = reconstructed_patch.optimized_snippet
    patched_source = reconstructed_patch.patched_source
    orig_fragment = reconstructed_patch.original_fragment
    orig_source = reconstructed_patch.original_source

    snippet_tree: Optional[ast.AST] = None
    patched_tree: Optional[ast.AST] = None
    orig_fragment_tree: Optional[ast.AST] = None
    orig_tree: Optional[ast.AST] = None

    # ─────────────────────────────────────────────────────────
    # 1. Syntax Validation: Optimized Snippet
    # ─────────────────────────────────────────────────────────
    try:
        snippet_tree = ast.parse(snippet_code, filename="snippet.py")
        checks.append(
            VerificationCheck(
                check_name="snippet_syntax",
                passed=True,
                message="Optimized snippet is syntactically valid Python.",
                severity="error",
            )
        )
    except SyntaxError as e_snippet:
        # Attempt dedent in case snippet is an indented block
        try:
            dedented = textwrap.dedent(snippet_code)
            snippet_tree = ast.parse(dedented, filename="snippet.py")
            checks.append(
                VerificationCheck(
                    check_name="snippet_syntax",
                    passed=True,
                    message="Optimized snippet is syntactically valid (after dedent).",
                    severity="error",
                )
            )
        except SyntaxError as e_dedent:
            checks.append(
                VerificationCheck(
                    check_name="snippet_syntax",
                    passed=False,
                    message=f"Snippet SyntaxError at line {e_snippet.lineno}, col {e_snippet.offset}: {e_snippet.msg}",
                    severity="error",
                )
            )

    # ─────────────────────────────────────────────────────────
    # 2. Syntax Validation: Full Reconstructed Patched File
    # ─────────────────────────────────────────────────────────
    try:
        patched_tree = ast.parse(patched_source, filename="patched.py")
        checks.append(
            VerificationCheck(
                check_name="full_file_syntax",
                passed=True,
                message="Reconstructed patched file is syntactically valid Python.",
                severity="error",
            )
        )
    except SyntaxError as e_full:
        checks.append(
            VerificationCheck(
                check_name="full_file_syntax",
                passed=False,
                message=f"Reconstructed file SyntaxError at line {e_full.lineno}, col {e_full.offset}: {e_full.msg}",
                severity="error",
            )
        )

    # ─────────────────────────────────────────────────────────
    # 3. Structural Validation: Signature Preservation
    # ─────────────────────────────────────────────────────────
    try:
        orig_fragment_tree = ast.parse(textwrap.dedent(orig_fragment), filename="orig_fragment.py")
    except Exception:
        orig_fragment_tree = None

    if orig_fragment_tree is not None and snippet_tree is not None:
        orig_sigs = _extract_signatures(orig_fragment_tree)
        opt_sigs = _extract_signatures(snippet_tree)

        if orig_sigs:
            # If the replaced code defined top-level functions or classes, verify signature consistency
            matched_all = True
            mismatch_msgs = []
            for orig_sig in orig_sigs:
                matching_opt = [opt for opt in opt_sigs if opt.name == orig_sig.name]
                if not matching_opt:
                    matched_all = False
                    mismatch_msgs.append(f"Function/Class '{orig_sig.name}' is missing in optimized snippet.")
                    continue

                opt_sig = matching_opt[0]
                if orig_sig.is_class != opt_sig.is_class:
                    matched_all = False
                    mismatch_msgs.append(
                        f"Construct type for '{orig_sig.name}' changed (class vs function mismatch)."
                    )
                    continue

                if not orig_sig.is_class:
                    # Comprehensive parameter kind checks across all 5 Python parameter categories
                    diffs: List[str] = []
                    if orig_sig.posonly_args != opt_sig.posonly_args:
                        diffs.append(
                            f"positional-only parameters changed from {orig_sig.posonly_args} to {opt_sig.posonly_args}"
                        )
                    if orig_sig.positional_args != opt_sig.positional_args:
                        diffs.append(
                            f"positional parameters changed from {orig_sig.positional_args} to {opt_sig.positional_args}"
                        )
                    if orig_sig.vararg != opt_sig.vararg:
                        diffs.append(
                            f"var-positional parameter changed from *{orig_sig.vararg} to *{opt_sig.vararg}"
                        )
                    if orig_sig.kwonly_args != opt_sig.kwonly_args:
                        diffs.append(
                            f"keyword-only parameters changed from {orig_sig.kwonly_args} to {opt_sig.kwonly_args}"
                        )
                    if orig_sig.kwarg != opt_sig.kwarg:
                        diffs.append(
                            f"var-keyword parameter changed from **{orig_sig.kwarg} to **{opt_sig.kwarg}"
                        )

                    if diffs:
                        matched_all = False
                        mismatch_msgs.append(
                            f"Signature mismatch for '{orig_sig.name}': {'; '.join(diffs)}."
                        )

            if matched_all:
                checks.append(
                    VerificationCheck(
                        check_name="signature_preserved",
                        passed=True,
                        message=(
                            f"Function parameter names and kinds (positional-only, positional, "
                            f"var-positional, keyword-only, var-keyword) preserved for: "
                            f"{', '.join(s.name for s in orig_sigs)}. "
                            f"(Note: type annotations and defaults are not verified by this check)."
                        ),
                        severity="error",
                    )
                )
            else:
                checks.append(
                    VerificationCheck(
                        check_name="signature_preserved",
                        passed=False,
                        message=f"Structural mismatch: {'; '.join(mismatch_msgs)}",
                        severity="error",
                    )
                )
        else:
            checks.append(
                VerificationCheck(
                    check_name="signature_preserved",
                    passed=True,
                    message="Replaced fragment contains no top-level function declarations (block-level patch).",
                    severity="info",
                )
            )

    # ─────────────────────────────────────────────────────────
    # 4. Safety Checks: Hazardous Constructs Scan
    # ─────────────────────────────────────────────────────────
    if snippet_tree is not None:
        visitor = _SafetyVisitor()
        visitor.visit(snippet_tree)
        if not visitor.violations:
            checks.append(
                VerificationCheck(
                    check_name="no_dangerous_constructs",
                    passed=True,
                    message="No forbidden hazardous calls (eval, exec, __import__, os.system, subprocess) detected.",
                    severity="error",
                )
            )
        else:
            checks.append(
                VerificationCheck(
                    check_name="no_dangerous_constructs",
                    passed=False,
                    message=f"Security violation: {'; '.join(visitor.violations)}",
                    severity="error",
                )
            )

    # ─────────────────────────────────────────────────────────
    # 5. Safety Audit: Newly Introduced Imports
    # ─────────────────────────────────────────────────────────
    if snippet_tree is not None:
        try:
            orig_tree = ast.parse(orig_source, filename="original.py")
            orig_modules = _extract_imported_modules(orig_tree)
        except Exception:
            orig_modules = set()

        snippet_modules = _extract_imported_modules(snippet_tree)
        new_modules = snippet_modules - orig_modules

        if not new_modules:
            checks.append(
                VerificationCheck(
                    check_name="no_new_external_imports",
                    passed=True,
                    message="No new modules imported in candidate snippet.",
                    severity="info",
                )
            )
        else:
            checks.append(
                VerificationCheck(
                    check_name="no_new_external_imports",
                    passed=True,  # Warning level does not fail verification
                    message=f"Candidate introduced new imported module(s): {', '.join(sorted(new_modules))}.",
                    severity="warning",
                )
            )

    # ─────────────────────────────────────────────────────────
    # Aggregate Verification Status
    # ─────────────────────────────────────────────────────────
    # A candidate passes verification if and only if EVERY check with severity="error" passed
    has_error_failures = any(c.severity == "error" and not c.passed for c in checks)
    verification_passed = not has_error_failures
    status: VerificationStatus = "passed" if verification_passed else "failed"

    return VerificationResult(
        status=status,
        verification_passed=verification_passed,
        checks=checks,
        reconstructed_patch=reconstructed_patch,
        test_execution=None,
        limitations=list(STATIC_VERIFICATION_LIMITATIONS),
        candidate_id=candidate_id,
        opportunity_id=opportunity_id,
    )

