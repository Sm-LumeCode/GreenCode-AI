"""
Tests for features/extractor.py:
- Loop structures: for, while, comprehensions, generator expressions
- Container resolution: list, set, dict, str, tuple, range, attribute, global
- Hard negatives: list mutation in loop (append, extend, insert, remove, pop, clear, sort, reverse, del, subscript, augassign, rebinding)
- Static lookup counts, iter_len, container_len, hashability, unknown calls, simple_stmts
- Radon / AST cyclomatic complexity and LOC
- Graceful syntax error handling (never crashes)
"""
from __future__ import annotations

import pytest
from features.extractor import FeatureExtractor, FeatureVector, extract_features


# ─────────────────────────────────────────────────────────────
# 1. Basic & Container Resolution Tests
# ─────────────────────────────────────────────────────────────

def test_basic_for_loop_list_container() -> None:
    code = """
def find_matches(items):
    targets = [1, 2, 3, 4, 5]
    result = []
    for x in items:
        if x in targets:
            result.append(x)
    return result
"""
    fv = extract_features(code, target_lines=(5, 7))
    assert fv.loop_depth == 1
    assert fv.n_nested_loops == 0
    assert not fv.in_comprehension
    assert fv.n_lookups_static == 1
    assert fv.container_kind == "list"
    assert fv.container_len_known is True
    assert fv.container_len == 5
    assert fv.elements_hashable is True
    assert fv.mutated_in_loop is False
    assert fv.shared_container is False
    assert fv.cyclomatic_complexity >= 3
    assert fv.function_loc >= 7


def test_str_container_resolution() -> None:
    code = """
def filter_chars(stream):
    vowels = "aeiouAEIOU"
    for ch in stream:
        if ch in vowels:
            pass
"""
    fv = extract_features(code)
    assert fv.container_kind == "str"
    assert fv.container_len_known is True
    assert fv.container_len == 10
    assert fv.elements_hashable is True
    assert fv.mutated_in_loop is False


def test_dict_container_resolution() -> None:
    code = """
def lookup_scores(keys):
    score_map = {"alice": 100, "bob": 90, "charlie": 85}
    for k in keys:
        if k in score_map:
            pass
"""
    fv = extract_features(code)
    assert fv.container_kind == "dict"
    assert fv.container_len_known is True
    assert fv.container_len == 3
    assert fv.elements_hashable is True
    assert fv.mutated_in_loop is False


def test_set_container_resolution() -> None:
    code = """
def filter_allowed(ids):
    allowed = {10, 20, 30}
    for i in ids:
        if i in allowed:
            pass
"""
    fv = extract_features(code)
    assert fv.container_kind == "set"
    assert fv.container_len_known is True
    assert fv.container_len == 3
    assert fv.elements_hashable is True


def test_range_container_resolution() -> None:
    code = """
def check_within(nums):
    bounds = range(10, 50, 2)
    for n in nums:
        if n in bounds:
            pass
"""
    fv = extract_features(code)
    assert fv.container_kind == "range"
    assert fv.container_len_known is True
    assert fv.container_len == 20
    assert fv.mutated_in_loop is False


def test_literal_container_in_expression() -> None:
    code = """
def filter_small(nums):
    for x in nums:
        if x in [10, 20, 30, 40]:
            pass
"""
    fv = extract_features(code)
    assert fv.container_kind == "list"
    assert fv.container_len_known is True
    assert fv.container_len == 4
    assert fv.n_lookups_static == 1


# ─────────────────────────────────────────────────────────────
# 2. Hard Negative Tests: Mutation Inside Loop
# ─────────────────────────────────────────────────────────────

def test_hard_negative_list_append() -> None:
    code = """
def scan(vals):
    seen = [1, 2, 3]
    for x in vals:
        if x in seen:
            seen.append(x)
"""
    fv = extract_features(code)
    assert fv.container_kind == "list"
    assert fv.mutated_in_loop is True


def test_hard_negative_list_extend() -> None:
    code = """
def scan(vals):
    buf = [1]
    for x in vals:
        if x in buf:
            buf.extend([x, x])
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_list_insert() -> None:
    code = """
def scan(vals):
    buf = [1, 2]
    for x in vals:
        if x in buf:
            buf.insert(0, x)
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_list_remove() -> None:
    code = """
def scan(vals):
    buf = [1, 2, 3]
    for x in vals:
        if x in buf:
            buf.remove(x)
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_list_pop() -> None:
    code = """
def scan(vals):
    buf = [1, 2, 3]
    for x in vals:
        if x in buf:
            buf.pop()
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_list_clear() -> None:
    code = """
def scan(vals):
    buf = [1, 2]
    for x in vals:
        if x in buf:
            buf.clear()
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_list_sort() -> None:
    code = """
def scan(vals):
    buf = [3, 1, 2]
    for x in vals:
        if x in buf:
            buf.sort()
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_list_reverse() -> None:
    code = """
def scan(vals):
    buf = [1, 2, 3]
    for x in vals:
        if x in buf:
            buf.reverse()
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_del_subscript() -> None:
    code = """
def scan(vals):
    buf = [1, 2, 3]
    for x in vals:
        if x in buf:
            del buf[0]
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_subscript_assignment() -> None:
    code = """
def scan(vals):
    buf = [1, 2, 3]
    for x in vals:
        if x in buf:
            buf[0] = 999
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_augmented_assignment() -> None:
    code = """
def scan(vals):
    buf = [1, 2]
    for x in vals:
        if x in buf:
            buf += [x]
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_rebinding_assignment() -> None:
    code = """
def scan(vals):
    buf = [1, 2]
    for x in vals:
        if x in buf:
            buf = [4, 5]
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


def test_hard_negative_walrus_rebinding() -> None:
    code = """
def scan(vals):
    buf = [1, 2]
    for x in vals:
        if (buf := [9]) and x in buf:
            pass
"""
    fv = extract_features(code)
    assert fv.mutated_in_loop is True


# ─────────────────────────────────────────────────────────────
# 3. Global & Attribute Containers (Shared State)
# ─────────────────────────────────────────────────────────────

def test_global_container_detected() -> None:
    code = """
GLOBAL_BLOCKLIST = [100, 200, 300]

def filter_users(users):
    for u in users:
        if u in GLOBAL_BLOCKLIST:
            pass
"""
    fv = extract_features(code)
    assert fv.shared_container is True
    assert fv.container_len == 3


def test_explicit_global_keyword_detected() -> None:
    code = """
def check_tokens(tokens):
    global cached_tokens
    for t in tokens:
        if t in cached_tokens:
            pass
"""
    fv = extract_features(code)
    assert fv.shared_container is True


def test_attribute_container_detected() -> None:
    code = """
class FilterService:
    def __init__(self):
        self.whitelist = [1, 2, 3]

    def process(self, stream):
        for item in stream:
            if item in self.whitelist:
                pass
"""
    fv = extract_features(code, target_lines=(7, 9))
    assert fv.container_kind == "attribute"
    assert fv.shared_container is True
    assert fv.mutated_in_loop is False


def test_attribute_container_mutation_detected() -> None:
    code = """
class FilterService:
    def process(self, stream):
        for item in stream:
            if item in self.whitelist:
                self.whitelist.append(item)
"""
    fv = extract_features(code)
    assert fv.container_kind == "attribute"
    assert fv.mutated_in_loop is True


# ─────────────────────────────────────────────────────────────
# 4. Comprehensions & Generator Expressions
# ─────────────────────────────────────────────────────────────

def test_list_comprehension_detection() -> None:
    code = """
def extract_valid(items):
    valid_ids = [1, 2, 3]
    return [x for x in items if x in valid_ids]
"""
    fv = extract_features(code)
    assert fv.in_comprehension is True
    assert fv.loop_depth == 1
    assert fv.n_lookups_static == 1
    assert fv.container_kind == "list"
    assert fv.container_len == 3


def test_set_comprehension_detection() -> None:
    code = """
def unique_valid(items):
    valid_ids = [10, 20]
    return {x for x in items if x in valid_ids}
"""
    fv = extract_features(code)
    assert fv.in_comprehension is True
    assert fv.loop_depth == 1
    assert fv.container_kind == "list"


def test_dict_comprehension_detection() -> None:
    code = """
def map_valid(pairs):
    allowed = ["a", "b"]
    return {k: v for k, v in pairs if k in allowed}
"""
    fv = extract_features(code)
    assert fv.in_comprehension is True
    assert fv.loop_depth == 1
    assert fv.n_lookups_static == 1


def test_generator_expression_detection() -> None:
    code = """
def stream_valid(items):
    allowed = [1, 2]
    return (x for x in items if x in allowed)
"""
    fv = extract_features(code)
    assert fv.in_comprehension is True
    assert fv.loop_depth == 1


# ─────────────────────────────────────────────────────────────
# 5. Nested Loops & While Loops
# ─────────────────────────────────────────────────────────────

def test_nested_loops_inner_target() -> None:
    code = """
def matrix_check(matrix, target_list):
    for row in matrix:
        for val in row:
            if val in target_list:
                pass
"""
    # Target inner loop at lines 4-6
    fv = extract_features(code, target_lines=(4, 6))
    assert fv.loop_depth == 2
    assert fv.n_nested_loops == 0
    assert fv.n_lookups_static == 1


def test_nested_loops_outer_target() -> None:
    code = """
def matrix_check(matrix, target_list):
    for row in matrix:
        for val in row:
            if val in target_list:
                pass
"""
    # Target outer loop at lines 3-6
    fv = extract_features(code, target_lines=(3, 6))
    assert fv.loop_depth == 1
    assert fv.n_nested_loops == 1


def test_while_loop_detection() -> None:
    code = """
def while_search(target):
    cached = [1, 2, 3]
    i = 0
    while i < 10:
        if i in cached:
            pass
        i += 1
"""
    fv = extract_features(code)
    assert fv.loop_depth == 1
    assert fv.iter_len_known is False
    assert fv.iter_len is None
    assert fv.container_kind == "list"
    assert fv.container_len == 3


# ─────────────────────────────────────────────────────────────
# 6. Syntax Error Graceful Handling
# ─────────────────────────────────────────────────────────────

def test_syntax_error_handled_gracefully() -> None:
    broken_code = """
def broken_fn(x)
    for i in x
        missing_colons everywhere
"""
    fv = extract_features(broken_code)
    assert fv.error is not None
    assert "SyntaxError" in fv.error
    assert fv.loop_depth == 0
    assert fv.cyclomatic_complexity == 0
    assert fv.container_kind == "unknown"


# ─────────────────────────────────────────────────────────────
# 7. Additional Edge Cases & Quality Properties
# ─────────────────────────────────────────────────────────────

def test_elements_unhashable_nested_lists() -> None:
    code = """
def scan(data):
    unhashable = [[1, 2], [3, 4]]
    for x in data:
        if x in unhashable:
            pass
"""
    fv = extract_features(code)
    assert fv.container_kind == "list"
    assert fv.elements_hashable is False


def test_unknown_calls_detection() -> None:
    code = """
def process(data):
    cached = [1, 2]
    for x in data:
        foreign_system_call(x)
        if x in cached:
            pass
"""
    fv = extract_features(code)
    assert fv.unknown_calls is True


def test_complex_statements_simple_stmts_false() -> None:
    code = """
def complex_loop(data):
    targets = [1, 2]
    for x in data:
        try:
            danger_call(x)
        except Exception:
            pass
        if x in targets:
            pass
"""
    fv = extract_features(code)
    assert fv.simple_stmts is False


def test_query_type_known_range_loop() -> None:
    code = """
def check_indices():
    primes = [2, 3, 5, 7, 11]
    for i in range(100):
        if i in primes:
            pass
"""
    fv = extract_features(code)
    assert fv.query_type_known is True
    assert fv.iter_len_known is True
    assert fv.iter_len == 100


def test_tests_nearby_detected() -> None:
    code = """
def test_filter():
    targets = [1, 2, 3]
    for x in [1, 2]:
        assert x in targets
"""
    fv = extract_features(code)
    assert fv.has_tests_nearby is True


def test_to_dict_serialization() -> None:
    code = "for x in [1]: pass"
    fv = extract_features(code)
    d = fv.to_dict()
    assert isinstance(d, dict)
    assert "loop_depth" in d
    assert "cyclomatic_complexity" in d
    assert d["loop_depth"] == 1

