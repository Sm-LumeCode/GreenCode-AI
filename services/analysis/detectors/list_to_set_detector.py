"""
Repeated List-Membership Detector for GreenCode AI.

Identifies opportunities where 'item in target_list' or 'item not in target_list'
is evaluated repeatedly inside loop bodies, and runs comprehensive safety checks
to determine if set conversion is safe, uncertain, or unsafe.

Fixes applied:
- Do not recommend list-to-set conversion unless the collection is proven to be a list.
  (Skips sets, dicts, tuples, ranges, and strings where set conversion is redundant or harmful).
- Avoids duplicate findings by enforcing scoped loop traversal (does not descend into nested functions/classes).
- Analyzes module-level loops even when functions also exist in the file.
- Tracks variable definitions strictly lexically preceding the loop.
"""
from __future__ import annotations

import ast
from typing import Any, Dict, List, Optional, Set, Tuple

from services.analysis.detectors.base import BaseDetector
from services.analysis.detectors.safety_checker import SafetyChecker
from services.analysis.language_adapters.python_adapter import FunctionMetadata, ParsedModule
from services.analysis.schemas import AnalysisFinding, OptimizationCategory


class ListToSetDetector(BaseDetector):
    """Detects in-loop list membership lookups with conservative safety checks."""

    @property
    def rule_id(self) -> str:
        return "R-LOOP-LIST-MEMBERSHIP"

    @property
    def category(self) -> OptimizationCategory:
        return "REPEATED_COMPUTATION"

    @property
    def description(self) -> str:
        return (
            "Detects repeated list membership checks ('x in target_list') inside loops "
            "that could be hoisted as a pre-computed set lookup."
        )

    def detect(self, parsed_module: ParsedModule) -> List[AnalysisFinding]:
        if not parsed_module.is_valid or parsed_module.tree is None:
            return []

        findings: List[AnalysisFinding] = []
        mapper = parsed_module.mapper
        file_path = parsed_module.file_path

        # 1. ALWAYS analyze module-level code for top-level loops (even if functions exist)
        module_findings = self._analyze_scope(
            scope_node=parsed_module.tree,
            symbol_name="<module>",
            file_path=file_path,
            mapper=mapper,
            fn_meta=None,
        )
        findings.extend(module_findings)

        # 2. Analyze each function / method scope for its own scoped loops
        for fn in parsed_module.functions:
            fn_findings = self._analyze_scope(
                scope_node=fn.node,
                symbol_name=fn.qualified_name,
                file_path=file_path,
                mapper=mapper,
                fn_meta=fn,
            )
            findings.extend(fn_findings)

        return findings

    def _get_scoped_loops(self, scope_node: ast.AST) -> List[ast.AST]:
        """
        Gathers loop nodes belonging directly to scope_node without crossing
        into any nested FunctionDef, AsyncFunctionDef, or ClassDef.
        Prevents duplicate findings from nested scopes.
        """
        loops: List[ast.AST] = []

        def _traverse(node: ast.AST) -> None:
            for child in ast.iter_child_nodes(node):
                # Do NOT descend into child function or class boundaries
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                if isinstance(child, (ast.For, ast.AsyncFor, ast.While)):
                    loops.append(child)
                _traverse(child)

        _traverse(scope_node)
        return loops

    def _analyze_scope(
        self,
        scope_node: ast.AST,
        symbol_name: str,
        file_path: str,
        mapper: Any,
        fn_meta: Optional[FunctionMetadata],
    ) -> List[AnalysisFinding]:
        findings: List[AnalysisFinding] = []

        # Track parameters and their type annotations if scope is a function
        parameters: Dict[str, Optional[ast.AST]] = {}
        if isinstance(scope_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for arg in scope_node.args.args:
                parameters[arg.arg] = arg.annotation
            if scope_node.args.vararg:
                parameters[scope_node.args.vararg.arg] = scope_node.args.vararg.annotation
            if scope_node.args.kwarg:
                parameters[scope_node.args.kwarg.arg] = scope_node.args.kwarg.annotation

        # Find scoped loops without crossing function boundaries
        scoped_loops = self._get_scoped_loops(scope_node)

        for loop_node in scoped_loops:
            loop_findings = self._analyze_loop(
                loop_node=loop_node,
                scope_node=scope_node,
                parameters=parameters,
                symbol_name=symbol_name,
                file_path=file_path,
                mapper=mapper,
                fn_meta=fn_meta,
            )
            findings.extend(loop_findings)

        return findings

    def _find_definition_before_loop(
        self, scope_node: ast.AST, var_name: str, loop_lineno: int
    ) -> Optional[ast.AST]:
        """
        Finds the latest assignment to var_name that lexically precedes loop_lineno.
        Ignores definitions that occur after the loop or inside nested functions.
        """
        latest_def: Optional[ast.AST] = None
        latest_lineno = -1

        for child in ast.iter_child_nodes(scope_node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(child, ast.Assign) and child.lineno < loop_lineno:
                for target in child.targets:
                    if isinstance(target, ast.Name) and target.id == var_name:
                        if child.lineno > latest_lineno:
                            latest_lineno = child.lineno
                            latest_def = child
            elif isinstance(child, ast.AnnAssign) and child.lineno < loop_lineno:
                if isinstance(child.target, ast.Name) and child.target.id == var_name:
                    if child.lineno > latest_lineno:
                        latest_lineno = child.lineno
                        latest_def = child

        return latest_def

    def _is_known_non_list_type(self, def_node: ast.AST) -> bool:
        """
        Checks if the definition clearly establishes a non-list collection
        (e.g. Set, Dict, Tuple, Range, Str) where list-to-set conversion is invalid or redundant.
        """
        val = None
        if isinstance(def_node, ast.Assign):
            val = def_node.value
        elif isinstance(def_node, ast.AnnAssign):
            val = def_node.value

        if val is None:
            return False

        # Set literals or set() calls
        if isinstance(val, ast.Set):
            return True
        if isinstance(val, ast.Call) and isinstance(val.func, ast.Name) and val.func.id in ("set", "dict", "tuple", "range"):
            return True
        # Dict literals
        if isinstance(val, ast.Dict):
            return True
        # Tuple literals
        if isinstance(val, ast.Tuple):
            return True
        # Constant strings
        if isinstance(val, ast.Constant) and isinstance(val.value, str):
            return True

        return False

    def _analyze_loop(
        self,
        loop_node: ast.AST,
        scope_node: ast.AST,
        parameters: Dict[str, Optional[ast.AST]],
        symbol_name: str,
        file_path: str,
        mapper: Any,
        fn_meta: Optional[FunctionMetadata],
    ) -> List[AnalysisFinding]:
        findings: List[AnalysisFinding] = []
        loop_lineno = getattr(loop_node, "lineno", 0)

        for child in ast.walk(loop_node):
            if isinstance(child, ast.Compare):
                for op, comp in zip(child.ops, child.comparators):
                    if isinstance(op, (ast.In, ast.NotIn)):
                        if isinstance(comp, ast.Name):
                            coll_name = comp.id
                            lookup_item = child.left

                            # Find definition strictly preceding the loop
                            coll_def_node = self._find_definition_before_loop(
                                scope_node, coll_name, loop_lineno
                            )

                            # If collection is proven to be a non-list (e.g. Set, Dict, Tuple, Str, Range),
                            # do NOT recommend list-to-set conversion!
                            if coll_def_node is not None and self._is_known_non_list_type(coll_def_node):
                                continue

                            # Determine collection origin and whether it is proven to be a list
                            if coll_name in parameters:
                                origin = "parameter"
                                param_annot = parameters[coll_name]
                                # Check if parameter annotation explicitly specifies non-list
                                if param_annot and isinstance(param_annot, ast.Name) and param_annot.id in ("set", "dict", "tuple", "str"):
                                    continue
                            elif coll_def_node is not None:
                                val = coll_def_node.value if isinstance(coll_def_node, ast.Assign) else getattr(coll_def_node, "value", None)
                                if isinstance(val, ast.List):
                                    origin = "literal_local"
                                elif isinstance(val, ast.Call) and isinstance(val.func, ast.Name) and val.func.id == "list":
                                    origin = "literal_local"
                                else:
                                    origin = "local_variable"
                            else:
                                origin = "global"

                            # Run conservative safety checks
                            safety_report = SafetyChecker.evaluate_list_to_set_safety(
                                collection_name=coll_name,
                                collection_origin=origin,
                                collection_def_node=coll_def_node,
                                loop_node=loop_node,
                                lookup_expr=lookup_item,
                                enclosing_scope=scope_node,
                            )

                            # Exact coordinate range for the compare expression
                            cmp_range = mapper.extract_node_range(child)
                            cmp_snippet = mapper.extract_node_snippet(child)

                            # Features forwarded to Member 1
                            features_dict = None
                            if fn_meta:
                                features_dict = fn_meta.to_member1_feature_vector(file_path).model_dump()

                            finding_id = (
                                f"opp-{symbol_name.replace('.', '_')}-L{cmp_range.start_line}-C{cmp_range.start_col}"
                            )

                            finding = AnalysisFinding(
                                finding_id=finding_id,
                                file_path=file_path,
                                symbol=symbol_name,
                                language="python",
                                rule_id=self.rule_id,
                                category=self.category,
                                range=cmp_range,
                                snippet=cmp_snippet,
                                description=(
                                    f"Repeated membership lookup '{cmp_snippet}' inside loop "
                                    f"over collection '{coll_name}'. "
                                    f"Status: {safety_report.status.upper()}."
                                ),
                                safety=safety_report,
                                features=features_dict,
                            )
                            findings.append(finding)

        return findings
