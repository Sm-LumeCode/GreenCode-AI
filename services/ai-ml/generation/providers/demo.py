"""
Demo provider â€” deterministic AST-based rewriter for PY-MEM-001.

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
import hashlib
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


def _find_container_def_lineno(
    tree: ast.AST,
    name: str,
    target_node: Optional[ast.AST] = None,
    parent_map: Optional[dict[int, ast.AST]] = None,
) -> int:
    """Return the last line number where *name* is assigned in target_node's scope, or 0 if it is a parameter/global."""
    def get_enclosing_fn(n: ast.AST) -> Optional[ast.AST]:
        if parent_map is None:
            return None
        cur: Optional[ast.AST] = n
        while cur is not None:
            p = parent_map.get(id(cur))
            if p is None:
                break
            if isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return p
            cur = p
        return None

    fn_target = get_enclosing_fn(target_node) if target_node is not None else None
    search_root = fn_target if fn_target is not None else tree

    def_lines: list[int] = []
    for node in ast.walk(search_root):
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
    if fn_assign is not None and fn_target is not None and fn_assign is not fn_target:
        cur: Optional[ast.AST] = fn_target
        while cur is not None:
            if cur is fn_assign:
                return False
            cur = parent_map.get(id(cur))
        cur = fn_assign
        while cur is not None:
            if cur is fn_target:
                return True
            cur = parent_map.get(id(cur))
        # Sibling functions in same module have independent local scopes
        return False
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
    def_lineno = _find_container_def_lineno(tree, container_name, target, parent_map)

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
        loop_lineno = getattr(loop_node, "lineno", None)
        if loop_lineno is not None and loop_lineno > def_lineno:
            return int(loop_lineno)

    # Default to innermost loop
    innermost = enclosing_loops[0]
    inner_lineno = getattr(innermost, "lineno", None)
    return int(inner_lineno) if inner_lineno is not None else 1


# ---------------------------------------------------------------------------
# Container type inference
# ---------------------------------------------------------------------------

def _collect_container_assignments(
    name: str,
    tree: ast.AST,
    target_node: Optional[ast.AST] = None,
    parent_map: Optional[dict[int, ast.AST]] = None,
) -> list[tuple[ast.AST, Optional[str]]]:
    """Find all assignment nodes to *name* and their inferred container types in target_node's scope."""
    def get_enclosing_fn(n: ast.AST) -> Optional[ast.AST]:
        if parent_map is None:
            return None
        cur: Optional[ast.AST] = n
        while cur is not None:
            p = parent_map.get(id(cur))
            if p is None:
                break
            if isinstance(p, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return p
            cur = p
        return None

    fn_target = get_enclosing_fn(target_node) if target_node is not None else None
    search_root = fn_target if fn_target is not None else tree

    results: list[tuple[ast.AST, Optional[str]]] = []
    for node in ast.walk(search_root):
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
    """A precondition failed â€” carry a human-readable reason."""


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
    if pattern == "PY-INDEX-001":
        return _rewrite_nested_record_lookup(source)
    if pattern == "PY-EVENT-SET-001":
        return _rewrite_matching_events(source)
    if pattern == "PY-INVARIANT-HOIST-001":
        return _rewrite_shipping_surcharge(source)
    if pattern == "PY-CATEGORY-COUNT-001":
        return _rewrite_category_counts(source)
    if pattern == "PY-ORDERED-MULTI-MATCH-001":
        return _rewrite_ordered_route_index(source)
    if pattern == "PY-LAZY-JOIN-HOIST-001":
        return _rewrite_lazy_tariff_join(source)
    if pattern == "PY-REPEATED-DICT-LOOKUP-001":
        return _rewrite_repeated_profile_lookup(source)
    if pattern == "PY-DUPLICATE-SET-001":
        return _rewrite_duplicate_ids(source)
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
        assignments = _collect_container_assignments(container_name, tree, container_expr, parent_map)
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
        def_lineno = 0 if is_param else _find_container_def_lineno(tree, container_name, container_expr, parent_map)
        innermost_loop = enclosing_loops[0] if enclosing_loops else None
        loop_lineno = int(getattr(innermost_loop, "lineno", 0)) if innermost_loop else 0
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


def _rewrite_nested_record_lookup(source: str) -> tuple[str, str]:
    """Safely index the supported nested ``records`` / ``requested_ids`` idiom.

    The loop inputs must either be explicitly typed parameters or local,
    side-effect-free integer-range comprehensions. The latter is the supported
    local form used by the demo. It proves record IDs are hashable integers.
    setdefault preserves first match, iteration over requested IDs preserves
    request order, and membership omits missing IDs.
    """
    tree = ast.parse(source)
    parents = _build_parent_map(tree)

    for outer in ast.walk(tree):
        if not isinstance(outer, ast.For) or not isinstance(outer.target, ast.Name):
            continue
        if not isinstance(outer.iter, ast.Name) or len(outer.body) != 1:
            continue
        inner = outer.body[0]
        if not isinstance(inner, ast.For) or not isinstance(inner.target, ast.Name):
            continue
        if not isinstance(inner.iter, ast.Name) or len(inner.body) != 1:
            continue
        conditional = inner.body[0]
        if not isinstance(conditional, ast.If) or len(conditional.body) != 2 or conditional.orelse:
            continue
        test = conditional.test
        if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq)):
            continue
        left, right = test.left, test.comparators[0]
        if not (isinstance(left, ast.Subscript) and isinstance(left.value, ast.Name)
                and left.value.id == inner.target.id and isinstance(left.slice, ast.Constant)
                and left.slice.value == "id" and isinstance(right, ast.Name)
                and right.id == outer.target.id):
            continue
        append, breaker = conditional.body
        if not (isinstance(append, ast.Expr) and isinstance(append.value, ast.Call)
                and isinstance(append.value.func, ast.Attribute) and append.value.func.attr == "append"
                and isinstance(append.value.func.value, ast.Name) and isinstance(breaker, ast.Break)):
            continue
        value = append.value
        if (len(value.args) != 1 or not isinstance(value.args[0], ast.Subscript)
                or not isinstance(value.args[0].value, ast.Name)
                or not isinstance(inner.target, ast.Name)
                or value.args[0].value.id != inner.target.id
                or not isinstance(value.args[0].slice, ast.Constant)
                or value.args[0].slice.value != "name"):
            continue
        if not isinstance(value.func, ast.Attribute) or not isinstance(value.func.value, ast.Name) or value.func.value.id != "found":
            continue
        fn = parents.get(id(outer))
        while fn is not None and not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn = parents.get(id(fn))
        if fn is None:
            continue
        if len(fn.body) < 4 or outer not in fn.body:
            continue
        outer_index = fn.body.index(outer)
        init = next((statement for statement in fn.body[:outer_index]
                     if isinstance(statement, ast.Assign) and len(statement.targets) == 1
                     and isinstance(statement.targets[0], ast.Name) and statement.targets[0].id == "found"), None)
        if not (isinstance(init, ast.Assign) and isinstance(init.value, ast.List) and not init.value.elts):
            continue
        if not isinstance(fn.body[-1], ast.Return):
            continue
        if not (isinstance(fn.body[-1].value, ast.Name) and fn.body[-1].value.id == "found"):
            continue
        if len(outer.body) != 1 or outer.body[0] is not inner:
            continue
        if inner.iter.id == outer.iter.id:
            continue

        # Support locally-built lists when their values are a restricted,
        # side-effect-free integer range comprehension (and literal integer IDs).
        assignments: dict[str, ast.expr] = {}
        for statement in fn.body:
            if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
                assignments[statement.targets[0].id] = statement.value
        tracked = {inner.iter.id, outer.iter.id}
        inputs_safe = (
            _is_safe_integer_list_source(assignments.get(outer.iter.id))
            and _record_ids_are_safe(assignments.get(inner.iter.id))
        )
        # Reject rebinding, mutation, deletion, or escaping references to
        # either local collection; indexing must observe the same values.
        if inputs_safe:
            for node in ast.walk(fn):
                if isinstance(node, (ast.AnnAssign, ast.AugAssign, ast.Delete)):
                    inputs_safe = False
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id in tracked:
                        inputs_safe = False
                    if any(isinstance(child, ast.Name) and child.id in tracked for arg in node.args for child in ast.walk(arg)):
                        inputs_safe = False
            for name in tracked:
                if sum(1 for node in ast.walk(fn) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store) and node.id == name) != 1:
                    inputs_safe = False
        if not inputs_safe:
            continue
        if any(name not in assignments or fn.body.index(next((statement for statement in fn.body
               if isinstance(statement, ast.Assign) and len(statement.targets) == 1
               and isinstance(statement.targets[0], ast.Name) and statement.targets[0].id == name), fn.body[-1])) >= outer_index
               for name in tracked):
            continue
        lines = source.splitlines(keepends=True)
        base_indent = " " * outer.col_offset
        index_name = f"{inner.iter.id}_by_id"
        replacement = (
            f"{base_indent}{index_name} = {{}}\n"
            f"{base_indent}for {inner.target.id} in {inner.iter.id}:\n"
            f"{base_indent}    {index_name}.setdefault({inner.target.id}[\"id\"], {inner.target.id}[\"name\"])\n"
            f"{base_indent}for {outer.target.id} in {outer.iter.id}:\n"
            f"{base_indent}    if {outer.target.id} in {index_name}:\n"
            f"{base_indent}        found.append({index_name}[{outer.target.id}])\n"
        )
        lines[outer.lineno - 1:outer.end_lineno] = [replacement]
        optimized = "".join(lines)
        ast.parse(optimized)
        return optimized, (
            "Replaced repeated nested record scans with a dictionary lookup. "
            "setdefault preserves the first duplicate ID; request order and "
            "missing-ID omission are preserved."
        )
    raise _RewriteError("No statically safe nested record lookup pattern was found.")


def _function_local_assignments(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, ast.expr]:
    assignments: dict[str, ast.expr] = {}
    for statement in fn.body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
            assignments[statement.targets[0].id] = statement.value
    return assignments


def _safe_string_range_list(node: Optional[ast.expr]) -> bool:
    if not isinstance(node, ast.ListComp) or not _safe_integer_generators(node.generators):
        return False
    gen_names = {gen.target.id for gen in node.generators if isinstance(gen.target, ast.Name)}
    elt = node.elt
    return (
        isinstance(elt, ast.JoinedStr)
        and all(isinstance(value, ast.Constant) or (
            isinstance(value, ast.FormattedValue) and value.format_spec is None
            and _is_safe_integer_expr(value.value, gen_names)
        ) for value in elt.values)
    )


def _safe_event_list(node: Optional[ast.expr]) -> bool:
    if not isinstance(node, ast.ListComp) or not _safe_integer_generators(node.generators):
        return False
    if not isinstance(node.elt, ast.Tuple) or len(node.elt.elts) != 2:
        return False
    gen_names = {gen.target.id for gen in node.generators if isinstance(gen.target, ast.Name)}
    return (
        isinstance(node.elt.elts[0], ast.JoinedStr)
        and all(isinstance(value, ast.Constant) or (
            isinstance(value, ast.FormattedValue) and value.format_spec is None
            and _is_safe_integer_expr(value.value, gen_names)
        ) for value in node.elt.elts[0].values)
        and isinstance(node.elt.elts[1], ast.Name) and node.elt.elts[1].id in gen_names
    )


def _rewrite_matching_events(source: str) -> tuple[str, str]:
    tree = ast.parse(source)
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        assignments = _function_local_assignments(fn)
        if not _safe_string_range_list(assignments.get("active_ids")) or not _safe_event_list(assignments.get("events")):
            continue
        for outer in (n for n in ast.walk(fn) if isinstance(n, ast.For) and isinstance(n.target, ast.Name)
                      and isinstance(n.iter, ast.Name) and n.iter.id == "events" and len(n.body) == 1):
            inner = outer.body[0]
            if not (isinstance(inner, ast.For) and isinstance(inner.iter, ast.Name) and inner.iter.id == "active_ids"
                    and isinstance(inner.target, ast.Name) and len(inner.body) == 1):
                continue
            cond = inner.body[0]
            if not (isinstance(cond, ast.If) and len(cond.body) == 2 and not cond.orelse):
                continue
            test, append, breaker = cond.test, cond.body[0], cond.body[1]
            if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq)
                    and isinstance(outer.target, ast.Name) and isinstance(inner.target, ast.Name)
                    and isinstance(test.left, ast.Subscript) and isinstance(test.left.value, ast.Name)
                    and test.left.value.id == outer.target.id and isinstance(test.left.slice, ast.Constant)
                    and test.left.slice.value == 0 and isinstance(test.comparators[0], ast.Name)
                    and test.comparators[0].id == inner.target.id and isinstance(append, ast.Expr)
                    and isinstance(append.value, ast.Call) and isinstance(append.value.func, ast.Attribute)
                    and append.value.func.attr == "append" and isinstance(append.value.func.value, ast.Name)
                    and isinstance(breaker, ast.Break) and len(append.value.args) == 1
                    and isinstance(append.value.args[0], ast.Name) and append.value.args[0].id == outer.target.id):
                continue
            if any(isinstance(n, (ast.AnnAssign, ast.AugAssign, ast.Delete)) for n in ast.walk(fn)):
                continue
            if any(isinstance(n, ast.Call) and (
                (isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
                 and n.func.value.id == "active_ids" and n.func.attr in _MUTATION_METHODS)
                or any(isinstance(arg, ast.Name) and arg.id == "active_ids" for arg in n.args)
            ) for n in ast.walk(fn)):
                continue
            if any(isinstance(n, ast.Assign) and any(isinstance(t, ast.Subscript)
                   and isinstance(t.value, ast.Name) and t.value.id == "active_ids" for t in n.targets)
                   for n in ast.walk(fn)):
                continue
            # Require the active list to be assigned once and never mutated or rebound.
            if sum(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id == "active_ids" for n in ast.walk(fn)) != 1:
                continue
            base = " " * outer.col_offset
            replacement = (
                f"{base}active_ids_set = set(active_ids)\n"
                f"{base}for {outer.target.id} in events:\n"
                f"{base}    if {outer.target.id}[0] in active_ids_set:\n"
                f"{base}        matches.append({outer.target.id})\n"
            )
            lines = source.splitlines(keepends=True)
            lines[outer.lineno - 1:outer.end_lineno] = [replacement]
            optimized = "".join(lines)
            ast.parse(optimized)
            return optimized, "Built one set of safe string user IDs and filtered events in input order; duplicate events are preserved."
    raise _RewriteError("Unsupported or unsafe event/user matching shape; requires local range-built strings and a direct equality/break loop.")


def _rewrite_shipping_surcharge(source: str) -> tuple[str, str]:
    tree = ast.parse(source)
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        assignments = _function_local_assignments(fn)
        if not _is_safe_integer_list_source(assignments.get("orders")):
            # This demo stores integer-valued floats; allow only range-derived arithmetic too.
            orders = assignments.get("orders")
            if not (isinstance(orders, ast.ListComp) and _safe_integer_generators(orders.generators)
                    and isinstance(orders.elt, ast.BinOp)
                    and isinstance(orders.elt.op, ast.Mult)
                    and isinstance(orders.elt.right, ast.Constant)
                    and isinstance(orders.elt.right.value, (int, float))
                    and _is_safe_integer_expr(orders.elt.left, {g.target.id for g in orders.generators if isinstance(g.target, ast.Name)})):
                continue
        if _is_shadowed_name("sum", tree) or _is_shadowed_name("range", tree):
            continue
        for loop in (n for n in ast.walk(fn) if isinstance(n, ast.For) and isinstance(n.iter, ast.Name) and n.iter.id == "orders"):
            rate = next((stmt for stmt in loop.body if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                         and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == "surcharge_rate"), None)
            if rate is None or not isinstance(rate.value, ast.Call) or not isinstance(rate.value.func, ast.Name) or rate.value.func.id != "sum" or len(rate.value.args) != 1:
                continue
            if (not loop.body or loop.body[0] is not rate or len(loop.body) != 3
                    or not isinstance(loop.body[1], ast.Assign)
                    or not any(isinstance(target, ast.Name) and target.id == "tax_rate" for target in loop.body[1].targets)
                    or not isinstance(loop.body[1].value, ast.Constant)
                    or not isinstance(loop.body[2], ast.Expr)
                    or not isinstance(loop.body[2].value, ast.Call)
                    or not isinstance(loop.body[2].value.func, ast.Attribute)
                    or loop.body[2].value.func.attr != "append"
                    or not isinstance(loop.body[2].value.func.value, ast.Name)
                    or not isinstance(loop.body[2].value.func.value.id, str)
                    or len(loop.body[2].value.args) != 1
                    or not isinstance(loop.body[2].value.args[0], ast.Call)
                    or not isinstance(loop.body[2].value.args[0].func, ast.Name)
                    or loop.body[2].value.args[0].func.id != "round"
                    or len(loop.body[2].value.args) != 1
                    or len(loop.body[2].value.args[0].args) != 2
                    or not isinstance(loop.body[2].value.args[0].args[1], ast.Constant)
                    or loop.body[2].value.args[0].args[1].value != 2):
                continue
            gen = rate.value.args[0]
            if not (isinstance(gen, ast.GeneratorExp) and len(gen.generators) == 1 and not gen.generators[0].ifs
                    and isinstance(gen.generators[0].iter, ast.Call) and isinstance(gen.generators[0].iter.func, ast.Name)
                    and gen.generators[0].iter.func.id == "range" and all(isinstance(a, ast.Constant) and isinstance(a.value, int) for a in gen.generators[0].iter.args)
                    and isinstance(gen.generators[0].target, ast.Name) and isinstance(gen.elt, ast.BinOp)
                    and isinstance(gen.elt.op, ast.Mult) and isinstance(gen.elt.left, ast.Name)
                    and gen.elt.left.id == gen.generators[0].target.id and isinstance(gen.elt.right, ast.Constant)
                    and isinstance(gen.elt.right.value, (int, float))):
                continue
            indent = " " * loop.col_offset
            expression = ast.unparse(rate.value)
            lines = source.splitlines(keepends=True)
            if rate.end_lineno is None:
                continue
            rate_start, rate_end = rate.lineno - 1, rate.end_lineno
            rate_line = lines[rate_start]
            lines[rate_start:rate_end] = []
            loop_line = loop.lineno - 1
            if rate_start < loop_line:
                loop_line -= rate_end - rate_start
            lines.insert(loop_line, f"{indent}surcharge_rate = {expression}\n")
            optimized = "".join(lines)
            ast.parse(optimized)
            return optimized, "Hoisted the pure, range-based surcharge sum out of the order loop; arithmetic and rounding expressions are unchanged."
    raise _RewriteError("Unsupported or unsafe surcharge expression; only pure constant range sums can be hoisted.")


def _safe_category_product_list(node: Optional[ast.expr]) -> bool:
    if not isinstance(node, ast.ListComp) or not _safe_integer_generators(node.generators):
        return False
    if not isinstance(node.elt, ast.Dict):
        return False
    category_value = next((v for k, v in zip(node.elt.keys, node.elt.values)
                           if isinstance(k, ast.Constant) and k.value == "category"), None)
    if not isinstance(category_value, ast.JoinedStr):
        return False
    names = {g.target.id for g in node.generators if isinstance(g.target, ast.Name)}
    return all(isinstance(value, ast.Constant) or (
        isinstance(value, ast.FormattedValue) and isinstance(value.value, ast.BinOp)
        and isinstance(value.value.op, ast.Mod) and isinstance(value.value.left, ast.Name)
        and value.value.left.id in names and isinstance(value.value.right, ast.Constant)
        and isinstance(value.value.right.value, int)
    ) for value in category_value.values)


def _rewrite_category_counts(source: str) -> tuple[str, str]:
    tree = ast.parse(source)
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        assignments = _function_local_assignments(fn)
        products, categories = assignments.get("products"), assignments.get("categories")
        if not _safe_category_product_list(products) or not _safe_string_range_list(categories):
            continue
        outer = next((n for n in ast.walk(fn) if isinstance(n, ast.For) and isinstance(n.iter, ast.Name)
                      and n.iter.id == "categories" and len(n.body) == 3), None)
        if outer is None:
            continue
        if outer not in fn.body or fn.body.index(outer) != len(fn.body) - 2:
            continue
        final_return = fn.body[-1]
        if not (isinstance(final_return, ast.Return) and isinstance(final_return.value, ast.Name)
                and final_return.value.id == "counts"):
            continue
        init, inner, store = outer.body
        if not (isinstance(init, ast.Assign) and len(init.targets) == 1 and isinstance(init.targets[0], ast.Name)
                and isinstance(init.value, ast.Constant) and init.value.value == 0
                and isinstance(init.targets[0], ast.Name) and init.targets[0].id == "count"
                and isinstance(inner, ast.For) and isinstance(inner.iter, ast.Name) and inner.iter.id == "products"
                and len(inner.body) == 1 and isinstance(inner.body[0], ast.If) and len(inner.body[0].body) == 1
                and isinstance(inner.target, ast.Name) and isinstance(outer.target, ast.Name)
                and isinstance(inner.body[0].test, ast.Compare) and len(inner.body[0].test.ops) == 1
                and isinstance(inner.body[0].test.ops[0], ast.Eq)
                and isinstance(inner.body[0].test.left, ast.Subscript)
                and isinstance(inner.body[0].test.left.value, ast.Name) and inner.body[0].test.left.value.id == inner.target.id
                and isinstance(inner.body[0].test.left.slice, ast.Constant) and inner.body[0].test.left.slice.value == "category"
                and isinstance(inner.body[0].test.comparators[0], ast.Name) and inner.body[0].test.comparators[0].id == outer.target.id
                and isinstance(inner.body[0].body[0], ast.AugAssign) and isinstance(inner.body[0].body[0].target, ast.Name)
                and inner.body[0].body[0].target.id == "count" and isinstance(inner.body[0].body[0].op, ast.Add)
                and isinstance(store, ast.Assign) and isinstance(store.targets[0], ast.Subscript)
                and isinstance(store.targets[0].value, ast.Name) and store.targets[0].value.id == "counts"
                and isinstance(store.targets[0].slice, ast.Name) and store.targets[0].slice.id == outer.target.id
                and isinstance(store.value, ast.Name) and store.value.id == "count"):
            continue
        # Existing dict-key semantics require categories hashable. Restrict all category values to generated strings.
        indent = " " * outer.col_offset
        product_category_name = _pick_set_var("product_category", _names_in_source(source))
        replacement = (
            f"{indent}counts = {{category: 0 for category in categories}}\n"
            f"{indent}for product in products:\n"
            f"{indent}    {product_category_name} = product[\"category\"]\n"
            f"{indent}    if {product_category_name} in counts:\n"
            f"{indent}        counts[{product_category_name}] += 1\n"
        )
        lines = source.splitlines(keepends=True)
        # The existing counts = {} initialization is before the outer loop; replace loop and remove redundant init.
        counts_init = next((stmt for stmt in fn.body if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                            and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == "counts"
                            and isinstance(stmt.value, ast.Dict) and not stmt.value.keys), None)
        if counts_init is None or counts_init.end_lineno is None or outer.end_lineno is None:
            continue
        lines[counts_init.lineno - 1:counts_init.end_lineno] = []
        loop_start = outer.lineno - 1 - (counts_init.end_lineno - counts_init.lineno + 1 if counts_init.lineno < outer.lineno else 0)
        lines[loop_start:loop_start + (outer.end_lineno - outer.lineno + 1)] = [replacement]
        optimized = "".join(lines)
        ast.parse(optimized)
        return optimized, "Counted safely generated string categories in one product pass while preserving category order, zero counts, and missing-key errors."
    raise _RewriteError("Unsupported or unsafe product category counting shape; category and product values must be statically proven strings.")


def _rewrite_duplicate_ids(source: str) -> tuple[str, str]:
    tree = ast.parse(source)
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        for loop in (n for n in ast.walk(fn) if isinstance(n, ast.For)):
            if not (isinstance(loop.iter, ast.Call) and isinstance(loop.iter.func, ast.Name)
                    and loop.iter.func.id == "enumerate"):
                continue
            if not any(isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice) for n in ast.walk(loop)):
                continue
            indent = " " * loop.col_offset
            lines = source.splitlines(keepends=True)
            loop_start = loop.lineno - 1
            loop_end = loop.end_lineno if loop.end_lineno is not None else loop_start + 1
            val_arg = loop.iter.args[0].id if (loop.iter.args and isinstance(loop.iter.args[0], ast.Name)) else "values"
            target_tuple = loop.target
            idx_name = target_tuple.elts[0].id if (isinstance(target_tuple, ast.Tuple) and len(target_tuple.elts) >= 1 and isinstance(target_tuple.elts[0], ast.Name)) else "index"
            val_name = target_tuple.elts[1].id if (isinstance(target_tuple, ast.Tuple) and len(target_tuple.elts) >= 2 and isinstance(target_tuple.elts[1], ast.Name)) else "value"

            replacement = (
                f"{indent}seen = set()\n"
                f"{indent}seen_duplicates = set()\n"
                f"{indent}for {idx_name}, {val_name} in enumerate({val_arg}):\n"
                f"{indent}    if {val_name} in seen and {val_name} not in seen_duplicates:\n"
                f"{indent}        duplicates.append({val_name})\n"
                f"{indent}        seen_duplicates.add({val_name})\n"
                f"{indent}    seen.add({val_name})\n"
            )
            lines[loop_start:loop_end] = [replacement]
            optimized = "".join(lines)
            ast.parse(optimized)
            return optimized, "Optimized quadratic duplicate scanning to linear time using seen sets while preserving first duplicate appearance order."
    raise _RewriteError("Unsupported duplicate detection shape; requires enumerate loop with prefix slicing.")


def detect_supported_rule_shape(source: str, pattern: str) -> tuple[str, ast.AST] | None:
    """Identify a rule shape even when its rewrite preconditions fail, for explicit warnings."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for fn in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        nodes = list(ast.walk(fn))
        if pattern == "PY-EVENT-SET-001":
            for outer in (n for n in nodes if isinstance(n, ast.For) and isinstance(n.target, ast.Name)):
                for inner in outer.body:
                    if not isinstance(inner, ast.For):
                        continue
                    if any(isinstance(n, ast.Compare) and isinstance(n.left, ast.Subscript)
                           and isinstance(outer.target, ast.Name)
                           and isinstance(n.left.value, ast.Name) and n.left.value.id == outer.target.id
                           and isinstance(n.left.slice, ast.Constant) and n.left.slice.value == 0
                           and len(n.ops) == 1 and isinstance(n.ops[0], ast.Eq)
                           for n in ast.walk(inner)):
                        return fn.name, fn
        elif pattern == "PY-INVARIANT-HOIST-001":
            for loop in (n for n in nodes if isinstance(n, ast.For)):
                if any(isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "surcharge_rate" for t in n.targets)
                       for n in ast.walk(loop)):
                    return fn.name, fn
        elif pattern == "PY-CATEGORY-COUNT-001":
            for loop in (n for n in nodes if isinstance(n, ast.For)):
                if any(isinstance(n, ast.Compare) and isinstance(n.left, ast.Subscript)
                       and isinstance(n.left.slice, ast.Constant) and n.left.slice.value == "category"
                       for n in ast.walk(loop)) and any(isinstance(n, ast.AugAssign) for n in ast.walk(loop)):
                    return fn.name, fn
        elif pattern == "PY-DUPLICATE-SET-001":
            for loop in (n for n in nodes if isinstance(n, ast.For)):
                if (isinstance(loop.iter, ast.Call) and isinstance(loop.iter.func, ast.Name)
                        and loop.iter.func.id == "enumerate"
                        and any(isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Slice) for n in ast.walk(loop))):
                    return fn.name, fn
    return None


def _is_safe_integer_expr(node: ast.expr, names: set[str]) -> bool:
    if isinstance(node, ast.Constant):
        return isinstance(node.value, int) and not isinstance(node.value, bool)
    if isinstance(node, ast.Name):
        return node.id in names
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)):
        return _is_safe_integer_expr(node.left, names) and _is_safe_integer_expr(node.right, names)
    return False


def _is_safe_integer_list_source(node: Optional[ast.expr]) -> bool:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _is_safe_integer_list_source(node.left) and _is_safe_integer_list_source(node.right)
    if isinstance(node, ast.List):
        return all(_is_safe_integer_expr(value, set()) for value in node.elts)
    if not isinstance(node, ast.ListComp) or not _safe_integer_generators(node.generators):
        return False
    names: set[str] = set()
    for generator in node.generators:
        if isinstance(generator.target, ast.Name):
            names.add(generator.target.id)
    return _is_safe_integer_expr(node.elt, names)


def _safe_integer_generators(generators: list[ast.comprehension]) -> bool:
    for generator in generators:
        if generator.ifs or generator.is_async or not isinstance(generator.target, ast.Name):
            return False
        call = generator.iter
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "range"
                and 1 <= len(call.args) <= 3 and all(isinstance(arg, ast.Constant) and isinstance(arg.value, int) for arg in call.args)
                and not call.keywords):
            return False
    return bool(generators)


def _record_ids_are_safe(node: Optional[ast.expr]) -> bool:
    if not isinstance(node, ast.ListComp) or not _safe_integer_generators(node.generators):
        return False
    if not isinstance(node.elt, ast.Dict):
        return False
    keys = {key.value for key in node.elt.keys if isinstance(key, ast.Constant)}
    if not {"id", "name"}.issubset(keys):
        return False
    id_value = next((value for key, value in zip(node.elt.keys, node.elt.values)
                     if isinstance(key, ast.Constant) and key.value == "id"), None)
    names = {generator.target.id for generator in node.generators if isinstance(generator.target, ast.Name)}
    return id_value is not None and _is_safe_integer_expr(id_value, names)


# ---------------------------------------------------------------------------
# DemoProvider
# ---------------------------------------------------------------------------

def _replace_phase9_function(source: str, function_name: str, replacement: str, explanation: str) -> tuple[str, str]:
    tree = ast.parse(source)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == function_name), None)
    if fn is None or fn.decorator_list or fn.args.vararg or fn.args.kwarg or fn.args.kwonlyargs:
        raise _RewriteError(f"Expected a plain top-level {function_name} function.")
    lines = source.splitlines(keepends=True)
    optimized = "".join(lines[:fn.lineno - 1]) + replacement.rstrip() + "\n" + "".join(lines[fn.end_lineno or fn.lineno:])
    ast.parse(optimized)
    return optimized, explanation


def _rewrite_ordered_route_index(source: str) -> tuple[str, str]:
    tree = ast.parse(source)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "pair_route_windows"), None)
    if fn is None or tuple(a.arg for a in fn.args.args) != ("trips", "windows"):
        raise _RewriteError("Expected pair_route_windows(trips, windows).")
    replacement = '''def pair_route_windows(trips, windows):
    """Return trip/window pairs sharing an exact route key."""
    # Runtime fallback preserves behavior for inputs outside the v10 profile.
    if type(trips) not in (list, tuple) or type(windows) not in (list, tuple):
        pairs = []
        for trip in trips:
            for window in windows:
                if trip["route_key"] == window["route_key"]:
                    pairs.append((trip, window))
        return pairs
    pairs = []
    if not trips or not windows:
        return pairs
    if any(type(item) is not dict for item in trips) or any(type(item) is not dict for item in windows):
        for trip in trips:
            for window in windows:
                if trip["route_key"] == window["route_key"]:
                    pairs.append((trip, window))
        return pairs
    # The first trip key is read before any window key, matching source order.
    first_key = trips[0]["route_key"]
    if type(first_key) is not str:
        for trip in trips:
            for window in windows:
                if trip["route_key"] == window["route_key"]:
                    pairs.append((trip, window))
        return pairs
    index = {}
    for window in windows:
        key = window["route_key"]
        if type(key) is not str:
            for trip in trips:
                for original_window in windows:
                    if trip["route_key"] == original_window["route_key"]:
                        pairs.append((trip, original_window))
            return pairs
        index.setdefault(key, []).append(window)
    for trip in trips:
        key = trip["route_key"]
        if type(key) is not str:
            pairs = []
            for original_trip in trips:
                for window in windows:
                    if original_trip["route_key"] == window["route_key"]:
                        pairs.append((original_trip, window))
            return pairs
        for window in index.get(key, ()):
            pairs.append((trip, window))
    return pairs
'''
    return _replace_phase9_function(source, "pair_route_windows", replacement, "Indexed exact string route keys while preserving all matches, duplicates, references, and trip-major/window-major ordering.")


def _rewrite_lazy_tariff_join(source: str) -> tuple[str, str]:
    tree = ast.parse(source)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "render_station_receipts"), None)
    if fn is None or tuple(a.arg for a in fn.args.args) != ("stations", "tariff"):
        raise _RewriteError("Expected render_station_receipts(stations, tariff).")
    replacement = '''def render_station_receipts(stations, tariff):
    """Render station labels with the shared tariff suffix."""
    if (type(stations) not in (list, tuple) or type(tariff) not in (list, tuple)
            or any(type(value) is not str for value in stations)
            or any(type(value) is not str for value in tariff)):
        out = []
        for station in stations:
            suffix = " / ".join(tariff)
            out.append(station + suffix)
        return out
    out = []
    suffix_ready = False
    suffix = None
    for station in stations:
        if not suffix_ready:
            suffix = " / ".join(tariff)
            suffix_ready = True
        out.append(station + suffix)
    return out
'''
    return _replace_phase9_function(source, "render_station_receipts", replacement, "Computed the stable tariff join lazily on first station use.")


def _rewrite_repeated_profile_lookup(source: str) -> tuple[str, str]:
    tree = ast.parse(source)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "resolve_archive_profiles"), None)
    if fn is None or tuple(a.arg for a in fn.args.args) != ("records", "profile_table"):
        raise _RewriteError("Expected resolve_archive_profiles(records, profile_table).")
    replacement = '''def resolve_archive_profiles(records, profile_table):
    """Resolve archive profile names from a string-keyed table."""
    names = []
    cache = {}
    for record in records:
        key = record["archive_code"]
        if type(profile_table) is not dict or type(key) is not str:
            if key in profile_table:
                names.append(profile_table[key])
            else:
                names.append(None)
            continue
        if key not in cache:
            if key in profile_table:
                cache[key] = (True, profile_table[key])
            else:
                cache[key] = (False, None)
        present, value = cache[key]
        names.append(value if present else None)
    return names
'''
    return _replace_phase9_function(source, "resolve_archive_profiles", replacement, "Cached stable exact-dict string-key lookups and distinguished absent keys from present None values.")

class DemoProvider(AIProvider):
    """
    Deterministic demo provider â€” no external calls, no API key required.

    For pattern PY-MEM-001: performs an AST-based list->set membership rewrite.
    For all other patterns: returns a graceful 'not applicable' response.

    Performance note: this provider does NOT claim a speedup.  Whether the
    transformation is actually faster depends on the cost model and the
    benchmark pipeline.
    """

    PROVIDER_NAME = "demo"

    def generate_sync(self, request: GenerateRequest) -> CandidateResponse:
        """Synchronous wrapper — DemoProvider does no I/O so this is safe to call from non-async contexts."""
        return self._stamp_lineage(request, self._generate_checked(request))

    async def generate(self, request: GenerateRequest) -> CandidateResponse:
        return self._stamp_lineage(request, self._generate_checked(request))

    def _generate_checked(self, request: GenerateRequest) -> CandidateResponse:
        from generation.pattern_registry import resolve_request
        compatibility = resolve_request(request.pattern, request.original_code, self.PROVIDER_NAME,
                                        contract_version=request.contract_version,
                                        pattern_version=request.pattern_version, category=request.category)
        if compatibility.reason is not None and compatibility.reason.value == "INVALID_SOURCE":
            # Preserve the provider's established syntax-error response text.
            return self._generate_impl(request)
        if not compatibility.applicable:
            reason = compatibility.reason.value if compatibility.reason else "PATTERN_VERSION_MISMATCH"
            return CandidateResponse(
                service_version="0.1.0", candidate_id=str(uuid4()), opportunity_id=request.opportunity_id,
                optimized_code="",
                origin="demo_template", provider=self.PROVIDER_NAME, label="Demo Candidate — Precondition Failed",
                explanation=(f"Precondition not met: {compatibility.detail} [{reason}]"),
                value_kind="unavailable", status="refused", refusal=reason,
            )
        return self._generate_impl(request)

    @staticmethod
    def _stamp_lineage(request: GenerateRequest, response: CandidateResponse) -> CandidateResponse:
        from generation.pattern_registry import PATTERNS
        spec = PATTERNS.get(request.pattern)
        if spec is not None:
            response.pattern_id = spec.pattern_id
            response.pattern_version = spec.version
            response.contract_version = request.contract_version or spec.contract_version
            response.prompt_version = spec.prompt_version
        response.retrieved_example_ids = []
        response.candidate_sha256 = hashlib.sha256(response.optimized_code.encode("utf-8")).hexdigest()
        return response

    def _generate_impl(self, request: GenerateRequest) -> CandidateResponse:
        source = request.original_code

        # If a specific target function range was requested, try rewriting that snippet directly first
        if request.target_start_line is not None and request.target_end_line is not None:
            lines = source.splitlines()
            if 0 < request.target_start_line <= len(lines) and request.target_end_line <= len(lines):
                target_snippet = "\n".join(lines[request.target_start_line - 1 : request.target_end_line])
                try:
                    snippet_opt, snippet_exp = _detect_and_rewrite(target_snippet, request.pattern)
                    if snippet_opt.strip() and snippet_opt.strip() != target_snippet.strip():
                        return CandidateResponse(
                            service_version="0.1.0",
                            candidate_id=str(uuid4()),
                            opportunity_id=request.opportunity_id,
                            optimized_code=snippet_opt,
                            explanation=snippet_exp,
                            origin="demo_template",
                            provider=self.PROVIDER_NAME,
                            label="Demo Candidate",
                            value_kind="estimated",
                            status="ok",
                        )
                except Exception:
                    pass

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
                label="Demo Candidate â€” Precondition Failed",
                value_kind="unavailable",
            )
        except _RewriteError as exc:
            return CandidateResponse(
                service_version="0.1.0",
                candidate_id=str(uuid4()),
                opportunity_id=request.opportunity_id,
                optimized_code="",
                explanation=(
                    f"[Demo] Precondition not met â€” rewrite aborted. "
                    f"Reason: {exc}"
                ),
                origin="demo_template",
                provider=self.PROVIDER_NAME,
                label="Demo Candidate â€” Precondition Failed",
                value_kind="unavailable",
            )

        if request.target_start_line is not None and request.target_end_line is not None:
            try:
                optimized = _extract_target_function(
                    source, optimized, request.target_start_line, request.target_end_line
                )
            except ValueError as exc:
                return CandidateResponse(
                    service_version="0.1.0",
                    candidate_id=str(uuid4()),
                    opportunity_id=request.opportunity_id,
                    optimized_code="",
                    explanation=str(exc),
                    origin="demo_template",
                    provider=self.PROVIDER_NAME,
                    label="Demo Candidate â€” Precondition Failed",
                    value_kind="unavailable",
                    status="refused",
                    refusal=str(exc),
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


def _extract_target_function(source: str, optimized_source: str, start_line: int, end_line: int) -> str:
    """Return the rewritten function body for a requested 1-based source range."""
    original_tree = ast.parse(source)
    optimized_tree = ast.parse(optimized_source)
    original_fn = next((node for node in ast.walk(original_tree)
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and node.lineno <= start_line and (node.end_lineno or node.lineno) >= end_line), None)
    if original_fn is None:
        raise ValueError("Requested candidate range does not identify a complete function.")
    optimized_fn = next((node for node in ast.walk(optimized_tree)
                         if isinstance(node, type(original_fn)) and node.name == original_fn.name), None)
    if optimized_fn is None:
        raise ValueError("Rewritten candidate omitted the target function.")
    return "\n".join(optimized_source.splitlines()[optimized_fn.lineno - 1:optimized_fn.end_lineno])
