"""
GreenCode AI - Runtime AST & Transformation Feature Engineering (Schema: runtime-v2).

Extracts deterministic, statically verifiable features from both original and
candidate code to power:
  1. Opportunity Classification (Model 1: is_worthwhile_optimization)
  2. Optimization Benefit Regression (Model 2: runtime_improvement_pct)

Safety Invariant:
  All feature extraction is purely static AST inspection. No code is executed.
  Post-execution measurements (runtimes, energy, memory) are NEVER included as
  features to strictly prevent target leakage.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

FEATURE_SCHEMA_VERSION = "runtime-v2"

# ── Baseline 8 AST feature names (preserved exactly for backward compatibility)
BASELINE_RUNTIME_FEATURE_SCHEMA = (
    "cyclomatic_complexity",
    "loop_depth",
    "has_nested_loops",
    "repeated_calls_in_loop",
    "large_alloc_in_loop",
    "has_unsafe_eval",
    "has_side_effects",
    "loc",
)

# ── Extended schema for Classification & Regression (16 features)
EXTENDED_FEATURE_SCHEMA = (
    # 1-8: Original Code Properties
    "cyclomatic_complexity",
    "loop_depth",
    "has_nested_loops",
    "repeated_calls_in_loop",
    "large_alloc_in_loop",
    "has_unsafe_eval",
    "has_side_effects",
    "loc",
    # 9-10: Structural & Operation Patterns
    "has_membership_test",
    "has_container_conversion",
    # 11-14: Candidate Code & Delta Properties
    "candidate_loc",
    "candidate_complexity",
    "delta_loc",
    "delta_complexity",
    "delta_loop_depth",
    # 15-16: Optimization Pattern & Workload Context
    "pattern_code",
)

PATTERN_ENCODING: Dict[str, int] = {
    "R-LOOP-LIST-MEMBERSHIP": 1,
    "PY-MEM-001": 1,
    "PY-INDEX-001": 2,
    "PY-EVENT-SET-001": 3,
    "PY-INVARIANT-HOIST-001": 4,
    "PY-CATEGORY-COUNT-001": 5,
    "PY-DUPLICATE-SET-001": 6,
    "CUSTOM": 7,
    "UNKNOWN": 0,
}


@dataclass
class CodeASTMetrics:
    """Static AST metrics extracted from a single code snippet or file."""
    cyclomatic_complexity: int = 1
    loop_depth: int = 0
    has_nested_loops: bool = False
    repeated_calls_in_loop: bool = False
    large_alloc_in_loop: bool = False
    has_unsafe_eval: bool = False
    has_side_effects: bool = False
    loc: int = 1
    has_membership_test: bool = False
    has_container_conversion: bool = False


class ASTFeatureVisitor(ast.NodeVisitor):
    """AST visitor extracting structural, operational, and complexity properties."""

    def __init__(self) -> None:
        self.complexity = 1
        self.current_loop_depth = 0
        self.max_loop_depth = 0
        self.has_nested_loops = False
        self.has_unsafe_eval = False
        self.has_side_effects = False
        self.repeated_calls_in_loop = False
        self.large_alloc_in_loop = False
        self.has_membership_test = False
        self.has_container_conversion = False
        self._loop_call_names: List[str] = []

    def visit_If(self, node: ast.If) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self.complexity += 1
        self._enter_loop()
        self.generic_visit(node)
        self._exit_loop()

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.complexity += 1
        self._enter_loop()
        self.generic_visit(node)
        self._exit_loop()

    def visit_While(self, node: ast.While) -> None:
        self.complexity += 1
        self._enter_loop()
        self.generic_visit(node)
        self._exit_loop()

    def _enter_loop(self) -> None:
        self.current_loop_depth += 1
        if self.current_loop_depth > 1:
            self.has_nested_loops = True
        if self.current_loop_depth > self.max_loop_depth:
            self.max_loop_depth = self.current_loop_depth

    def _exit_loop(self) -> None:
        self.current_loop_depth -= 1

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_Assert(self, node: ast.Assert) -> None:
        self.complexity += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        self.complexity += max(0, len(node.values) - 1)
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        if any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops):
            self.has_membership_test = True
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        call_name = self._get_call_name(node.func)
        if call_name in ("eval", "exec", "__import__", "compile"):
            self.has_unsafe_eval = True
        if call_name in (
            "open", "read", "write", "print", "close", "remove", "unlink",
            "execute", "commit", "send", "recv", "connect", "system", "popen",
        ):
            self.has_side_effects = True
        if call_name in ("set", "dict"):
            self.has_container_conversion = True

        if self.current_loop_depth > 0:
            if call_name:
                if call_name in self._loop_call_names:
                    self.repeated_calls_in_loop = True
                else:
                    self._loop_call_names.append(call_name)
        self.generic_visit(node)

    def visit_ListComp(self, node: ast.ListComp) -> None:
        if self.current_loop_depth > 0:
            self.large_alloc_in_loop = True
        self.generic_visit(node)

    def visit_DictComp(self, node: ast.DictComp) -> None:
        if self.current_loop_depth > 0:
            self.large_alloc_in_loop = True
        self.generic_visit(node)

    def _get_call_name(self, func_node: ast.AST) -> str:
        if isinstance(func_node, ast.Name):
            return func_node.id
        elif isinstance(func_node, ast.Attribute):
            return func_node.attr
        return ""


def extract_ast_metrics(source: str) -> CodeASTMetrics:
    """Extract AST properties from Python source code."""
    loc = max(1, len([line for line in source.splitlines() if line.strip() and not line.strip().startswith("#")]))
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return CodeASTMetrics(loc=loc)

    visitor = ASTFeatureVisitor()
    visitor.visit(tree)
    return CodeASTMetrics(
        cyclomatic_complexity=visitor.complexity,
        loop_depth=visitor.max_loop_depth,
        has_nested_loops=visitor.has_nested_loops,
        repeated_calls_in_loop=visitor.repeated_calls_in_loop,
        large_alloc_in_loop=visitor.large_alloc_in_loop,
        has_unsafe_eval=visitor.has_unsafe_eval,
        has_side_effects=visitor.has_side_effects,
        loc=loc,
        has_membership_test=visitor.has_membership_test,
        has_container_conversion=visitor.has_container_conversion,
    )


def extract_extended_feature_vector(
    original_code: str,
    candidate_code: Optional[str] = None,
    pattern: str = "UNKNOWN",
    orig_metrics: Optional[CodeASTMetrics] = None,
    cand_metrics: Optional[CodeASTMetrics] = None,
) -> Dict[str, float]:
    """
    Constructs the 16-feature vector for classification and regression.
    Strictly non-leaking: requires only source code and pattern identification.
    """
    if orig_metrics is None:
        orig_metrics = extract_ast_metrics(original_code)
    if cand_metrics is None:
        cand_metrics = extract_ast_metrics(candidate_code or original_code)

    delta_loc = float(cand_metrics.loc - orig_metrics.loc)
    delta_complexity = float(cand_metrics.cyclomatic_complexity - orig_metrics.cyclomatic_complexity)
    delta_loop_depth = float(cand_metrics.loop_depth - orig_metrics.loop_depth)
    pattern_code = float(PATTERN_ENCODING.get(pattern.upper(), PATTERN_ENCODING["UNKNOWN"]))

    return {
        "cyclomatic_complexity": float(orig_metrics.cyclomatic_complexity),
        "loop_depth": float(orig_metrics.loop_depth),
        "has_nested_loops": float(orig_metrics.has_nested_loops),
        "repeated_calls_in_loop": float(orig_metrics.repeated_calls_in_loop),
        "large_alloc_in_loop": float(orig_metrics.large_alloc_in_loop),
        "has_unsafe_eval": float(orig_metrics.has_unsafe_eval),
        "has_side_effects": float(orig_metrics.has_side_effects),
        "loc": float(orig_metrics.loc),
        "has_membership_test": float(orig_metrics.has_membership_test),
        "has_container_conversion": float(cand_metrics.has_container_conversion),
        "candidate_loc": float(cand_metrics.loc),
        "candidate_complexity": float(cand_metrics.cyclomatic_complexity),
        "delta_loc": delta_loc,
        "delta_complexity": delta_complexity,
        "delta_loop_depth": delta_loop_depth,
        "pattern_code": pattern_code,
    }


def to_baseline_feature_array(features: Dict[str, float]) -> List[float]:
    """Extract flat array matching the 8-feature baseline runtime schema."""
    return [float(features[k]) for k in BASELINE_RUNTIME_FEATURE_SCHEMA]


def to_extended_feature_array(features: Dict[str, float]) -> List[float]:
    """Extract flat array matching the 16-feature extended schema."""
    return [float(features[k]) for k in EXTENDED_FEATURE_SCHEMA]
