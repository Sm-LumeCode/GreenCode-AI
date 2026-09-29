"""
Python Language Adapter using Python AST parsing
"""

import ast
import os
from typing import List, Any
from greencode.core.interfaces import LanguageAdapter
from greencode.core.types import CodeFeatureVector


class ComplexityVisitor(ast.NodeVisitor):
    """AST Node Visitor to compute code complexity metrics for Python code."""

    def __init__(self):
        self.complexity = 1
        self.loop_depth = 0
        self.max_loop_depth = 0
        self.nested_loops = 0
        self.function_calls = 0
        self.memory_allocations = 0
        self.io_operations = 0
        self.db_calls = 0
        self.repeated_computations = 0
        self.token_count = 0

    def visit(self, node):
        self.token_count += 1
        return super().visit(node)

    def visit_If(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_For(self, node):
        self.complexity += 1
        self.loop_depth += 1
        if self.loop_depth > 1:
            self.nested_loops += 1
        if self.loop_depth > self.max_loop_depth:
            self.max_loop_depth = self.loop_depth

        # Check for repeated computations inside loops (e.g., len(), range(len()), repeated function calls)
        for child in ast.walk(node):
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
                if child.func.id in ("len", "range", "list", "set", "sorted"):
                    self.repeated_computations += 1

        self.generic_visit(node)
        self.loop_depth -= 1

    def visit_While(self, node):
        self.complexity += 1
        self.loop_depth += 1
        if self.loop_depth > 1:
            self.nested_loops += 1
        if self.loop_depth > self.max_loop_depth:
            self.max_loop_depth = self.loop_depth
        self.generic_visit(node)
        self.loop_depth -= 1

    def visit_Call(self, node):
        self.function_calls += 1
        if isinstance(node.func, ast.Name):
            func_name = node.func.id
            if func_name in ("open", "read", "write", "print"):
                self.io_operations += 1
            elif "query" in func_name.lower() or "execute" in func_name.lower() or "select" in func_name.lower():
                self.db_calls += 1
        elif isinstance(node.func, ast.Attribute):
            attr_name = node.func.attr
            if attr_name in ("execute", "fetchall", "fetchone", "select", "query", "filter"):
                self.db_calls += 1
            elif attr_name in ("read", "write", "close", "send", "recv"):
                self.io_operations += 1

        self.generic_visit(node)

    def visit_ListComp(self, node):
        self.memory_allocations += 1
        self.generic_visit(node)

    def visit_DictComp(self, node):
        self.memory_allocations += 1
        self.generic_visit(node)

    def visit_SetComp(self, node):
        self.memory_allocations += 1
        self.generic_visit(node)


class PythonLanguageAdapter(LanguageAdapter):
    """Python AST Feature Extractor and Code Adapter"""

    @property
    def language_name(self) -> str:
        return "Python"

    @property
    def supported_extensions(self) -> List[str]:
        return [".py"]

    def detect_language(self, filepath: str) -> bool:
        return filepath.endswith(".py")

    def parse_ast(self, code: str) -> Any:
        return ast.parse(code)

    def validate_syntax(self, code: str) -> bool:
        try:
            ast.parse(code)
            return True
        except SyntaxError:
            return False

    def extract_features(self, filepath: str, code: str) -> List[CodeFeatureVector]:
        if not self.validate_syntax(code):
            return []

        tree = self.parse_ast(code)
        features: List[CodeFeatureVector] = []
        lines = code.splitlines()

        # Extract top-level or function-level features
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visitor = ComplexityVisitor()
                visitor.visit(node)

                line_start = node.lineno
                line_end = getattr(node, "end_lineno", line_start + len(node.body))
                loc = line_end - line_start + 1

                feature = CodeFeatureVector(
                    filepath=filepath,
                    function_name=node.name,
                    line_start=line_start,
                    line_end=line_end,
                    cyclomatic_complexity=visitor.complexity,
                    loop_depth=visitor.max_loop_depth,
                    nested_loops=visitor.nested_loops,
                    function_calls=visitor.function_calls,
                    memory_allocations=visitor.memory_allocations,
                    io_operations=visitor.io_operations,
                    db_calls=visitor.db_calls,
                    code_size_loc=loc,
                    repeated_computations=visitor.repeated_computations,
                    raw_ast_tokens=visitor.token_count,
                )
                features.append(feature)

        # If no functions found, extract global scope feature
        if not features:
            visitor = ComplexityVisitor()
            visitor.visit(tree)
            feature = CodeFeatureVector(
                filepath=filepath,
                function_name="<global>",
                line_start=1,
                line_end=len(lines),
                cyclomatic_complexity=visitor.complexity,
                loop_depth=visitor.max_loop_depth,
                nested_loops=visitor.nested_loops,
                function_calls=visitor.function_calls,
                memory_allocations=visitor.memory_allocations,
                io_operations=visitor.io_operations,
                db_calls=visitor.db_calls,
                code_size_loc=len(lines),
                repeated_computations=visitor.repeated_computations,
                raw_ast_tokens=visitor.token_count,
            )
            features.append(feature)

        return features
