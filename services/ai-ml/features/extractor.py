"""
GreenCode AI - Static AST & Radon Feature Extractor.

Statically analyzes Python source code without execution to extract a typed
FeatureVector characterizing loop structures, container usages, mutation patterns,
and code complexity.
"""
from __future__ import annotations

import ast
import math
from typing import Any, Optional, Sequence, Union

from pydantic import BaseModel, Field

# Try importing radon, fallback gracefully if not available
cc_visit: Any = None
try:
    from radon.complexity import cc_visit
    _RADON_AVAILABLE = True
except ImportError:
    _RADON_AVAILABLE = False


class FeatureVector(BaseModel):
    """
    Typed feature vector characterizing loop and container optimization potential.
    """
    loop_depth: int = 0
    n_nested_loops: int = 0
    in_comprehension: bool = False
    n_lookups_static: int = 0
    container_kind: str = "unknown"
    container_len_known: bool = False
    container_len: Optional[int] = None
    iter_len_known: bool = False
    iter_len: Optional[int] = None
    mutated_in_loop: bool = False
    shared_container: bool = False
    unknown_calls: bool = False
    simple_stmts: bool = True
    elements_hashable: Optional[bool] = None
    query_type_known: bool = False
    cyclomatic_complexity: int = 1
    function_loc: int = 0
    has_tests_nearby: bool = False
    target_container: Optional[str] = None
    error: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        """Convert feature vector to dictionary."""
        return self.model_dump()


LOOP_NODES = (ast.For, ast.AsyncFor, ast.While)
COMP_NODES = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
ALL_LOOP_LIKE = LOOP_NODES + COMP_NODES

MUTATION_METHODS = {
    "append",
    "extend",
    "insert",
    "remove",
    "pop",
    "clear",
    "sort",
    "reverse",
}

SAFE_BUILTIN_FUNCS = {
    "len",
    "range",
    "enumerate",
    "zip",
    "isinstance",
    "issubclass",
    "int",
    "float",
    "str",
    "bool",
    "print",
    "abs",
    "round",
    "min",
    "max",
    "sum",
    "ord",
    "chr",
    "repr",
    "iter",
    "next",
    "hash",
    "id",
    "type",
}

SAFE_METHOD_NAMES = {
    "get",
    "keys",
    "values",
    "items",
    "startswith",
    "endswith",
    "strip",
    "lower",
    "upper",
    "split",
    "join",
    "count",
    "index",
    "find",
}


class FeatureExtractor:
    """
    Pure-static AST feature extractor for Python code.
    Never executes source code.
    """

    def __init__(self, source: str, file_path: Optional[str] = None) -> None:
        self.source = source
        self.file_path = file_path
        self.lines = source.splitlines()
        self.tree: Optional[ast.AST] = None
        self.syntax_error: Optional[str] = None

        try:
            self.tree = ast.parse(source)
            self._link_parents(self.tree)
        except SyntaxError as e:
            self.syntax_error = f"{type(e).__name__}: {e.msg} at line {e.lineno}"

    @staticmethod
    def _link_parents(tree: ast.AST) -> None:
        for parent in ast.walk(tree):
            for child in ast.iter_child_nodes(parent):
                setattr(child, "parent", parent)

    def extract(
        self,
        start_line: Optional[int] = None,
        end_line: Optional[int] = None,
        target_lines: Optional[Union[tuple[int, int], Sequence[int], range, int]] = None,
    ) -> FeatureVector:
        """
        Extract features for the specified target line range.
        """
        if self.syntax_error or self.tree is None:
            return FeatureVector(
                loop_depth=0,
                n_nested_loops=0,
                in_comprehension=False,
                n_lookups_static=0,
                container_kind="unknown",
                container_len_known=False,
                container_len=None,
                iter_len_known=False,
                iter_len=None,
                mutated_in_loop=False,
                shared_container=False,
                unknown_calls=False,
                simple_stmts=False,
                elements_hashable=None,
                query_type_known=False,
                cyclomatic_complexity=0,
                function_loc=len(self.lines),
                has_tests_nearby=False,
                error=self.syntax_error,
            )

        t_start, t_end = self._normalize_line_range(start_line, end_line, target_lines)
        enclosing_scope = self._find_enclosing_scope(t_start)
        target_node = self._find_target_construct(t_start, t_end, enclosing_scope)

        # 1. Loop Depth & Nesting
        loop_depth = self._calculate_loop_depth(target_node)
        n_nested_loops = self._count_nested_loops(target_node)
        in_comprehension = self._check_in_comprehension(target_node)

        # 2. Lookups & Container Discovery
        n_lookups_static, container_expr, query_expr = self._analyze_lookups(target_node, t_start, t_end)

        # 3. Container Resolution
        container_name, container_details = self._resolve_container(container_expr, enclosing_scope)

        # 4. Mutation Detection
        mutated_in_loop = self._detect_mutation(target_node, container_name, container_expr)

        # 5. Shared Container Analysis
        shared_container = self._check_shared_container(container_name, container_details, enclosing_scope)

        # 6. Iteration Length
        iter_len_known, iter_len = self._analyze_iter_len(target_node, enclosing_scope)

        # 7. Unknown Calls & Simple Statements
        unknown_calls = self._detect_unknown_calls(target_node, container_name)
        simple_stmts = self._evaluate_simple_stmts(target_node)

        # 8. Query Type & Elements Hashability
        query_type_known = self._check_query_type_known(query_expr, target_node, enclosing_scope)
        elements_hashable = container_details.get("elements_hashable")

        # 9. Cyclomatic Complexity & LOC
        cc = self._calculate_complexity(enclosing_scope)
        function_loc = self._calculate_loc(enclosing_scope)

        # 10. Nearby Tests Detection
        has_tests_nearby = self._detect_tests_nearby(enclosing_scope)

        return FeatureVector(
            loop_depth=loop_depth,
            n_nested_loops=n_nested_loops,
            in_comprehension=in_comprehension,
            n_lookups_static=n_lookups_static,
            container_kind=container_details.get("container_kind", "unknown"),
            container_len_known=container_details.get("container_len_known", False),
            container_len=container_details.get("container_len"),
            iter_len_known=iter_len_known,
            iter_len=iter_len,
            mutated_in_loop=mutated_in_loop,
            shared_container=shared_container,
            unknown_calls=unknown_calls,
            simple_stmts=simple_stmts,
            elements_hashable=elements_hashable,
            query_type_known=query_type_known,
            cyclomatic_complexity=cc,
            function_loc=function_loc,
            has_tests_nearby=has_tests_nearby,
            target_container=container_name,
        )

    def _normalize_line_range(
        self,
        start_line: Optional[int],
        end_line: Optional[int],
        target_lines: Optional[Union[tuple[int, int], Sequence[int], range, int]],
    ) -> tuple[int, int]:
        total_lines = max(1, len(self.lines))
        if target_lines is not None:
            if isinstance(target_lines, (tuple, list)):
                if len(target_lines) == 1:
                    return target_lines[0], target_lines[0]
                return target_lines[0], target_lines[1]
            if isinstance(target_lines, int):
                return target_lines, target_lines
            if isinstance(target_lines, range):
                return target_lines.start, (target_lines.stop - 1 if target_lines.stop > target_lines.start else target_lines.start)

        if start_line is not None:
            e = end_line if end_line is not None else start_line
            return start_line, e

        return 1, total_lines

    def _find_enclosing_scope(self, line: int) -> ast.AST:
        assert self.tree is not None
        best_scope: ast.AST = self.tree
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                s = getattr(node, "lineno", 0)
                e = getattr(node, "end_lineno", s)
                if s <= line <= e:
                    best_scope = node
        return best_scope

    def _find_target_construct(
        self,
        start_line: int,
        end_line: int,
        scope: ast.AST,
    ) -> Optional[ast.AST]:
        assert self.tree is not None
        matches: list[tuple[int, ast.AST]] = []
        for node in ast.walk(scope):
            if isinstance(node, ALL_LOOP_LIKE):
                s = getattr(node, "lineno", 0)
                e = getattr(node, "end_lineno", s)
                # Check line overlap
                if not (e < start_line or s > end_line):
                    # Span size (smaller span is more specific)
                    span = e - s
                    matches.append((span, node))

        if matches:
            # Prefer exact start_line match if specified
            exact_matches = [node for _, node in matches if getattr(node, "lineno", 0) == start_line]
            if exact_matches:
                return exact_matches[0]
            matches.sort(key=lambda x: x[0])
            return matches[0][1]

        # If no loop overlapping target lines, check if any loop exists in scope
        for node in ast.walk(scope):
            if isinstance(node, ALL_LOOP_LIKE):
                return node

        return None

    def _calculate_loop_depth(self, node: Optional[ast.AST]) -> int:
        if node is None:
            return 0
        depth = 0
        curr: Optional[ast.AST] = node
        while curr is not None:
            if isinstance(curr, ALL_LOOP_LIKE):
                depth += 1
            curr = getattr(curr, "parent", None)
        return depth

    def _count_nested_loops(self, node: Optional[ast.AST]) -> int:
        if node is None:
            return 0
        count = 0
        for child in ast.walk(node):
            if child is not node and isinstance(child, LOOP_NODES):
                count += 1
        return count

    def _check_in_comprehension(self, node: Optional[ast.AST]) -> bool:
        if node is None:
            return False
        curr: Optional[ast.AST] = node
        while curr is not None:
            if isinstance(curr, COMP_NODES):
                return True
            curr = getattr(curr, "parent", None)
        return False

    def _analyze_lookups(
        self,
        node: Optional[ast.AST],
        start_line: int,
        end_line: int,
    ) -> tuple[int, Optional[ast.AST], Optional[ast.AST]]:
        search_root = node if node is not None else self.tree
        assert search_root is not None

        lookups = 0
        primary_container: Optional[ast.AST] = None
        primary_query: Optional[ast.AST] = None

        for child in ast.walk(search_root):
            if isinstance(child, ast.Compare):
                for op, comp in zip(child.ops, child.comparators):
                    if isinstance(op, (ast.In, ast.NotIn)):
                        lookups += 1
                        if primary_container is None:
                            primary_container = comp
                            primary_query = child.left

            elif isinstance(child, ast.Call):
                if isinstance(child.func, ast.Attribute) and child.func.attr == "get":
                    lookups += 1
                    if primary_container is None:
                        primary_container = child.func.value
                        if child.args:
                            primary_query = child.args[0]

        # If no membership test found, check loop iterable
        if primary_container is None and node is not None:
            if isinstance(node, (ast.For, ast.AsyncFor)):
                primary_container = node.iter
            elif isinstance(node, COMP_NODES) and node.generators:
                primary_container = node.generators[0].iter

        return lookups, primary_container, primary_query

    def _resolve_container(
        self,
        expr: Optional[ast.AST],
        scope: ast.AST,
    ) -> tuple[Optional[str], dict[str, Any]]:
        info: dict[str, Any] = {
            "container_kind": "unknown",
            "container_len_known": False,
            "container_len": None,
            "elements_hashable": None,
            "is_attribute": False,
            "is_global": False,
            "is_param": False,
        }
        if expr is None:
            return None, info

        # Direct literal or comprehension checks
        literal_info = self._inspect_container_value(expr)
        if literal_info.get("container_kind") != "unknown":
            info.update(literal_info)
            name = ast.unparse(expr) if hasattr(ast, "unparse") else str(type(expr).__name__)
            return name, info

        # Attribute container (e.g. self.items, obj.whitelist)
        if isinstance(expr, ast.Attribute):
            name = ast.unparse(expr) if hasattr(ast, "unparse") else f"{getattr(expr.value, 'id', 'obj')}.{expr.attr}"
            info["container_kind"] = "attribute"
            info["is_attribute"] = True
            info["shared_container"] = True
            return name, info

        # Name container (e.g. my_list)
        if isinstance(expr, ast.Name):
            name = expr.id

            # Check if parameter
            if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                all_args = [a.arg for a in scope.args.args + scope.args.posonlyargs + scope.args.kwonlyargs]
                if scope.args.vararg:
                    all_args.append(scope.args.vararg.arg)
                if scope.args.kwarg:
                    all_args.append(scope.args.kwarg.arg)

                if name in all_args:
                    info["is_param"] = True
                    # Check type annotation if present
                    for a in scope.args.args + scope.args.posonlyargs + scope.args.kwonlyargs:
                        if a.arg == name and a.annotation:
                            ann_str = ast.unparse(a.annotation).lower() if hasattr(ast, "unparse") else ""
                            if "list" in ann_str:
                                info["container_kind"] = "list"
                            elif "set" in ann_str:
                                info["container_kind"] = "set"
                            elif "dict" in ann_str:
                                info["container_kind"] = "dict"
                            elif "str" in ann_str:
                                info["container_kind"] = "str"

            # Check if global
            for n in ast.walk(scope):
                if isinstance(n, ast.Global) and name in n.names:
                    info["is_global"] = True

            # Trace assignments in scope
            assigned_val = self._find_assignment_in_scope(name, scope)
            if assigned_val is not None:
                val_info = self._inspect_container_value(assigned_val)
                info.update(val_info)
                if scope is self.tree:
                    info["is_global"] = True
            else:
                # Check top-level module assignments if not assigned in local scope
                mod_assigned = self._find_module_level_assignment(name)
                if mod_assigned is not None:
                    info["is_global"] = True
                    val_info = self._inspect_container_value(mod_assigned)
                    info.update(val_info)
                elif name.isupper():
                    info["is_global"] = True

            # Also mark as global if defined at top-level module scope or uppercase constant
            if not info.get("is_global"):
                if self._find_module_level_assignment(name) is not None:
                    info["is_global"] = True
                elif name.isupper():
                    info["is_global"] = True

            if info["is_global"] and info["container_kind"] == "unknown":
                info["container_kind"] = "global"

            return name, info

        name = ast.unparse(expr) if hasattr(ast, "unparse") else "expr"
        return name, info

    def _find_module_level_assignment(self, name: str) -> Optional[ast.AST]:
        if not self.tree or not isinstance(self.tree, ast.Module):
            return None
        for stmt in self.tree.body:
            if isinstance(stmt, ast.Assign):
                for target in stmt.targets:
                    if isinstance(target, ast.Name) and target.id == name:
                        return stmt.value
            elif isinstance(stmt, ast.AnnAssign):
                if isinstance(stmt.target, ast.Name) and stmt.target.id == name and stmt.value is not None:
                    return stmt.value
        return None

    def _find_assignment_in_scope(self, name: str, scope: ast.AST) -> Optional[ast.AST]:
        assignments: list[ast.AST] = []
        for n in ast.walk(scope):
            if isinstance(n, ast.Assign):
                for target in n.targets:
                    if isinstance(target, ast.Name) and target.id == name:
                        assignments.append(n.value)
            elif isinstance(n, ast.AnnAssign):
                if isinstance(n.target, ast.Name) and n.target.id == name and n.value is not None:
                    assignments.append(n.value)
        return assignments[-1] if assignments else None

    def _inspect_container_value(self, val: ast.AST) -> dict[str, Any]:
        info: dict[str, Any] = {
            "container_kind": "unknown",
            "container_len_known": False,
            "container_len": None,
            "elements_hashable": None,
        }

        if isinstance(val, ast.List):
            info["container_kind"] = "list"
            info["container_len_known"] = True
            info["container_len"] = len(val.elts)
            info["elements_hashable"] = self._check_elements_hashable(val.elts)

        elif isinstance(val, ast.Set):
            info["container_kind"] = "set"
            info["container_len_known"] = True
            info["container_len"] = len(val.elts)
            info["elements_hashable"] = True

        elif isinstance(val, ast.Dict):
            info["container_kind"] = "dict"
            info["container_len_known"] = True
            info["container_len"] = len(val.keys)
            info["elements_hashable"] = True

        elif isinstance(val, ast.Tuple):
            info["container_kind"] = "tuple"
            info["container_len_known"] = True
            info["container_len"] = len(val.elts)
            info["elements_hashable"] = self._check_elements_hashable(val.elts)

        elif isinstance(val, ast.Constant):
            if isinstance(val.value, str):
                info["container_kind"] = "str"
                info["container_len_known"] = True
                info["container_len"] = len(val.value)
                info["elements_hashable"] = True

        elif isinstance(val, ast.ListComp):
            info["container_kind"] = "list"

        elif isinstance(val, ast.SetComp):
            info["container_kind"] = "set"
            info["elements_hashable"] = True

        elif isinstance(val, ast.DictComp):
            info["container_kind"] = "dict"
            info["elements_hashable"] = True

        elif isinstance(val, ast.GeneratorExp):
            info["container_kind"] = "generator"

        elif isinstance(val, ast.Call):
            fname = getattr(val.func, "id", None)
            if fname == "range":
                info["container_kind"] = "range"
                r_len = self._calc_range_len(val.args)
                if r_len is not None:
                    info["container_len_known"] = True
                    info["container_len"] = r_len

            elif fname == "list":
                info["container_kind"] = "list"
                if val.args and isinstance(val.args[0], (ast.List, ast.Tuple, ast.Set)):
                    info["container_len_known"] = True
                    info["container_len"] = len(val.args[0].elts)
                elif val.args and isinstance(val.args[0], ast.Call) and getattr(val.args[0].func, "id", None) == "range":
                    r_len = self._calc_range_len(val.args[0].args)
                    if r_len is not None:
                        info["container_len_known"] = True
                        info["container_len"] = r_len

            elif fname == "set":
                info["container_kind"] = "set"
                info["elements_hashable"] = True
                if val.args and isinstance(val.args[0], (ast.List, ast.Tuple, ast.Set)):
                    info["container_len_known"] = True
                    info["container_len"] = len(val.args[0].elts)

            elif fname == "dict":
                info["container_kind"] = "dict"
                info["elements_hashable"] = True

            elif fname == "tuple":
                info["container_kind"] = "tuple"

        return info

    def _calc_range_len(self, args: list[ast.expr]) -> Optional[int]:
        try:
            if len(args) == 1:
                if isinstance(args[0], ast.Constant) and isinstance(args[0].value, int):
                    return max(0, args[0].value)
            elif len(args) == 2:
                if (
                    isinstance(args[0], ast.Constant) and isinstance(args[0].value, int)
                    and isinstance(args[1], ast.Constant) and isinstance(args[1].value, int)
                ):
                    return max(0, args[1].value - args[0].value)
            elif len(args) == 3:
                if (
                    isinstance(args[0], ast.Constant) and isinstance(args[0].value, int)
                    and isinstance(args[1], ast.Constant) and isinstance(args[1].value, int)
                    and isinstance(args[2], ast.Constant) and isinstance(args[2].value, int)
                    and args[2].value != 0
                ):
                    return max(0, math.ceil((args[1].value - args[0].value) / args[2].value))
        except Exception:
            pass
        return None

    def _check_elements_hashable(self, elements: list[ast.expr]) -> Optional[bool]:
        if not elements:
            return True
        for elt in elements:
            if isinstance(elt, (ast.List, ast.Dict, ast.Set)):
                return False
            if isinstance(elt, ast.Tuple):
                sub = self._check_elements_hashable(elt.elts)
                if sub is False:
                    return False
            elif not isinstance(elt, ast.Constant):
                return None
        return True

    def _detect_mutation(
        self,
        node: Optional[ast.AST],
        container_name: Optional[str],
        container_expr: Optional[ast.AST],
    ) -> bool:
        if node is None or not container_name:
            return False

        # Gather target statements/expressions inside the loop body
        body_nodes: list[ast.AST] = []
        if hasattr(node, "body"):
            body_stmts = getattr(node, "body", [])
            for stmt in body_stmts:
                body_nodes.extend(ast.walk(stmt))
        if hasattr(node, "orelse"):
            for stmt in getattr(node, "orelse", []):
                body_nodes.extend(ast.walk(stmt))

        is_attr_container = "." in container_name

        for child in body_nodes:
            # 1. Method call mutation (append, extend, insert, remove, pop, clear, sort, reverse)
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute):
                if child.func.attr in MUTATION_METHODS:
                    target_repr = ast.unparse(child.func.value) if hasattr(ast, "unparse") else getattr(child.func.value, "id", "")
                    if target_repr == container_name:
                        return True

            # 2. del statement
            elif isinstance(child, ast.Delete):
                for target in child.targets:
                    if self._matches_container(target, container_name):
                        return True

            # 3. Subscript assignment: container[i] = val
            elif isinstance(child, ast.Assign):
                for target in child.targets:
                    if isinstance(target, ast.Subscript):
                        if self._matches_container(target.value, container_name):
                            return True
                    elif isinstance(target, (ast.Name, ast.Attribute)):
                        # Rebinding inside loop: container = ...
                        if self._matches_container(target, container_name):
                            return True

            # 4. Augmented assignment: container += ... or container[i] += ...
            elif isinstance(child, ast.AugAssign):
                if self._matches_container(child.target, container_name):
                    return True
                if isinstance(child.target, ast.Subscript) and self._matches_container(child.target.value, container_name):
                    return True

            # 5. Annotated assignment / Walrus rebinding
            elif isinstance(child, ast.AnnAssign):
                if self._matches_container(child.target, container_name):
                    return True
            elif isinstance(child, ast.NamedExpr):
                if self._matches_container(child.target, container_name):
                    return True

        return False

    def _matches_container(self, target: ast.AST, container_name: str) -> bool:
        if isinstance(target, ast.Name):
            return target.id == container_name
        if isinstance(target, ast.Attribute):
            name = ast.unparse(target) if hasattr(ast, "unparse") else f"{getattr(target.value, 'id', '')}.{target.attr}"
            return name == container_name
        if isinstance(target, ast.Subscript):
            return self._matches_container(target.value, container_name)
        return False

    def _check_shared_container(
        self,
        container_name: Optional[str],
        details: dict[str, Any],
        scope: ast.AST,
    ) -> bool:
        if not container_name:
            return False
        if details.get("is_attribute") or details.get("is_global") or details.get("is_param"):
            return True

        # Check if aliased or passed to functions in scope
        for n in ast.walk(scope):
            if isinstance(n, ast.Assign):
                # alias = container
                if isinstance(n.value, ast.Name) and n.value.id == container_name:
                    return True
            elif isinstance(n, ast.Call):
                for arg in n.args:
                    if isinstance(arg, ast.Name) and arg.id == container_name:
                        return True

        return False

    def _analyze_iter_len(
        self,
        node: Optional[ast.AST],
        scope: ast.AST,
    ) -> tuple[bool, Optional[int]]:
        if node is None:
            return False, None

        iter_node: Optional[ast.AST] = None
        if isinstance(node, (ast.For, ast.AsyncFor)):
            iter_node = node.iter
        elif isinstance(node, COMP_NODES) and node.generators:
            iter_node = node.generators[0].iter

        if iter_node is None:
            return False, None

        # Inspect iter node directly
        iter_info = self._inspect_container_value(iter_node)
        if iter_info.get("container_len_known"):
            return True, iter_info.get("container_len")

        # Trace name assignment in scope
        if isinstance(iter_node, ast.Name):
            assigned = self._find_assignment_in_scope(iter_node.id, scope)
            if assigned is not None:
                info = self._inspect_container_value(assigned)
                if info.get("container_len_known"):
                    return True, info.get("container_len")

        return False, None

    def _detect_unknown_calls(
        self,
        node: Optional[ast.AST],
        container_name: Optional[str],
    ) -> bool:
        if node is None:
            return False

        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                func = child.func
                if isinstance(func, ast.Name):
                    if func.id not in SAFE_BUILTIN_FUNCS:
                        return True
                elif isinstance(func, ast.Attribute):
                    attr = func.attr
                    target_name = ast.unparse(func.value) if hasattr(ast, "unparse") else getattr(func.value, "id", "")
                    if attr in MUTATION_METHODS and target_name == container_name:
                        continue
                    if attr not in SAFE_METHOD_NAMES and attr not in MUTATION_METHODS:
                        return True
        return False

    def _evaluate_simple_stmts(self, node: Optional[ast.AST]) -> bool:
        if node is None:
            return True
        if not hasattr(node, "body"):
            return True

        body = getattr(node, "body", [])
        if len(body) > 15:
            return False

        for child in ast.walk(node):
            if child is node:
                continue
            if isinstance(child, (ast.Try, ast.With, ast.AsyncWith, ast.FunctionDef, ast.ClassDef)):
                return False
            if isinstance(child, LOOP_NODES) and child is not node:
                return False

        return True

    def _check_query_type_known(
        self,
        query: Optional[ast.AST],
        loop: Optional[ast.AST],
        scope: ast.AST,
    ) -> bool:
        if query is None:
            return False
        if isinstance(query, ast.Constant):
            return True

        if isinstance(query, ast.Name):
            q_name = query.id
            # Check if query is the loop variable and loop iterates over known typed range/string
            if loop is not None and isinstance(loop, (ast.For, ast.AsyncFor)):
                if isinstance(loop.target, ast.Name) and loop.target.id == q_name:
                    if isinstance(loop.iter, ast.Call) and getattr(loop.iter.func, "id", None) == "range":
                        return True
                    if isinstance(loop.iter, ast.Constant) and isinstance(loop.iter.value, str):
                        return True

            # Check if annotated in scope
            for n in ast.walk(scope):
                if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id == q_name:
                    return True

            # Check assignment in scope
            assigned = self._find_assignment_in_scope(q_name, scope)
            if assigned is not None and isinstance(assigned, ast.Constant):
                return True

        return False

    def _calculate_complexity(self, scope: ast.AST) -> int:
        if _RADON_AVAILABLE:
            try:
                blocks = cc_visit(self.source)
                if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for b in blocks:
                        if getattr(b, "name", "") == scope.name:
                            return int(b.complexity)
                if blocks:
                    return int(max(b.complexity for b in blocks))
            except Exception:
                pass
        return self._ast_cyclomatic_complexity(scope)

    def _ast_cyclomatic_complexity(self, node: ast.AST) -> int:
        cc = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor, ast.ExceptHandler, ast.With, ast.Assert)):
                cc += 1
            elif isinstance(child, ast.BoolOp):
                cc += len(child.values) - 1
            elif isinstance(child, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                cc += len(child.generators)
        return cc

    def _calculate_loc(self, scope: ast.AST) -> int:
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            s = getattr(scope, "lineno", 1)
            e = getattr(scope, "end_lineno", s)
            return max(1, e - s + 1)
        return max(1, len(self.lines))

    def _detect_tests_nearby(self, scope: ast.AST) -> bool:
        if self.file_path and ("test" in self.file_path.lower() or "spec" in self.file_path.lower()):
            return True
        assert self.tree is not None
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Assert):
                return True
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                n.name.startswith("test_") or n.name.endswith("_test")
            ):
                return True
            if isinstance(n, ast.ClassDef) and (n.name.startswith("Test") or n.name.endswith("Test")):
                return True
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                for alias in n.names:
                    if alias.name in ("pytest", "unittest"):
                        return True
        return False


def extract_features(
    source: str,
    target_lines: Optional[Union[tuple[int, int], Sequence[int], range, int]] = None,
    start_line: Optional[int] = None,
    end_line: Optional[int] = None,
    file_path: Optional[str] = None,
) -> FeatureVector:
    """
    Public API: Statically extract a typed FeatureVector from Python source.

    Args:
        source: Python source code string.
        target_lines: Optional (start_line, end_line) tuple or line number.
        start_line: Optional start line number (1-indexed).
        end_line: Optional end line number (1-indexed).
        file_path: Optional file path for context (e.g. test detection).

    Returns:
        FeatureVector instance with all extracted metrics.
    """
    extractor = FeatureExtractor(source=source, file_path=file_path)
    return extractor.extract(start_line=start_line, end_line=end_line, target_lines=target_lines)
