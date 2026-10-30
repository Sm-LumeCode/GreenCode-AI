"""
Python Language Adapter for GreenCode AI.

Implements:
- PEP 263 compliant source-encoding detection (tokenize.detect_encoding)
- Python AST parsing with clean SyntaxError / EncodingError trapping
- Function and class identification with qualified symbol paths
- McCabe cyclomatic complexity calculation and loop-depth tracking
- Safety flag extraction (eval/exec, I/O side effects, repeated calls, large allocations)
- Member 1 compatible CodeFeatureVector generation
"""
from __future__ import annotations

import ast
import io
import os
import tokenize
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from services.analysis.language_adapters.base import BaseLanguageAdapter
from services.analysis.location_mapper.mapper import CoordinateMapper
from services.analysis.schemas import CodeFeatureVector, Member1SourceRange, SourceRange


class SourceEncodingError(Exception):
    """Raised when source file cannot be decoded using its declared or fallback encoding."""
    pass


class SourceSyntaxError(Exception):
    """Raised when source code contains syntax errors."""
    def __init__(self, message: str, line: int, col: int, text: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.line = line
        self.col = col
        self.text = text


@dataclass
class FunctionMetadata:
    name: str
    qualified_name: str
    node: ast.FunctionDef | ast.AsyncFunctionDef
    range: SourceRange
    snippet: str
    cyclomatic_complexity: int
    loop_depth: int
    has_nested_loops: bool
    repeated_calls_in_loop: bool
    large_alloc_in_loop: bool
    has_unsafe_eval: bool
    has_side_effects: bool
    loc: int

    def to_member1_feature_vector(self, file_path: str) -> CodeFeatureVector:
        return CodeFeatureVector(
            file_path=file_path,
            symbol=self.qualified_name,
            language="python",
            cyclomatic_complexity=self.cyclomatic_complexity,
            loop_depth=self.loop_depth,
            has_nested_loops=self.has_nested_loops,
            repeated_calls_in_loop=self.repeated_calls_in_loop,
            large_alloc_in_loop=self.large_alloc_in_loop,
            has_unsafe_eval=self.has_unsafe_eval,
            has_side_effects=self.has_side_effects,
            loc=self.loc,
            source_range=Member1SourceRange(
                start_line=self.range.start_line,
                end_line=self.range.end_line,
            ),
        )


@dataclass
class ClassMetadata:
    name: str
    node: ast.ClassDef
    range: SourceRange
    methods: List[FunctionMetadata] = field(default_factory=list)


@dataclass
class ParsedModule:
    file_path: str
    source_text: str
    source_bytes: bytes
    encoding: str
    tree: Optional[ast.Module]
    mapper: CoordinateMapper
    functions: List[FunctionMetadata] = field(default_factory=list)
    classes: List[ClassMetadata] = field(default_factory=list)
    syntax_error: Optional[Dict[str, Any]] = None
    encoding_error: Optional[str] = None

    @property
    def is_valid(self) -> bool:
        return self.tree is not None and self.syntax_error is None and self.encoding_error is None


class PythonComplexityVisitor(ast.NodeVisitor):
    """
    Computes McCabe cyclomatic complexity, loop nesting depth,
    and safety markers for a specific function node.
    """

    def __init__(self) -> None:
        self.complexity = 1
        self.current_loop_depth = 0
        self.max_loop_depth = 0
        self.has_nested_loops = False
        self.has_unsafe_eval = False
        self.has_side_effects = False
        self.repeated_calls_in_loop = False
        self.large_alloc_in_loop = False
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
        # Each extra boolean operand adds a decision path
        self.complexity += len(node.values) - 1
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        # Check for unsafe eval / exec
        func_name = self._get_call_name(node.func)
        if func_name in ("eval", "exec", "__import__", "compile"):
            self.has_unsafe_eval = True

        # Check for side effects (I/O, DB, network, filesystem)
        if func_name in (
            "open", "read", "write", "print", "close", "remove", "unlink",
            "execute", "fetchall", "fetchone", "select", "query", "commit",
            "send", "recv", "connect", "system", "popen",
        ):
            self.has_side_effects = True

        if self.current_loop_depth > 0:
            if func_name:
                if func_name in self._loop_call_names:
                    self.repeated_calls_in_loop = True
                else:
                    self._loop_call_names.append(func_name)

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


class PythonLanguageAdapter(BaseLanguageAdapter):
    """Production Python AST Adapter supporting PEP 263 and precise coordinate extraction."""

    @property
    def language_name(self) -> str:
        return "Python"

    @property
    def supported_extensions(self) -> List[str]:
        return [".py", ".pyw"]

    def can_adapt(self, file_path: str) -> bool:
        ext = os.path.splitext(file_path)[1].lower()
        return ext in self.supported_extensions

    def read_file_with_pep263(self, file_path: str) -> Tuple[str, bytes, str]:
        """
        Reads a Python file from disk according to PEP 263.
        Uses tokenize.detect_encoding to inspect the source's declared encoding.
        Raises SourceEncodingError on unsupported or invalid encodings without silent substitution.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Source file not found: {file_path}")

        with open(file_path, "rb") as f:
            raw_bytes = f.read()

        # Detect declared encoding via tokenize
        buffer = io.BytesIO(raw_bytes)
        try:
            encoding, _ = tokenize.detect_encoding(buffer.readline)
        except Exception as e:
            raise SourceEncodingError(f"Failed to detect Python source encoding in {file_path}: {e}")

        # Decode using the exact detected encoding (strict errors!)
        try:
            decoded_text = raw_bytes.decode(encoding, errors="strict")
        except UnicodeDecodeError as e:
            raise SourceEncodingError(
                f"File {file_path} contains invalid byte sequences for detected encoding '{encoding}': {e}"
            )

        return decoded_text, raw_bytes, encoding

    def parse_file(self, file_path: str) -> ParsedModule:
        """Parses a Python source file from disk, returning a rich ParsedModule."""
        try:
            source_text, raw_bytes, encoding = self.read_file_with_pep263(file_path)
        except SourceEncodingError as e:
            mapper = CoordinateMapper("", b"")
            return ParsedModule(
                file_path=file_path,
                source_text="",
                source_bytes=b"",
                encoding="unknown",
                tree=None,
                mapper=mapper,
                encoding_error=str(e),
            )
        except FileNotFoundError as e:
            mapper = CoordinateMapper("", b"")
            return ParsedModule(
                file_path=file_path,
                source_text="",
                source_bytes=b"",
                encoding="unknown",
                tree=None,
                mapper=mapper,
                encoding_error=str(e),
            )

        return self.parse_string(source_text, file_path=file_path, raw_bytes=raw_bytes, encoding=encoding)

    def parse_string(
        self,
        source_code: str,
        file_path: str = "<string>",
        raw_bytes: Optional[bytes] = None,
        encoding: str = "utf-8",
    ) -> ParsedModule:
        """Parses an in-memory Python source string into a ParsedModule."""
        if raw_bytes is None:
            raw_bytes = source_code.encode(encoding)

        mapper = CoordinateMapper(source_code, raw_bytes, encoding=encoding)

        try:
            tree = ast.parse(source_code, filename=file_path)
        except SyntaxError as e:
            syntax_err_dict = {
                "message": e.msg or "SyntaxError in Python code",
                "line": e.lineno or 1,
                "column": e.offset or 1,
                "text": e.text.strip() if e.text else "",
            }
            return ParsedModule(
                file_path=file_path,
                source_text=source_code,
                source_bytes=raw_bytes,
                encoding=encoding,
                tree=None,
                mapper=mapper,
                syntax_error=syntax_err_dict,
            )

        # Extract functions and classes
        functions, classes = self._extract_symbols(tree, mapper)

        return ParsedModule(
            file_path=file_path,
            source_text=source_code,
            source_bytes=raw_bytes,
            encoding=encoding,
            tree=tree,
            mapper=mapper,
            functions=functions,
            classes=classes,
        )

    def _extract_symbols(
        self, tree: ast.Module, mapper: CoordinateMapper
    ) -> Tuple[List[FunctionMetadata], List[ClassMetadata]]:
        """
        Walks AST to extract function and class definitions with hierarchical symbol paths,
        including nested functions and class methods.
        """
        functions: List[FunctionMetadata] = []
        classes: List[ClassMetadata] = []

        def _collect_nested_functions(parent_node: ast.AST, prefix: str) -> List[FunctionMetadata]:
            nested: List[FunctionMetadata] = []
            for child in ast.iter_child_nodes(parent_node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fn_name = f"{prefix}.{child.name}" if prefix else child.name
                    meta = self._build_function_metadata(child, fn_name, mapper)
                    nested.append(meta)
                    nested.extend(_collect_nested_functions(child, fn_name))
            return nested

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_meta = self._build_function_metadata(node, node.name, mapper)
                functions.append(fn_meta)
                functions.extend(_collect_nested_functions(node, node.name))
            elif isinstance(node, ast.ClassDef):
                cls_meta = self._build_class_metadata(node, mapper)
                classes.append(cls_meta)
                # Also include class methods and any nested functions inside methods
                for m in cls_meta.methods:
                    functions.append(m)
                    functions.extend(_collect_nested_functions(m.node, m.qualified_name))

        return functions, classes

    def _build_function_metadata(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        qualified_name: str,
        mapper: CoordinateMapper,
    ) -> FunctionMetadata:
        """Extracts complete metrics and coordinates for a function."""
        node_range = mapper.extract_node_range(node)
        node_snippet = mapper.extract_node_snippet(node)

        visitor = PythonComplexityVisitor()
        visitor.visit(node)

        loc = max(1, node_range.end_line - node_range.start_line + 1)

        return FunctionMetadata(
            name=node.name,
            qualified_name=qualified_name,
            node=node,
            range=node_range,
            snippet=node_snippet,
            cyclomatic_complexity=visitor.complexity,
            loop_depth=visitor.max_loop_depth,
            has_nested_loops=visitor.has_nested_loops,
            repeated_calls_in_loop=visitor.repeated_calls_in_loop,
            large_alloc_in_loop=visitor.large_alloc_in_loop,
            has_unsafe_eval=visitor.has_unsafe_eval,
            has_side_effects=visitor.has_side_effects,
            loc=loc,
        )

    def _build_class_metadata(self, node: ast.ClassDef, mapper: CoordinateMapper) -> ClassMetadata:
        """Extracts class definition and its constituent methods."""
        cls_range = mapper.extract_node_range(node)
        methods: List[FunctionMetadata] = []

        for child in node.body:
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method_qual_name = f"{node.name}.{child.name}"
                fn_meta = self._build_function_metadata(child, method_qual_name, mapper)
                methods.append(fn_meta)

        return ClassMetadata(name=node.name, node=node, range=cls_range, methods=methods)

