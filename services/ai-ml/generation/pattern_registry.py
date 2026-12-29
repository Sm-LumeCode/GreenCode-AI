"""Versioned, fail-closed registry for generation transformation routes."""
from __future__ import annotations

import ast
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional


class RefusalReason(str, Enum):
    UNKNOWN_PATTERN = "UNKNOWN_PATTERN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    CONTRACT_VERSION_REQUIRED = "CONTRACT_VERSION_REQUIRED"
    CONTRACT_VERSION_MISMATCH = "CONTRACT_VERSION_MISMATCH"
    PATTERN_VERSION_MISMATCH = "PATTERN_VERSION_MISMATCH"
    UNSUPPORTED_PROVIDER = "UNSUPPORTED_PROVIDER"
    CATEGORY_MISMATCH = "CATEGORY_MISMATCH"
    INVALID_SOURCE = "INVALID_SOURCE"


class CompatibilityStatus(str, Enum):
    APPLICABLE = "APPLICABLE"
    REFUSED = "REFUSED"


@dataclass(frozen=True)
class PreflightResult:
    status: CompatibilityStatus
    pattern_id: str
    pattern_version: Optional[str] = None
    contract_version: Optional[str] = None
    prompt_version: Optional[str] = None
    reason: Optional[RefusalReason] = None
    detail: str = ""
    example_ids: tuple[str, ...] = ()

    @property
    def applicable(self) -> bool:
        return self.status is CompatibilityStatus.APPLICABLE


@dataclass(frozen=True)
class PatternSpec:
    pattern_id: str
    version: str
    semantics: str
    categories: tuple[str, ...]
    contract_version: str
    providers: tuple[str, ...]
    prompt_version: str
    example_ids: tuple[str, ...]
    ast_check: Callable[[ast.AST], bool]


def _always(_: ast.AST) -> bool:
    return True


def _has_loop(tree: ast.AST) -> bool:
    return any(isinstance(n, (ast.For, ast.While)) for n in ast.walk(tree))


def _new_family_shape(tree: ast.AST, name: str, params: tuple[str, ...], required_calls: tuple[str, ...]) -> bool:
    fn = next((n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name), None)
    if fn is None or tuple(a.arg for a in fn.args.args) != params:
        return False
    calls = {n.func.attr if isinstance(n.func, ast.Attribute) else n.func.id
             for n in ast.walk(fn) if isinstance(n, ast.Call)
             and (isinstance(n.func, ast.Attribute) or isinstance(n.func, ast.Name))}
    return _has_loop(fn) and set(required_calls).issubset(calls)


def _exact_family_shape(tree: ast.AST, name: str, expected_source: str) -> bool:
    if not isinstance(tree, ast.Module):
        return False
    actual = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name), None)
    expected_tree = ast.parse(expected_source)
    expected = expected_tree.body[0]
    if actual is None or actual.decorator_list or not isinstance(expected, ast.FunctionDef):
        return False
    # Exact approved source shape prevents a broad category or a near-match
    # from reaching a recipe that replaces the whole function.
    return ast.dump(actual, include_attributes=False) == ast.dump(expected, include_attributes=False)


def _nl(tree: ast.AST) -> bool:
    return _exact_family_shape(tree, "pair_route_windows", '''def pair_route_windows(trips, windows):
    """Return trip/window pairs sharing an exact route key."""
    pairs = []
    for trip in trips:
        for window in windows:
            if trip["route_key"] == window["route_key"]:
                pairs.append((trip, window))
    return pairs
''')


def _li(tree: ast.AST) -> bool:
    return _exact_family_shape(tree, "render_station_receipts", '''def render_station_receipts(stations, tariff):
    """Render station labels with the shared tariff suffix."""
    out = []
    for station in stations:
        suffix = " / ".join(tariff)
        out.append(station + suffix)
    return out
''')


def _rl(tree: ast.AST) -> bool:
    return _exact_family_shape(tree, "resolve_archive_profiles", '''def resolve_archive_profiles(records, profile_table):
    """Resolve archive profile names from a string-keyed table."""
    names = []
    for record in records:
        key = record["archive_code"]
        if key in profile_table:
            names.append(profile_table[key])
        else:
            names.append(None)
    return names
''')


_EXISTING = (
    PatternSpec("PY-MEM-001", "1.0.0", "list membership to a prebuilt set", ("list_to_set",), "1.0", ("demo", "groq", "ollama", "chain"), "v1.0", (), _always),
    PatternSpec("PY-INDEX-001", "1.0.0", "first matching record lookup", ("nested_loops",), "1.0", ("demo", "groq", "ollama", "chain"), "v1.0", (), _always),
    PatternSpec("PY-EVENT-SET-001", "1.0.0", "event membership filtering", ("list_to_set",), "1.0", ("demo", "groq", "ollama", "chain"), "v1.0", (), _always),
    PatternSpec("PY-INVARIANT-HOIST-001", "1.0.0", "safe invariant hoisting", ("loop_invariant",), "1.0", ("demo", "groq", "ollama", "chain"), "v1.0", (), _always),
    PatternSpec("PY-CATEGORY-COUNT-001", "1.0.0", "category count aggregation", ("repeated_lookup",), "1.0", ("demo", "groq", "ollama", "chain"), "v1.0", (), _always),
    PatternSpec("PY-DUPLICATE-SET-001", "1.0.0", "duplicate ID removal", ("deduplication",), "1.0", ("deduplication",), "v1.0", (), _always),
)

PATTERNS = {spec.pattern_id: spec for spec in _EXISTING + (
    PatternSpec("PY-ORDERED-MULTI-MATCH-001", "1.0.0", "ordered all-pairs route-key index", ("nested_loops",), "v10.0", ("demo",), "phase9-demo-v10.0", (), _nl),
    PatternSpec("PY-LAZY-JOIN-HOIST-001", "1.0.0", "lazy loop-invariant tariff join", ("loop_invariant",), "v10.0", ("demo",), "phase9-demo-v10.0", (), _li),
    PatternSpec("PY-REPEATED-DICT-LOOKUP-001", "1.0.0", "stable repeated dictionary lookup cache", ("repeated_lookup",), "v10.0", ("demo",), "phase9-demo-v10.0", (), _rl),
)}


def available_patterns(provider: str) -> tuple[str, ...]:
    return tuple(pid for pid, spec in PATTERNS.items() if provider.lower() in spec.providers)


def resolve(pattern_id: str, source: str, provider: str, *, contract_version: Optional[str] = None,
            category: Optional[str] = None) -> PreflightResult:
    spec = PATTERNS.get(pattern_id)
    if spec is None:
        return PreflightResult(CompatibilityStatus.REFUSED, pattern_id, reason=RefusalReason.UNKNOWN_PATTERN)
    if contract_version is None:
        return PreflightResult(CompatibilityStatus.REFUSED, pattern_id, spec.version, spec.contract_version,
                               spec.prompt_version, RefusalReason.CONTRACT_VERSION_REQUIRED,
                               "Explicit contract version is required.", spec.example_ids)
    if contract_version != spec.contract_version:
        return PreflightResult(CompatibilityStatus.REFUSED, pattern_id, spec.version, spec.contract_version,
                               spec.prompt_version, RefusalReason.CONTRACT_VERSION_MISMATCH,
                               f"Expected contract {spec.contract_version}.", spec.example_ids)
    if provider.lower() not in spec.providers:
        return PreflightResult(CompatibilityStatus.REFUSED, pattern_id, spec.version, spec.contract_version,
                               spec.prompt_version, RefusalReason.UNSUPPORTED_PROVIDER,
                               f"Provider {provider!r} is not registered for this pattern.", spec.example_ids)
    if category and category.lower().replace(" ", "_") not in spec.categories:
        return PreflightResult(CompatibilityStatus.REFUSED, pattern_id, spec.version, spec.contract_version,
                               spec.prompt_version, RefusalReason.CATEGORY_MISMATCH,
                               f"Pattern is not registered for category {category!r}.", spec.example_ids)
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return PreflightResult(CompatibilityStatus.REFUSED, pattern_id, spec.version, spec.contract_version,
                               spec.prompt_version, RefusalReason.INVALID_SOURCE, str(exc), spec.example_ids)
    if not spec.ast_check(tree):
        return PreflightResult(CompatibilityStatus.REFUSED, pattern_id, spec.version, spec.contract_version,
                               spec.prompt_version, RefusalReason.NOT_APPLICABLE,
                               "AST does not satisfy registered task-level compatibility checks.", spec.example_ids)
    return PreflightResult(CompatibilityStatus.APPLICABLE, pattern_id, spec.version, spec.contract_version,
                           spec.prompt_version, example_ids=spec.example_ids)


def resolve_request(pattern_id: str, source: str, provider: str, *, contract_version: Optional[str] = None,
                    pattern_version: Optional[str] = None, category: Optional[str] = None) -> PreflightResult:
    """Resolve a provider request, retaining legacy defaults only for v1 contracts."""
    spec = PATTERNS.get(pattern_id)
    resolved_contract = contract_version
    if resolved_contract is None and spec is not None and not spec.contract_version.startswith("v10"):
        resolved_contract = spec.contract_version
    result = resolve(pattern_id, source, provider, contract_version=resolved_contract, category=category)
    if result.applicable and pattern_version is not None and pattern_version != result.pattern_version:
        return PreflightResult(CompatibilityStatus.REFUSED, pattern_id, result.pattern_version,
                               result.contract_version, result.prompt_version,
                               RefusalReason.PATTERN_VERSION_MISMATCH,
                               f"Expected pattern version {result.pattern_version}.", result.example_ids)
    return result
