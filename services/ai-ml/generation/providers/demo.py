"""
Demo provider — deterministic AST-based rewriter for PY-MEM-001.

Rewrites list membership tests (``x in my_list``) to set lookups
(``x in my_list_set``) using AST analysis plus exact source-segment
replacement.  Formatting and comments outside the target node are
preserved verbatim.

Hard rules
----------
- Never execute the source being analysed.
- Only rewrites pattern PY-MEM-001.  All other patterns get a graceful
  'not applicable' response.
- Returns origin='demo_template' and provider='demo'.
- If any precondition cannot be established, returns an error explanation
  and no optimized code (empty string sentinel).

Adversarial Safety Invariants
-----------------------------
1. Container type validation & runtime uncertainty:
   - list: ACCEPTED and proven safe when assigned a list literal or list() call.
   - str: REJECTED (converting str to set breaks substring membership semantics).
   - set: REJECTED (set lookup is already O(1); rewrite is redundant).
   - dict: REJECTED (dictionary key lookup is already O(1)).
   - tuple: REJECTED (PY-MEM-001 specifically targets list containers).
   - range: REJECTED (range membership is O(1) arithmetic in Python 3).
   - Conflicting assignments: REJECTED if container is assigned conflicting types
     across code paths.
   - Conditional assignment: REJECTED if container is defined inside an if/try
     construct that does not enclose the loop.
   - Post-loop definition: REJECTED if container assignment occurs after the loop.
   - Cross-scope / disjoint function assignments: REJECTED.

2. Whitelisted helper shadowing:
   - Calls to builtin read-only functions (len, print, etc.) are only safe if the
     name is NOT shadowed by a local function definition, assignment, or import.
   - If a builtin name is shadowed, calls to it inside the loop are rejected.

3. Aliasing and indirect mutations:
   - Direct mutations on container (append, extend, insert, remove, pop,
     clear, sort, reverse, del, subscript-assign, aug-assign, rebind) are detected.
   - Direct local aliases (alias = container) are tracked transitively; mutations
     through aliases are detected and rejected.
   - Passing container to an unknown or shadowed helper function inside any
     enclosing loop is detected and rejected.
   - Mutations anywhere inside ANY enclosing loop are detected.

4. Scope & hoist placement:
   - Set construction is hoisted before the outermost loop where the container
     is invariant and already defined.
   - Global name scanning guarantees the generated set variable name never
     collides with any existing name or argument.

5. Comprehensions & generators:
   - Eager comprehensions (list, set, dict) and immediately consumed generator
     expressions (e.g. list(x for ...)) are accepted.
   - Lazy generator expressions (stored, returned, yielded, or passed to unknown
     functions) are REJECTED to preserve evaluation timing and semantics.

6. Membership semantic caveats:
   - Custom __eq__ and unhashable objects raise TypeError in set().
   - Mutable objects whose attributes mutate after hashing become unfindable
     in sets, but list sequential scans still find them.
   - float('nan') equality vs identity nuances.
   - Insertion order is not preserved by set().
   - Cost model and benchmark validation are required for actual performance decisions.
"""
from __future__ import annotations

import ast
from typing import Optional, Sequence
from uuid import uuid4

from app.schemas.models import CandidateResponse, GenerateRequest
from generation.providers.base import AIProvider

# ---------------------------------------------------------------------------
# Templates (explanation, preconditions, assumptions, risks)
# ---------------------------------------------------------------------------

_EXPLANATION = (
    "Applied PY-MEM-001 rewrite: inserted `{set_var} = set({orig_var})` before "
    "the loop and replaced the membership comparator with the set variable. "
    "Set lookup is O(1) average vs O(n) for a list, which may reduce runtime "
    "when the loop iterates many times and the container is large. "
    "PERFORMANCE NOTE: This provider performs a template rewrite and does NOT "
    "guarantee that the rewritten code is faster. Actual performance decisions "
    "must be made by the GreenCode AI cost model and benchmark pipeline. "
    "CAUTION & SEMANTIC RISKS: "
    "(1) If any element of `{orig_var}` is unhashable (e.g. custom class defining "
    "__eq__ without __hash__), set() will raise TypeError at runtime. "
    "(2) If elements implement custom mutable hashing (hash value changes when attributes "
    "change), set lookup will fail to find elements post-mutation whereas list scans succeed. "
    "(3) NaN values (float('nan')) compare unequal to themselves (NaN != NaN); set lookup "
    "relies on identity fallback which may differ on repeated distinct NaN instances. "
    "(4) Duplicate elements are consolidated in the set; while membership truth is "
    "preserved, iteration order is lost. "
    "(5) If `{orig_var}` is mutated across threads or external unseen callers, the cached "
    "set will become stale."
)

_LITERAL_EXPLANATION = (
    "Applied PY-MEM-001 rewrite: replaced inline list literal `{orig_literal}` "
    "with a set literal in-place. Set literal lookup is O(1) vs O(n) for a list literal. "
    "PERFORMANCE NOTE: This provider performs a template rewrite and does NOT "
    "guarantee that the rewritten code is faster. Actual performance decisions "
    "must be made by the GreenCode AI cost model and benchmark pipeline. "
    "All literal elements were verified as compile-time hashable constants."
)

# ---------------------------------------------------------------------------
# Mutation-method names and safe functions
# ---------------------------------------------------------------------------

_MUTATION_METHODS = frozenset({
    "append", "extend", "insert", "remove", "pop",
    "clear", "sort", "reverse",
})

_SAFE_READONLY_FUNCS = frozenset({
    "len", "print", "enumerate", "isinstance", "issubclass",
    "type", "str", "int", "float", "bool", "repr", "hash",
    "id", "format", "ascii",
})

_IMMEDIATE_CONSUMERS = frozenset({
    "list", "tuple", "set", "frozenset", "sum", "min", "max",
    "any", "all", "sorted", "enumerate", "dict",
})

# ---------------------------------------------------------------------------
# AST helpers
# ---------------------------------------------------------------------------

def _names_in_source(source: str) -> set[str]:
    """
    Return all identifiers in *source* (best-effort, no crash).
    Includes both ``ast.Name`` nodes (usages) and ``ast.arg`` nodes
    (function parameters), so that parameter names are treated as
    already-taken when choosing a non-clashing set variable name.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
    return names


def _pick_set_var(base: str, existing_names: set[str]) -> str:
    """Return ``base_set`` (or ``base_set_1``, ``base_set_2`` ...) not in *existing_names*."""
    candidate = f"{base}_set"
    if candidate not in existing_names:
        return candidate
    i = 1
    while True:
        candidate = f"{base}_set_{i}"
        if candidate not in existing_names:
            return candidate
        i += 1


def _all_literal_elements_hashable(node: ast.List) -> bool:
    """
    Return True only if every element is a compile-time constant that is
    hashable (int, float, bool, str, bytes, NoneType).

    Reject:
    - Empty list literals ({} in Python denotes a dict, not a set)
    - Nested lists, dicts, sets
    - Variables or non-constant expressions
    """
    if not node.elts:
        return False

    for elt in node.elts:
        if isinstance(elt, ast.Constant):
            if isinstance(elt.value, (list, dict, set)):
                return False
        elif isinstance(elt, ast.UnaryOp) and isinstance(elt.op, (ast.USub, ast.UAdd)):
            if not isinstance(elt.operand, ast.Constant):
                return False
            if isinstance(elt.operand.value, (list, dict, set)):
                return False
        elif isinstance(elt, ast.Tuple):
            # Tuples of hashable constants are hashable
            for sub in elt.elts:
                if not isinstance(sub, ast.Constant) or isinstance(sub.value, (list, dict, set)):
                    return False
        else:
            return False
    return True


def _node_source(source: str, node: ast.AST) -> str:
    """Extract the exact source text of *node* using line/col info."""
    lines = source.splitlines(keepends=True)
    start_line = node.lineno - 1          # type: ignore[attr-defined]
    start_col = node.col_offset           # type: ignore[attr-defined]
    end_line = node.end_lineno - 1        # type: ignore[attr-defined]
    end_col = node.end_col_offset         # type: ignore[attr-defined]

    if start_line == end_line:
        segment: str = lines[start_line][start_col:end_col]
        return segment

    chunks = [lines[start_line][start_col:]]
    for ln in range(start_line + 1, end_line):
        chunks.append(lines[ln])
    chunks.append(lines[end_line][:end_col])
    return "".join(chunks)


def _replace_span(source: str, node: ast.AST, replacement: str) -> str:
    """
    Replace the exact character span of *node* in *source* with *replacement*.
    Uses line/col offsets from the AST node.
    """
    lines = source.splitlines(keepends=True)
    start_line = node.lineno - 1        # type: ignore[attr-defined]
    start_col = node.col_offset         # type: ignore[attr-defined]
    end_line = node.end_lineno - 1      # type: ignore[attr-defined]
    end_col = node.end_col_offset       # type: ignore[attr-defined]

    char_start = sum(len(ln) for ln in lines[:start_line]) + start_col
    char_end = sum(len(ln) for ln in lines[:end_line]) + end_col
    return source[:char_start] + replacement + source[char_end:]


def _indentation(line: str) -> str:
    """Return the leading whitespace of *line*."""
    return line[: len(line) - len(line.lstrip())]


# ---------------------------------------------------------------------------
# Parent-map and Scope builders
# ---------------------------------------------------------------------------

def _build_parent_map(tree: ast.AST) -> dict[int, ast.AST]:
    parent_map: dict[int, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent_map[id(child)] = node
    return parent_map


def _find_all_enclosing_loops(
    parent_map: dict[int, ast.AST], target: ast.AST
) -> list[ast.AST]:
    """
    Return all enclosing loop/comprehension nodes ordered from innermost
    to outermost.
    """
    loop_types = (ast.For, ast.AsyncFor, ast.While,
                  ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    loops: list[ast.AST] = []
    cur: Optional[ast.AST] = target
    while cur is not None:
        p = parent_map.get(id(cur))
        if p is None:
            break
        if isinstance(p, loop_types):
            loops.append(p)
        cur = p
    return loops


def _enclosing_statement(
    node: ast.AST, parent_map: dict[int, ast.AST]
) -> Optional[ast.stmt]:
    """Walk up parent_map until we hit a statement node."""
    cur: Optional[ast.AST] = node
    while cur is not None:
        p = parent_map.get(id(cur))
        if p is None:
            break
        if isinstance(p, ast.stmt):
            return p
        cur = p
    return None


def _find_aliases_in_tree(tree: ast.AST, base_name: str) -> set[str]:
    """
    Find all local variables that alias base_name via direct assignment:
      alias = base_name
      alias2 = alias
    """
    aliases = {base_name}
    changed = True
    while changed:
        changed = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                if isinstance(node.value, ast.Name) and node.value.id in aliases:
                    for t in node.targets:
                        if isinstance(t, ast.Name) and t.id not in aliases:
                            aliases.add(t.id)
                            changed = True
    return aliases


def _is_shadowed_name(name: str, tree: ast.AST) -> bool:
    """Check if *name* is redefined/shadowed in *tree*."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name == name:
                return True
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return True
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == name:
                return True
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if (alias.asname and alias.asname == name) or (not alias.asname and alias.name == name):
                    return True
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if (alias.asname and alias.asname == name) or (not alias.asname and alias.name == name):
                    return True
    return False


def _is_parameter_in_scope(name: str, target: ast.AST, parent_map: dict[int, ast.AST]) -> bool:
    """Check if *name* is a parameter of any function enclosing *target*."""
    cur: Optional[ast.AST] = target
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
            all_args = cur.args.posonlyargs + cur.args.args + cur.args.kwonlyargs
            if any(a.arg == name for a in all_args):
                return True
            if cur.args.vararg and cur.args.vararg.arg == name:
                return True
            if cur.args.kwarg and cur.args.kwarg.arg == name:
                return True
        cur = parent_map.get(id(cur))
    return False


def _find_container_def_lineno(tree: ast.AST, name: str) -> int:
    """Return the last line number where *name* is assigned, or 0 if it is a parameter/global."""
    def_lines: list[int] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    def_lines.append(node.lineno)
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == name:
                def_lines.append(node.lineno)
    return max(def_lines) if def_lines else 0


def _is_conditionally_assigned(
    assign_node: ast.AST,
    target_node: ast.AST,
    parent_map: dict[int, ast.AST]
) -> bool:
    """
    Check if assign_node is inside a conditional construct (ast.If, ast.Try, ast.ExceptHandler)
    that does NOT also enclose target_node.
    """
    cond_types = (ast.If, ast.Try, ast.ExceptHandler)
    cur: Optional[ast.AST] = assign_node
    while cur is not None:
        p = parent_map.get(id(cur))
        if p is None:
            break
        if isinstance(p, cond_types):
            t_cur: Optional[ast.AST] = target_node
            encloses_target = False
            while t_cur is not None:
                if t_cur is p:
                    encloses_target = True
                    break
                t_cur = parent_map.get(id(t_cur))
            if not encloses_target:
                return True
        cur = p
    return False


def _is_cross_scope_assignment(
    assign_node: ast.AST,
    target_node: ast.AST,
    parent_map: dict[int, ast.AST]
) -> bool:
    """Check if assign_node is in an inner or disjoint function scope than target_node."""
    def get_enclosing_fn(n: ast.AST) -> Optional[ast.AST]:
        cur: Optional[ast.AST] = n
        while cur is not None:
            p = parent_map.get(id(cur))
            if p is None:
                break
            if isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return p
            cur = p
        return None

    fn_assign = get_enclosing_fn(assign_node)
    fn_target = get_enclosing_fn(target_node)
    if fn_assign is not None and fn_assign is not fn_target:
        cur: Optional[ast.AST] = fn_target
        while cur is not None:
            if cur is fn_assign:
                return False
            cur = parent_map.get(id(cur))
        return True
    return False


def _find_optimal_insert_lineno(
    parent_map: dict[int, ast.AST],
    target: ast.AST,
    container_name: str,
    tree: ast.AST,
) -> int:
    """
    Determine the optimal line to insert ``set_var = set(container)``.

    Hoisting rule:
    - If the container was defined before an outer loop, hoist before the
      outermost loop where it is already defined and invariant.
    - If it is a comprehension, insert before the enclosing statement.
    """
    enclosing_loops = _find_all_enclosing_loops(parent_map, target)
    def_lineno = _find_container_def_lineno(tree, container_name)

    if not enclosing_loops:
        stmt = _enclosing_statement(target, parent_map)
        return int(stmt.lineno) if stmt is not None and hasattr(stmt, "lineno") else 1

    # Check if inside a comprehension / generator
    for loop_node in enclosing_loops:
        if isinstance(loop_node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            stmt = _enclosing_statement(loop_node, parent_map)
            if stmt is not None and hasattr(stmt, "lineno"):
                return int(stmt.lineno)

    # Find the outermost loop whose lineno is greater than def_lineno
    outer_to_inner = list(reversed(enclosing_loops))
    for loop_node in outer_to_inner:
        if hasattr(loop_node, "lineno") and loop_node.lineno > def_lineno:
            return int(loop_node.lineno)

    # Default to innermost loop
    innermost = enclosing_loops[0]
    return int(innermost.lineno) if hasattr(innermost, "lineno") else 1


# ---------------------------------------------------------------------------
# Container type inference
# ---------------------------------------------------------------------------

def _collect_container_assignments(
    name: str, tree: ast.AST
) -> list[tuple[ast.AST, Optional[str]]]:
    """Find all assignment nodes to *name* and their inferred container types."""
    results: list[tuple[ast.AST, Optional[str]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    results.append((node, _type_of_expr(node.value)))
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == name and node.value:
                results.append((node, _type_of_expr(node.value)))
    return results


def _infer_container_type(name: str, tree: ast.AST) -> Optional[str]:
    """
    Infer the container type of *name* from assignments or argument annotations.

    Returns: 'list', 'dict', 'set', 'tuple', 'str', 'range', or None.
    """
    for node in ast.walk(tree):
        # 1. Parameter annotation: def fn(x, container: set):
        if isinstance(node, ast.arg) and node.arg == name and node.annotation:
            ann = node.annotation
            ann_id = ""
            if isinstance(ann, ast.Name):
                ann_id = ann.id
            elif isinstance(ann, ast.Subscript) and isinstance(ann.value, ast.Name):
                ann_id = ann.value.id

            if ann_id in ("set", "Set", "frozenset"):
                return "set"
            if ann_id in ("dict", "Dict", "Mapping"):
                return "dict"
            if ann_id in ("tuple", "Tuple"):
                return "tuple"
            if ann_id in ("str", "bytes"):
                return "str"
            if ann_id in ("list", "List", "Sequence"):
                return "list"

    assignments = _collect_container_assignments(name, tree)
    inferred_types = [t for _, t in assignments if t is not None]
    if inferred_types:
        return inferred_types[-1]

    return None


def _type_of_expr(val: ast.expr) -> Optional[str]:
    """Inspect an assigned expression to determine its concrete container type."""
    if isinstance(val, ast.List):
        return "list"
    if isinstance(val, ast.Dict):
        return "dict"
    if isinstance(val, ast.Set):
        return "set"
    if isinstance(val, ast.Tuple):
        return "tuple"
    if isinstance(val, (ast.JoinedStr,)):
        return "str"
    if isinstance(val, ast.Constant):
        if isinstance(val.value, (str, bytes)):
            return "str"
    if isinstance(val, ast.Call):
        if isinstance(val.func, ast.Name):
            fid = val.func.id
            if fid in ("list",):
                return "list"
            if fid in ("dict",):
                return "dict"
            if fid in ("set", "frozenset"):
                return "set"
            if fid in ("tuple",):
                return "tuple"
            if fid in ("str", "bytes"):
                return "str"
            if fid in ("range",):
                return "range"
    return None


# ---------------------------------------------------------------------------
# Mutation detector
# ---------------------------------------------------------------------------

def _check_mutations_and_calls(
    loops: Sequence[ast.AST],
    names: set[str],
    tree: ast.AST,
) -> Optional[str]:
    """
    Check if any of *names* is directly mutated, or passed to an unknown
    function call inside any of the *loops*.

    Returns an error message if unsafe, or None if safe.
    """
    for loop in loops:
        for node in ast.walk(loop):
            # Method call: name.append(...), etc.
            if isinstance(node, ast.Call):
                func = node.func
                if (
                    isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and func.value.id in names
                    and func.attr in _MUTATION_METHODS
                ):
                    return (
                        f"Container (or alias) is mutated via .{func.attr}() "
                        "inside an enclosing loop. Conversion to set is unsafe."
                    )

                # Passing container to unknown or shadowed helper function: helper(container)
                for arg in node.args:
                    if isinstance(arg, ast.Name) and arg.id in names:
                        func_name = ""
                        if isinstance(node.func, ast.Name):
                            func_name = node.func.id
                        elif isinstance(node.func, ast.Attribute):
                            func_name = node.func.attr

                        if func_name:
                            if func_name not in _SAFE_READONLY_FUNCS:
                                return (
                                    f"Container '{arg.id}' is passed to function '{func_name}' "
                                    "inside the loop, which may mutate it via reference. "
                                    "Rewrite rejected for safety."
                                )
                            if _is_shadowed_name(func_name, tree):
                                return (
                                    f"Container '{arg.id}' is passed to function '{func_name}', "
                                    "which shadows a Python builtin and may mutate the container. "
                                    "Rewrite rejected for safety."
                                )

            # del name or del name[...]
            if isinstance(node, ast.Delete):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id in names:
                        return "Container is mutated via 'del' inside the loop."
                    if (
                        isinstance(target, ast.Subscript)
                        and isinstance(target.value, ast.Name)
                        and target.value.id in names
                    ):
                        return "Container element is mutated via del inside the loop."

            # name[...] = ...  or  name = ...
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Subscript):
                        if (
                            isinstance(target.value, ast.Name)
                            and target.value.id in names
                        ):
                            return "Container is mutated via subscript assignment inside the loop."
                    if isinstance(target, ast.Name) and target.id in names:
                        return f"Container variable '{target.id}' is mutated (rebound) inside the loop."

            # name += ...
            if isinstance(node, ast.AugAssign):
                if isinstance(node.target, ast.Name) and node.target.id in names:
                    return f"Container variable '{node.target.id}' is mutated via augmented assignment inside the loop."

    return None


def _is_mutated_in_loop(loop: ast.AST, name: str) -> bool:
    """Helper preserving previous test signature for single-loop single-name checks."""
    err = _check_mutations_and_calls([loop], {name}, loop)
    return err is not None


# ---------------------------------------------------------------------------
# Internal rewrite error
# ---------------------------------------------------------------------------

class _RewriteError(Exception):
    """A precondition failed — carry a human-readable reason."""


# ---------------------------------------------------------------------------
# Core rewriter
# ---------------------------------------------------------------------------

def _detect_and_rewrite(source: str, pattern: str) -> tuple[str, str]:
    """
    Parse *source*, locate a PY-MEM-001 opportunity, and return
    (optimized_source, explanation).

    Raises
    ------
    SyntaxError    if *source* does not parse.
    _RewriteError  if no actionable opportunity is found or a precondition fails.
    """
    if pattern != "PY-MEM-001":
        raise _RewriteError(
            f"Pattern '{pattern}' is not handled by the demo provider "
            "(only PY-MEM-001 is supported)."
        )

    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    existing_names = _names_in_source(source)
    parent_map = _build_parent_map(tree)

    # Collect all Compare nodes with In/NotIn comparators
    candidates: list[tuple[ast.Compare, ast.expr, Optional[str]]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        for op, comp in zip(node.ops, node.comparators):
            if not isinstance(op, (ast.In, ast.NotIn)):
                continue
            if isinstance(comp, ast.Name):
                candidates.append((node, comp, comp.id))
            elif isinstance(comp, ast.List):
                candidates.append((node, comp, None))

    if not candidates:
        raise _RewriteError(
            "No 'x in <container>' or 'x in [...]' membership test found in source."
        )

    rejection_reasons: list[str] = []

    for _cmp_node, container_expr, container_name in candidates:

        # ---- Case A: inline list literal ----
        if container_name is None:
            assert isinstance(container_expr, ast.List)
            if not container_expr.elts:
                rejection_reasons.append(
                    "Empty list literal '[]' has no set literal representation in Python "
                    "('{}' denotes a dict) and membership is always False; rewrite rejected."
                )
                continue

            if not _all_literal_elements_hashable(container_expr):
                rejection_reasons.append(
                    "Inline list literal contains unhashable or non-constant elements."
                )
                continue

            orig_literal = _node_source(source, container_expr)
            stripped = orig_literal.strip()
            if not (stripped.startswith("[") and stripped.endswith("]")):
                rejection_reasons.append("Could not extract list literal span.")
                continue

            new_literal = "{" + stripped[1:-1] + "}"
            optimized = _replace_span(source, container_expr, new_literal)
            try:
                ast.parse(optimized)
            except SyntaxError as exc:
                raise _RewriteError(
                    f"Rewritten source failed to parse: {exc}"
                ) from exc
            explanation = _LITERAL_EXPLANATION.format(orig_literal=orig_literal)
            return optimized, explanation

        # ---- Case B: named container variable ----

        # 1. Container type validation & ambiguity check
        assignments = _collect_container_assignments(container_name, tree)
        assigned_types = {t for _, t in assignments if t is not None}
        if len(assigned_types) > 1:
            raise _RewriteError(
                f"Container '{container_name}' has conflicting type assignments across paths "
                f"({sorted(assigned_types)}). Type certainty cannot be established."
            )

        inferred_type = _infer_container_type(container_name, tree)

        if inferred_type == "str":
            raise _RewriteError(
                f"Container '{container_name}' is statically inferred to be a "
                "str. Converting str to set breaks substring membership semantics "
                "(e.g. 'sub' in 'substring' is True, but 'sub' in set('substring') is False). "
                "Rewrite rejected."
            )

        if inferred_type == "set":
            raise _RewriteError(
                f"Container '{container_name}' is statically inferred to be a "
                "set. Set membership lookup is already O(1); rewrite is redundant."
            )

        if inferred_type == "dict":
            raise _RewriteError(
                f"Container '{container_name}' is statically inferred to be a "
                "dict. Dictionary key membership is already O(1); rewrite is redundant."
            )

        if inferred_type == "tuple":
            raise _RewriteError(
                f"Container '{container_name}' is statically inferred to be a "
                "tuple. PY-MEM-001 specifically targets list-to-set conversion. "
                "Rewrite rejected."
            )

        if inferred_type == "range":
            raise _RewriteError(
                f"Container '{container_name}' is statically inferred to be a "
                "range. In Python 3, range membership is already O(1) arithmetic. "
                "Rewrite rejected."
            )

        # Check conditional & cross-scope assignments
        for assign_node, _ in assignments:
            if _is_conditionally_assigned(assign_node, container_expr, parent_map):
                raise _RewriteError(
                    f"Container '{container_name}' is assigned conditionally inside an if/try "
                    "block that does not enclose the loop. Hoisting set construction is unsafe."
                )
            if _is_cross_scope_assignment(assign_node, container_expr, parent_map):
                raise _RewriteError(
                    f"Container '{container_name}' is assigned in a different scope than the "
                    "query loop. Cross-scope set hoisting is unsafe."
                )

        # 2. Check enclosing loops and generator laziness
        enclosing_loops = _find_all_enclosing_loops(parent_map, container_expr)

        for loop_node in enclosing_loops:
            if isinstance(loop_node, ast.GeneratorExp):
                parent = parent_map.get(id(loop_node))
                is_immediate_consumer = False
                if isinstance(parent, ast.Call) and isinstance(parent.func, ast.Name):
                    if (
                        parent.func.id in _IMMEDIATE_CONSUMERS
                        and not _is_shadowed_name(parent.func.id, tree)
                    ):
                        is_immediate_consumer = True
                if not is_immediate_consumer:
                    raise _RewriteError(
                        "Container is inside a lazy generator expression. Hoisting set "
                        "construction outside changes evaluation timing from lazy to eager, "
                        "which is unsafe if the container is modified before consumption. "
                        "Rewrite rejected."
                    )

        # 3. Check aliasing and mutations across ALL enclosing loops
        aliases = _find_aliases_in_tree(tree, container_name)
        mutation_err = _check_mutations_and_calls(enclosing_loops, aliases, tree)
        if mutation_err is not None:
            raise _RewriteError(mutation_err)

        # 4. Check post-loop definition error
        is_param = _is_parameter_in_scope(container_name, container_expr, parent_map)
        def_lineno = 0 if is_param else _find_container_def_lineno(tree, container_name)
        innermost_loop = enclosing_loops[0] if enclosing_loops else None
        loop_lineno = innermost_loop.lineno if innermost_loop and hasattr(innermost_loop, "lineno") else 0
        if not is_param and def_lineno > 0 and loop_lineno > 0 and def_lineno > loop_lineno:
            raise _RewriteError(
                f"Container '{container_name}' is defined at line {def_lineno}, "
                f"which is after the loop at line {loop_lineno}. Cannot hoist set construction."
            )

        # 5. Optimal hoist insertion line
        set_var = _pick_set_var(container_name, existing_names)
        existing_names.add(set_var)

        insert_lineno = _find_optimal_insert_lineno(
            parent_map, container_expr, container_name, tree
        )

        if def_lineno > 0 and def_lineno > insert_lineno:
            raise _RewriteError(
                f"Container '{container_name}' is defined at line {def_lineno}, "
                f"which is after the target hoist insertion line {insert_lineno}. "
                "Cannot hoist set construction before definition."
            )

        insert_line_text = lines[insert_lineno - 1]
        indent = _indentation(insert_line_text)
        set_assignment = f"{indent}{set_var} = set({container_name})\n"

        # Replace container span
        optimized = _replace_span(source, container_expr, set_var)

        # Insert set assignment
        optimized_lines = optimized.splitlines(keepends=True)
        optimized_lines.insert(insert_lineno - 1, set_assignment)
        optimized = "".join(optimized_lines)

        try:
            ast.parse(optimized)
        except SyntaxError as exc:
            raise _RewriteError(
                f"Rewritten source failed to parse: {exc}"
            ) from exc

        explanation = _EXPLANATION.format(
            orig_var=container_name, set_var=set_var
        )
        return optimized, explanation

    if rejection_reasons:
        reasons_str = "; ".join(rejection_reasons)
        raise _RewriteError(
            f"No actionable PY-MEM-001 pattern found. Rejection reasons: {reasons_str}"
        )
    raise _RewriteError(
        "No actionable PY-MEM-001 pattern found: all candidates were "
        "rejected (elements unhashable, container mutated in loop, or "
        "container type incompatible)."
    )


# ---------------------------------------------------------------------------
# DemoProvider
# ---------------------------------------------------------------------------

class DemoProvider(AIProvider):
    """
    Deterministic demo provider — no external calls, no API key required.

    For pattern PY-MEM-001: performs an AST-based list->set membership rewrite.
    For all other patterns: returns a graceful 'not applicable' response.

    Performance note: this provider does NOT claim a speedup.  Whether the
    transformation is actually faster depends on the cost model and the
    benchmark pipeline.
    """

    PROVIDER_NAME = "demo"

    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        source = request.original_code

        try:
            optimized, explanation = _detect_and_rewrite(source, request.pattern)
        except SyntaxError as exc:
            return CandidateResponse(
                service_version="0.1.0",
                candidate_id=str(uuid4()),
                opportunity_id=request.opportunity_id,
                optimized_code="",
                explanation=(
                    f"[Demo] Source code has a syntax error and cannot be "
                    f"analysed: {exc}. No rewrite performed."
                ),
                origin="demo_template",
                provider=self.PROVIDER_NAME,
                label="Demo Candidate — Precondition Failed",
                value_kind="unavailable",
            )
        except _RewriteError as exc:
            return CandidateResponse(
                service_version="0.1.0",
                candidate_id=str(uuid4()),
                opportunity_id=request.opportunity_id,
                optimized_code="",
                explanation=(
                    f"[Demo] Precondition not met — rewrite aborted. "
                    f"Reason: {exc}"
                ),
                origin="demo_template",
                provider=self.PROVIDER_NAME,
                label="Demo Candidate — Precondition Failed",
                value_kind="unavailable",
            )

        return CandidateResponse(
            service_version="0.1.0",
            candidate_id=str(uuid4()),
            opportunity_id=request.opportunity_id,
            optimized_code=optimized,
            explanation=explanation,
            origin="demo_template",
            provider=self.PROVIDER_NAME,
            label="Demo Candidate",
            value_kind="unavailable",
        )
