"""
Conservative Safety Checker for GreenCode AI.

Implements rigorous static safety checks for optimization transformations.
Adheres strictly to the Uncertainty Principle:
- Only optimizations with complete static proof of correctness are marked is_safe: True.
- Unproven, aliased, or partially verified candidates are marked status: 'uncertain'.
- Definite behavioral breaks (mutations, reassignment, unhashables) are marked status: 'unsafe'.
- False negatives are preferred over unsafe recommendations.
"""
from __future__ import annotations

import ast
from typing import List, Optional, Set, Tuple
from services.analysis.schemas import SafetyReport, SafetyStatus

MUTATING_LIST_METHODS = {
    "append",
    "extend",
    "insert",
    "remove",
    "pop",
    "clear",
    "sort",
    "reverse",
}


class SafetyChecker:
    """Evaluates behavioral preservation and safety for list-to-set transformations."""

    @staticmethod
    def evaluate_list_to_set_safety(
        collection_name: str,
        collection_origin: str,  # "literal_local", "parameter", "global", "unknown"
        collection_def_node: Optional[ast.AST],
        loop_node: ast.AST,
        lookup_expr: ast.AST,
        enclosing_scope: ast.AST,
    ) -> SafetyReport:
        reasons: List[str] = []
        assumptions: List[str] = []
        status: SafetyStatus = "safe"

        # ── 1. Check for Collection Mutation / Reassignment inside the Loop ────
        mutated, mutation_reason = SafetyChecker.is_mutated_or_reassigned_in_node(
            loop_node, collection_name
        )
        if mutated:
            return SafetyReport(
                is_safe=False,
                status="unsafe",
                reasons=[f"Collection '{collection_name}' is mutated or reassigned inside the loop: {mutation_reason}"],
                assumptions=[],
            )

        # ── 2. Check for Aliases and Mutation through Aliases ──────────────────
        aliases = SafetyChecker.find_aliases(enclosing_scope, collection_name)
        if aliases:
            # Check if any alias is mutated inside the loop or scope
            for alias_name in aliases:
                mut_alias, mut_reason = SafetyChecker.is_alias_mutated_in_node(
                    loop_node, alias_name, collection_name
                )
                if mut_alias:
                    return SafetyReport(
                        is_safe=False,
                        status="unsafe",
                        reasons=[
                            f"Collection '{collection_name}' is mutated through alias '{alias_name}' inside loop: {mut_reason}"
                        ],
                        assumptions=[],
                    )

                mut_scope, mut_scope_reason = SafetyChecker.is_alias_mutated_in_node(
                    enclosing_scope, alias_name, collection_name
                )
                if mut_scope:
                    return SafetyReport(
                        is_safe=False,
                        status="unsafe",
                        reasons=[
                            f"Collection '{collection_name}' is mutated through alias '{alias_name}' in scope: {mut_scope_reason}"
                        ],
                        assumptions=[],
                    )

                passed_alias, call_alias_reason = SafetyChecker.is_passed_to_function(
                    enclosing_scope, alias_name
                )
                if passed_alias:
                    reasons.append(
                        f"Alias '{alias_name}' of collection '{collection_name}' is passed to a function call: {call_alias_reason}. "
                        "External functions may mutate the collection in-place through the alias."
                    )
                    status = "uncertain"

            # If an alias exists in the scope, it could be mutated or escape externally
            reasons.append(
                f"Collection '{collection_name}' has alias(es) {sorted(list(aliases))}. "
                "In Python, multiple variables referencing the same mutable list introduce alias mutation hazards."
            )
            assumptions.append(f"Assumes alias(es) {sorted(list(aliases))} are never mutated.")
            status = "uncertain"

        # ── 3. Check if Collection is Passed to Any Function Call ──────────────
        passed_in_loop, call_reason_loop = SafetyChecker.is_passed_to_function(
            loop_node, collection_name
        )
        if passed_in_loop:
            reasons.append(
                f"Collection '{collection_name}' is passed to a function call inside the loop: {call_reason_loop}. "
                "In Python, lists are mutable and can be modified in-place by external functions."
            )
            assumptions.append(f"Assumes external functions do not mutate '{collection_name}' in-place.")
            status = "uncertain"

        passed_in_scope, call_reason_scope = SafetyChecker.is_passed_to_function(
            enclosing_scope, collection_name, before_node=loop_node
        )
        if passed_in_scope:
            reasons.append(
                f"Collection '{collection_name}' is passed to a function call before the loop: {call_reason_scope}. "
                "External functions may modify the collection contents prior to loop execution."
            )
            assumptions.append(f"Assumes external functions do not mutate '{collection_name}'.")
            status = "uncertain"

        # ── 4. Check Collection Provenance & Element Hashability ──────────────
        if collection_origin == "parameter":
            reasons.append(
                f"Collection '{collection_name}' is a function parameter. Its element types and hashability "
                "cannot be statically guaranteed at compile time."
            )
            assumptions.append(f"Assumes all elements in parameter '{collection_name}' are hashable.")
            assumptions.append(f"Assumes caller does not mutate '{collection_name}' concurrently.")
            status = "uncertain"

        elif collection_origin == "global":
            reasons.append(
                f"Collection '{collection_name}' is a global or non-local variable. "
                "It may be mutated concurrently or by invoked functions."
            )
            assumptions.append(f"Assumes global '{collection_name}' is not mutated concurrently.")
            status = "uncertain"

        elif collection_origin == "literal_local" and collection_def_node is not None:
            # Statically analyze literal elements (including deep recursive tuple checks)
            hashable_status, hash_detail = SafetyChecker.check_literal_elements_hashability(
                collection_def_node
            )
            if hashable_status == "unhashable":
                return SafetyReport(
                    is_safe=False,
                    status="unsafe",
                    reasons=[f"Collection '{collection_name}' contains unhashable elements: {hash_detail}."],
                    assumptions=[],
                )
            elif hashable_status == "unknown":
                reasons.append(
                    f"Collection '{collection_name}' contains dynamic expressions: {hash_detail}."
                )
                assumptions.append(f"Assumes dynamic elements in '{collection_name}' evaluate to hashable types.")
                status = "uncertain"
        else:
            reasons.append(
                f"Collection '{collection_name}' origin is dynamic or untracked. "
                "Cannot statically prove element types or mutation invariance."
            )
            assumptions.append(f"Assumes '{collection_name}' contains hashable elements.")
            status = "uncertain"

        # ── 5. Check Lookup Candidate Hashability ─────────────────────────────
        lookup_hashable, lookup_detail = SafetyChecker.check_lookup_candidate_hashability(
            lookup_expr
        )
        if lookup_hashable == "unhashable":
            return SafetyReport(
                is_safe=False,
                status="unsafe",
                reasons=[
                    f"Lookup candidate expression is statically unhashable ({lookup_detail}). "
                    "In Python, unhashable items in list membership evaluate to False, but in set membership "
                    "they raise TypeError: unhashable type."
                ],
                assumptions=[],
            )
        elif lookup_hashable == "unknown":
            reasons.append(
                f"Lookup candidate expression hashability cannot be verified statically ({lookup_detail}). "
                "In Python, unhashable items in list membership evaluate to False, whereas in set membership "
                "they raise TypeError: unhashable type."
            )
            assumptions.append(
                "Assumes lookup candidate expression evaluates to a hashable type at runtime."
            )
            status = "uncertain"

        # ── 6. Equality & Hashing Consistency Semantics ───────────────────────
        assumptions.append(
            "Assumes elements preserve standard Python hash/equality consistency "
            "(a == b implies hash(a) == hash(b)) without side effects in __eq__."
        )

        # ── 7. Cost-Benefit Heuristic for Small Literals ───────────────────────
        if collection_origin == "literal_local" and collection_def_node is not None:
            elem_count = SafetyChecker.get_literal_list_length(collection_def_node)
            if elem_count is not None and elem_count <= 2:
                reasons.append(
                    f"Collection '{collection_name}' has very few elements ({elem_count}). "
                    "The overhead of set() allocation, hash table sizing, and hashing may exceed "
                    "the cost of linear comparisons unless the loop executes many iterations."
                )
                assumptions.append("Assumes loop iteration count is sufficiently large to offset set() construction.")
                if status == "safe":
                    status = "uncertain"

        is_safe = (status == "safe")
        return SafetyReport(
            is_safe=is_safe,
            status=status,
            reasons=reasons,
            assumptions=assumptions,
        )

    @staticmethod
    def find_aliases(enclosing_scope: ast.AST, collection_name: str) -> Set[str]:
        """
        Finds all variable names in the scope that are assigned the collection,
        creating an alias to the same mutable list object.
        """
        aliases: Set[str] = set()
        for node in ast.walk(enclosing_scope):
            if isinstance(node, ast.Assign):
                # direct alias: alias = collection_name
                if isinstance(node.value, ast.Name) and node.value.id == collection_name:
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id != collection_name:
                            aliases.add(target.id)
                # tuple unpacking: a, alias = x, collection_name
                elif isinstance(node.value, ast.Tuple):
                    for v_idx, v_el in enumerate(node.value.elts):
                        if isinstance(v_el, ast.Name) and v_el.id == collection_name:
                            for target in node.targets:
                                if isinstance(target, ast.Tuple) and v_idx < len(target.elts):
                                    t_el = target.elts[v_idx]
                                    if isinstance(t_el, ast.Name) and t_el.id != collection_name:
                                        aliases.add(t_el.id)
            elif isinstance(node, ast.AnnAssign):
                # annotated alias: alias: list = collection_name
                if (
                    node.value is not None
                    and isinstance(node.value, ast.Name)
                    and node.value.id == collection_name
                ):
                    if isinstance(node.target, ast.Name) and node.target.id != collection_name:
                        aliases.add(node.target.id)
        return aliases

    @staticmethod
    def is_mutated_or_reassigned_in_node(
        root_node: ast.AST, collection_name: str
    ) -> Tuple[bool, str]:
        """
        Inspects an AST subtree for any operation that mutates or
        reassigns the named collection.
        """
        for child in ast.walk(root_node):
            # Target of direct assignment (collection_name = ...)
            if isinstance(child, ast.Assign):
                for target in child.targets:
                    if isinstance(target, ast.Name) and target.id == collection_name:
                        return True, "Reassigned via direct assignment"
                    elif isinstance(target, ast.Subscript):
                        if isinstance(target.value, ast.Name) and target.value.id == collection_name:
                            return True, "Mutated via item assignment (subscript assignment)"

            # Annotated assignment (collection_name: list = ...)
            elif isinstance(child, ast.AnnAssign):
                if isinstance(child.target, ast.Name) and child.target.id == collection_name:
                    return True, "Reassigned via annotated assignment"
                elif isinstance(child.target, ast.Subscript):
                    if isinstance(child.target.value, ast.Name) and child.target.value.id == collection_name:
                        return True, "Mutated via item assignment (subscript assignment)"

            # Augmented assignment (collection_name += ...)
            elif isinstance(child, ast.AugAssign):
                if isinstance(child.target, ast.Name) and child.target.id == collection_name:
                    return True, "Mutated via augmented assignment (+=, -=, etc.)"
                elif isinstance(child.target, ast.Subscript):
                    if isinstance(child.target.value, ast.Name) and child.target.value.id == collection_name:
                        return True, "Mutated via subscript augmented assignment"

            # Delete statement (del collection_name[i] or del collection_name)
            elif isinstance(child, ast.Delete):
                for target in child.targets:
                    if isinstance(target, ast.Name) and target.id == collection_name:
                        return True, "Deleted via del statement"
                    elif isinstance(target, ast.Subscript):
                        if isinstance(target.value, ast.Name) and target.value.id == collection_name:
                            return True, "Mutated via del target[i]"

            # Mutating method calls (collection_name.append(), etc.)
            elif isinstance(child, ast.Call):
                if isinstance(child.func, ast.Attribute):
                    if isinstance(child.func.value, ast.Name) and child.func.value.id == collection_name:
                        if child.func.attr in MUTATING_LIST_METHODS:
                            return True, f"Mutated via in-place method call '.{child.func.attr}()'"

        return False, ""

    @staticmethod
    def is_alias_mutated_in_node(
        root_node: ast.AST, alias_name: str, origin_collection: str
    ) -> Tuple[bool, str]:
        """
        Inspects an AST subtree for operations that mutate an alias to the collection.
        Ignores the statement that initially assigned the alias (alias = origin_collection).
        Flags method mutations, subscript/slice assignments, augmented assignments,
        deletions, or subsequent reassignments.
        """
        for child in ast.walk(root_node):
            if isinstance(child, ast.Assign):
                is_alias_def = (
                    isinstance(child.value, ast.Name) and child.value.id == origin_collection
                )
                for target in child.targets:
                    if isinstance(target, ast.Name) and target.id == alias_name:
                        if not is_alias_def:
                            return True, f"Alias '{alias_name}' was reassigned to another value"
                    elif isinstance(target, ast.Subscript):
                        if isinstance(target.value, ast.Name) and target.value.id == alias_name:
                            return True, f"Mutated via alias item assignment ({alias_name}[...])"

            elif isinstance(child, ast.AnnAssign):
                is_alias_def = (
                    child.value is not None
                    and isinstance(child.value, ast.Name)
                    and child.value.id == origin_collection
                )
                if isinstance(child.target, ast.Name) and child.target.id == alias_name:
                    if not is_alias_def:
                        return True, f"Alias '{alias_name}' was reassigned to another value"
                elif isinstance(child.target, ast.Subscript):
                    if isinstance(child.target.value, ast.Name) and child.target.value.id == alias_name:
                        return True, f"Mutated via alias item assignment ({alias_name}[...])"

            elif isinstance(child, ast.AugAssign):
                if isinstance(child.target, ast.Name) and child.target.id == alias_name:
                    return True, f"Mutated via augmented assignment on alias ({alias_name} += ...)"
                elif isinstance(child.target, ast.Subscript):
                    if isinstance(child.target.value, ast.Name) and child.target.value.id == alias_name:
                        return True, "Mutated via subscript augmented assignment on alias"

            elif isinstance(child, ast.Delete):
                for target in child.targets:
                    if isinstance(target, ast.Name) and target.id == alias_name:
                        return True, f"Alias '{alias_name}' was deleted via del"
                    elif isinstance(target, ast.Subscript):
                        if isinstance(target.value, ast.Name) and target.value.id == alias_name:
                            return True, f"Mutated via del {alias_name}[...]"

            elif isinstance(child, ast.Call):
                if isinstance(child.func, ast.Attribute):
                    if isinstance(child.func.value, ast.Name) and child.func.value.id == alias_name:
                        if child.func.attr in MUTATING_LIST_METHODS:
                            return True, f"Mutated through alias method call '.{child.func.attr}()'"

        return False, ""

    @staticmethod
    def is_passed_to_function(
        root_node: ast.AST, collection_name: str, before_node: Optional[ast.AST] = None
    ) -> Tuple[bool, str]:
        """
        Checks if collection is passed as an argument to any function call inside root_node.
        If before_node is supplied, only calls lexically preceding before_node are checked.
        """
        for child in ast.walk(root_node):
            if before_node is not None and getattr(child, "lineno", 0) >= getattr(before_node, "lineno", 0):
                continue
            if isinstance(child, ast.Call):
                for arg in child.args:
                    if isinstance(arg, ast.Name) and arg.id == collection_name:
                        func_repr = SafetyChecker._get_call_repr(child.func)
                        return True, f"Passed as positional argument to '{func_repr}()'"
                for kw in child.keywords:
                    if isinstance(kw.value, ast.Name) and kw.value.id == collection_name:
                        func_repr = SafetyChecker._get_call_repr(child.func)
                        return True, f"Passed as keyword argument to '{func_repr}()'"
        return False, ""

    @staticmethod
    def _get_call_repr(func_node: ast.AST) -> str:
        if isinstance(func_node, ast.Name):
            return func_node.id
        elif isinstance(func_node, ast.Attribute):
            return func_node.attr
        return "call"

    @staticmethod
    def _check_element_hashability(node: ast.AST) -> Tuple[str, str]:
        """
        Deep recursive hashability validator for arbitrary AST expression trees.
        Correctly catches arbitrarily nested unhashable structures inside tuples:
        e.g. (1, (2, (3, [4]))) is correctly identified as unhashable.
        """
        if isinstance(node, (ast.List, ast.Dict, ast.Set)):
            return "unhashable", f"mutable {type(node).__name__.lower()}"
        elif isinstance(node, ast.Constant):
            return "hashable", "primitive constant"
        elif isinstance(node, ast.Tuple):
            for idx, el in enumerate(node.elts):
                status, detail = SafetyChecker._check_element_hashability(el)
                if status == "unhashable":
                    return "unhashable", f"tuple element at index {idx} contains {detail}"
                elif status == "unknown":
                    return "unknown", f"tuple element at index {idx} contains dynamic {detail}"
            return "hashable", "tuple with all hashable elements"
        return "unknown", f"non-literal expression {type(node).__name__}"

    @staticmethod
    def check_literal_elements_hashability(def_node: ast.AST) -> Tuple[str, str]:
        """
        Statically checks elements in a literal list.
        Recursively inspects tuples to guarantee no nested lists, dicts, or sets exist.
        """
        elements: List[ast.AST] = []
        if isinstance(def_node, ast.Assign) and isinstance(def_node.value, ast.List):
            elements = list(def_node.value.elts)
        elif isinstance(def_node, ast.List):
            elements = list(def_node.elts)
        else:
            return "unknown", "Collection is not a simple literal list"

        for idx, el in enumerate(elements):
            status, detail = SafetyChecker._check_element_hashability(el)
            if status == "unhashable":
                return "unhashable", f"Element at index {idx} is {detail}"
            elif status == "unknown":
                return "unknown", f"Element at index {idx} is {detail}"

        return "hashable", "All literal elements are hashable primitive types"

    @staticmethod
    def check_lookup_candidate_hashability(lookup_expr: ast.AST) -> Tuple[str, str]:
        """Checks if lookup candidate is statically unhashable."""
        status, detail = SafetyChecker._check_element_hashability(lookup_expr)
        if status == "unhashable":
            return "unhashable", f"Lookup expression is {detail}"
        elif status == "hashable":
            return "hashable", "Lookup expression is constant"
        return "unknown", "Lookup expression is a dynamic variable"

    @staticmethod
    def get_literal_list_length(def_node: ast.AST) -> Optional[int]:
        if isinstance(def_node, ast.Assign) and isinstance(def_node.value, ast.List):
            return len(def_node.value.elts)
        elif isinstance(def_node, ast.List):
            return len(def_node.elts)
        return None
