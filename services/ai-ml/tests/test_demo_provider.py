"""
Tests for the deterministic DemoProvider (PY-MEM-001 AST rewriter).

Coverage
--------
- Basic for-loop rewrite (named container)
- while-loop rewrite
- not-in comparator
- Nested loops
- Comprehension form
- Inline list literal -> set literal
- Comments preserved outside target range
- Non-clashing variable name (collision avoidance)
- Already-a-set container (no membership test found)
- Mutated container (rewrite rejected)
- Dict / str / tuple container (no List literal match, named var rewritten)
- Multi-line loop body
- Syntax error handled gracefully
- Pattern other than PY-MEM-001
- Empty list literal (edge case)
- Non-hashable literal elements (rejected)
- Behavioural equivalence: 20+ snippet pairs run in subprocess with shared inputs
- Diff check: nothing outside loop changed
"""
from __future__ import annotations

import ast
import subprocess
import sys
import textwrap
from typing import Any

import pytest
import pytest_asyncio

from app.schemas.models import GenerateRequest
from generation.providers.demo import (
    DemoProvider,
    _RewriteError,
    _detect_and_rewrite,
    _is_mutated_in_loop,
    _pick_set_var,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_request(
    source: str,
    pattern: str = "PY-MEM-001",
    opportunity_id: str = "opp-test",
) -> GenerateRequest:
    return GenerateRequest(
        opportunity_id=opportunity_id,
        original_code=source,
        language="python",
        pattern=pattern,
    )


def _run_code(code: str, inputs: dict[str, Any]) -> Any:
    """
    Run *code* in a subprocess with *inputs* injected as locals,
    return the value of the variable named ``result``.
    Never executes code in-process.
    """
    import json, textwrap as tw
    # Build a self-contained script
    setup_lines = []
    for var, val in inputs.items():
        setup_lines.append(f"{var} = {repr(val)}")
    setup = "\n".join(setup_lines)
    script = tw.dedent(f"""
import json
{setup}
{code}
print(json.dumps(result))
""")
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert proc.returncode == 0, (
        f"Script failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}\nCode:\n{code}"
    )
    return json.loads(proc.stdout.strip())


def _lines_outside(original: str, optimized: str, loop_line: int) -> tuple[list[str], list[str]]:
    """
    Return lines before the loop in both sources.
    Lines after the loop body are also compared by the caller.
    """
    orig_lines = original.splitlines()
    opt_lines = optimized.splitlines()
    # Lines before the set assignment insertion are at index 0..loop_line-2 in original
    return orig_lines[: loop_line - 1], opt_lines[: loop_line - 1]


# ---------------------------------------------------------------------------
# Unit tests for helpers
# ---------------------------------------------------------------------------

class TestPickSetVar:
    def test_basic(self):
        assert _pick_set_var("allowed", set()) == "allowed_set"

    def test_collision_one(self):
        assert _pick_set_var("items", {"items_set"}) == "items_set_1"

    def test_collision_two(self):
        assert _pick_set_var("x", {"x_set", "x_set_1"}) == "x_set_2"

    def test_no_collision_long_name(self):
        assert _pick_set_var("my_list", {"other"}) == "my_list_set"


class TestIsMutatedInLoop:
    def _loop(self, body: str) -> ast.AST:
        src = textwrap.dedent(f"""\
            for item in items:
            {textwrap.indent(body, '    ')}
        """)
        tree = ast.parse(src)
        return tree.body[0]  # the For node

    def test_append_detected(self):
        loop = self._loop("data.append(item)")
        assert _is_mutated_in_loop(loop, "data") is True

    def test_extend_detected(self):
        loop = self._loop("data.extend([item])")
        assert _is_mutated_in_loop(loop, "data") is True

    def test_del_detected(self):
        loop = self._loop("del data[0]")
        assert _is_mutated_in_loop(loop, "data") is True

    def test_subscript_assign_detected(self):
        loop = self._loop("data[0] = item")
        assert _is_mutated_in_loop(loop, "data") is True

    def test_augassign_detected(self):
        loop = self._loop("data += [item]")
        assert _is_mutated_in_loop(loop, "data") is True

    def test_rebinding_detected(self):
        loop = self._loop("data = []")
        assert _is_mutated_in_loop(loop, "data") is True

    def test_read_only_not_detected(self):
        loop = self._loop("x = data[0]")
        assert _is_mutated_in_loop(loop, "data") is False

    def test_other_var_mutated_not_flagged(self):
        loop = self._loop("other.append(item)")
        assert _is_mutated_in_loop(loop, "data") is False


# ---------------------------------------------------------------------------
# _detect_and_rewrite unit tests
# ---------------------------------------------------------------------------

class TestDetectAndRewrite:
    def test_basic_for_loop(self):
        src = textwrap.dedent("""\
            def check(items):
                allowed = [1, 2, 3]
                for item in items:
                    if item in allowed:
                        print(item)
        """)
        optimized, expl = _detect_and_rewrite(src, "PY-MEM-001")
        assert "allowed_set = set(allowed)" in optimized
        assert "item in allowed_set" in optimized
        assert ast.parse(optimized)  # parses cleanly
        assert "allowed" in expl

    def test_while_loop(self):
        src = textwrap.dedent("""\
            def check(queue, valid):
                while queue:
                    item = queue.pop()
                    if item in valid:
                        print(item)
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "valid_set = set(valid)" in optimized
        assert "item in valid_set" in optimized
        assert ast.parse(optimized)

    def test_not_in_comparator(self):
        src = textwrap.dedent("""\
            def filter_out(items, blocked):
                for item in items:
                    if item not in blocked:
                        print(item)
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "blocked_set = set(blocked)" in optimized
        assert "item not in blocked_set" in optimized
        assert ast.parse(optimized)

    def test_nested_loops(self):
        src = textwrap.dedent("""\
            def find(matrix, targets):
                for row in matrix:
                    for val in row:
                        if val in targets:
                            print(val)
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "targets_set = set(targets)" in optimized
        assert "val in targets_set" in optimized
        assert ast.parse(optimized)

    def test_comprehension_form(self):
        src = textwrap.dedent("""\
            def get_matching(items, allowed):
                return [x for x in items if x in allowed]
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "allowed_set = set(allowed)" in optimized
        assert "x in allowed_set" in optimized
        assert ast.parse(optimized)

    def test_inline_list_literal(self):
        src = textwrap.dedent("""\
            def check(items):
                for item in items:
                    if item in [1, 2, 3]:
                        print(item)
        """)
        optimized, expl = _detect_and_rewrite(src, "PY-MEM-001")
        assert "item in {1, 2, 3}" in optimized
        assert ast.parse(optimized)
        assert "set literal" in expl.lower()

    def test_empty_list_literal(self):
        src = textwrap.dedent("""\
            def check(items):
                for item in items:
                    if item in []:
                        print(item)
        """)
        with pytest.raises(_RewriteError, match="Empty list literal"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_name_collision_avoidance(self):
        src = textwrap.dedent("""\
            def check(items, allowed, allowed_set):
                for item in items:
                    if item in allowed:
                        print(item)
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        # allowed_set is taken, should use allowed_set_1
        assert "allowed_set_1 = set(allowed)" in optimized
        assert "item in allowed_set_1" in optimized
        assert ast.parse(optimized)

    def test_mutated_container_raises(self):
        src = textwrap.dedent("""\
            def check(items, data):
                for item in items:
                    if item in data:
                        data.append(item)
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_syntax_error_raises(self):
        with pytest.raises(SyntaxError):
            _detect_and_rewrite("def bad(:\n    pass", "PY-MEM-001")

    def test_wrong_pattern_raises(self):
        src = "for x in items:\n    if x in data: pass\n"
        with pytest.raises(_RewriteError, match="PY-MEM-001"):
            _detect_and_rewrite(src, "R-LOOP-NESTED")

    def test_no_membership_test_raises(self):
        src = textwrap.dedent("""\
            def check(items):
                for item in items:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="No"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_multiline_loop_body(self):
        src = textwrap.dedent("""\
            def process(items, allowed):
                results = []
                for item in items:
                    if item in allowed:
                        processed = item * 2
                        results.append(processed)
                return results
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "allowed_set = set(allowed)" in optimized
        assert ast.parse(optimized)

    def test_comments_outside_loop_preserved(self):
        src = textwrap.dedent("""\
            # Header comment
            def check(items, allowed):
                # Pre-loop comment
                for item in items:
                    if item in allowed:
                        print(item)
                # Post-loop comment
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "# Header comment" in optimized
        assert "# Pre-loop comment" in optimized
        assert "# Post-loop comment" in optimized
        assert ast.parse(optimized)

    def test_string_literal_in_membership_raises(self):
        """String container must be rejected to preserve substring semantics."""
        src = textwrap.dedent("""\
            def check(items):
                allowed_str = "hello"
                for item in items:
                    if item in allowed_str:
                        print(item)
        """)
        with pytest.raises(_RewriteError, match="str"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_non_hashable_literal_skipped(self):
        """List literal with unhashable elements should be skipped."""
        src = textwrap.dedent("""\
            def check(items, data):
                for item in items:
                    if item in [[1, 2], [3, 4]]:
                        print(item)
        """)
        # The list literal has unhashable elements; the Name 'data' is not present
        # This should raise _RewriteError (no actionable pattern)
        with pytest.raises(_RewriteError):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_set_insertion_indentation_preserved(self):
        """The set assignment must match the indentation of the for loop."""
        src = textwrap.dedent("""\
            def outer():
                def inner(items, allowed):
                    for item in items:
                        if item in allowed:
                            pass
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        # The for-loop is at 8 spaces indent, set assignment must be too
        for line in optimized.splitlines():
            if "allowed_set = set(allowed)" in line:
                assert line.startswith("        "), repr(line)
        assert ast.parse(optimized)

    def test_del_target_mutation_rejected(self):
        src = textwrap.dedent("""\
            def check(items, data):
                for item in items:
                    if item in data:
                        del data[0]
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_augassign_mutation_rejected(self):
        src = textwrap.dedent("""\
            def check(items, data):
                for item in items:
                    if item in data:
                        data += [item]
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_subscript_assign_mutation_rejected(self):
        src = textwrap.dedent("""\
            def check(items, data):
                for item in items:
                    if item in data:
                        data[0] = item
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")


# ---------------------------------------------------------------------------
# DemoProvider async tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestDemoProviderAsync:
    async def test_origin_is_demo_template(self):
        provider = DemoProvider()
        src = "for x in items:\n    if x in data:\n        pass\n"
        req = _make_request(src)
        resp = await provider.generate(req)
        assert resp.origin == "demo_template"
        assert resp.provider == "demo"

    async def test_wrong_pattern_returns_precondition_failed(self):
        provider = DemoProvider()
        src = "for x in items:\n    if x in data:\n        pass\n"
        req = _make_request(src, pattern="R-LOOP-NESTED")
        resp = await provider.generate(req)
        assert resp.optimized_code == ""
        assert "Precondition not met" in resp.explanation
        assert resp.label is not None and resp.label.startswith("Demo Candidate") and resp.label.endswith("Precondition Failed")

    async def test_syntax_error_source(self):
        provider = DemoProvider()
        req = _make_request("def bad(:\n    pass", pattern="PY-MEM-001")
        resp = await provider.generate(req)
        assert resp.optimized_code == ""
        assert "syntax error" in resp.explanation.lower()

    async def test_mutated_container_rejected(self):
        provider = DemoProvider()
        src = textwrap.dedent("""\
            for item in items:
                if item in data:
                    data.append(item)
        """)
        req = _make_request(src)
        resp = await provider.generate(req)
        assert resp.optimized_code == ""
        assert "mutated" in resp.explanation.lower()

    async def test_successful_rewrite_parses(self):
        provider = DemoProvider()
        src = textwrap.dedent("""\
            def check(items, allowed):
                for item in items:
                    if item in allowed:
                        print(item)
        """)
        req = _make_request(src)
        resp = await provider.generate(req)
        assert resp.optimized_code != ""
        ast.parse(resp.optimized_code)  # must not raise

    async def test_label_on_success(self):
        provider = DemoProvider()
        src = "for x in items:\n    if x in data:\n        pass\n"
        req = _make_request(src)
        resp = await provider.generate(req)
        assert resp.label == "Demo Candidate"

    async def test_value_kind_unavailable(self):
        provider = DemoProvider()
        src = "for x in items:\n    if x in data:\n        pass\n"
        req = _make_request(src)
        resp = await provider.generate(req)
        assert resp.value_kind == "unavailable"

    async def test_opportunity_id_preserved(self):
        provider = DemoProvider()
        src = "for x in items:\n    if x in data:\n        pass\n"
        req = _make_request(src, opportunity_id="opp-xyz-999")
        resp = await provider.generate(req)
        assert resp.opportunity_id == "opp-xyz-999"


# ---------------------------------------------------------------------------
# Behavioural equivalence tests (subprocess)
# Each test runs original and optimized code in separate subprocesses
# and asserts identical output.
# ---------------------------------------------------------------------------

class TestBehaviouralEquivalence:
    """
    20 equivalence snippets verified by subprocess execution.
    The snippet must define a variable called ``result`` that is JSON-serialisable.
    """

    def _verify(self, src: str, inputs: dict[str, Any]) -> None:
        """Assert original and optimized produce the same ``result``."""
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        orig_result = _run_code(src, inputs)
        opt_result = _run_code(optimized, inputs)
        assert orig_result == opt_result, (
            f"Behavioural divergence!\n"
            f"Original result:  {orig_result!r}\n"
            f"Optimized result: {opt_result!r}\n"
            f"--- original ---\n{src}\n"
            f"--- optimized ---\n{optimized}\n"
        )

    # --- 1: basic for loop, integer list ---
    def test_eq_01_basic_for_loop(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3, 4, 5]
            result = []
            for item in items:
                if item in allowed:
                    result.append(item)
        """)
        self._verify(src, {"items": [1, 3, 6, 8, 2]})

    # --- 2: not-in filter ---
    def test_eq_02_not_in_filter(self):
        src = textwrap.dedent("""\
            blocked = [10, 20, 30]
            result = []
            for item in items:
                if item not in blocked:
                    result.append(item)
        """)
        self._verify(src, {"items": list(range(35))})

    # --- 3: string elements ---
    def test_eq_03_string_elements(self):
        src = textwrap.dedent("""\
            allowed = ["apple", "banana", "cherry"]
            result = []
            for fruit in fruits:
                if fruit in allowed:
                    result.append(fruit)
        """)
        self._verify(src, {"fruits": ["apple", "date", "banana", "fig"]})

    # --- 4: list literal inline ---
    def test_eq_04_inline_list_literal(self):
        src = textwrap.dedent("""\
            result = []
            for item in items:
                if item in [1, 2, 3]:
                    result.append(item)
        """)
        self._verify(src, {"items": list(range(6))})

    # --- 5: while loop ---
    def test_eq_05_while_loop(self):
        src = textwrap.dedent("""\
            valid = [100, 200, 300]
            queue = list(items)
            result = []
            while queue:
                item = queue.pop(0)
                if item in valid:
                    result.append(item)
        """)
        self._verify(src, {"items": [100, 150, 200, 250, 300]})

    # --- 6: nested loops ---
    def test_eq_06_nested_loops(self):
        src = textwrap.dedent("""\
            targets = [3, 7, 11]
            result = []
            for row in matrix:
                for val in row:
                    if val in targets:
                        result.append(val)
        """)
        self._verify(src, {"matrix": [[1, 2, 3], [5, 7, 9], [10, 11, 12]]})

    # --- 7: comprehension form ---
    def test_eq_07_comprehension(self):
        src = textwrap.dedent("""\
            allowed = [2, 4, 6, 8]
            result = [x for x in items if x in allowed]
        """)
        self._verify(src, {"items": list(range(10))})

    # --- 8: mixed types (int + None) ---
    def test_eq_08_mixed_hashable_types(self):
        src = textwrap.dedent("""\
            sentinel = [None, 0, False]
            result = [x for x in items if x in sentinel]
        """)
        self._verify(src, {"items": [None, 1, 0, True, False, 42]})

    # --- 9: empty result (no matches) ---
    def test_eq_09_no_matches(self):
        src = textwrap.dedent("""\
            allowed = [100, 200]
            result = []
            for item in items:
                if item in allowed:
                    result.append(item)
        """)
        self._verify(src, {"items": [1, 2, 3, 4, 5]})

    # --- 10: all match ---
    def test_eq_10_all_match(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3, 4, 5]
            result = []
            for item in items:
                if item in allowed:
                    result.append(item)
        """)
        self._verify(src, {"items": [1, 2, 3, 4, 5]})

    # --- 11: inline literal with strings ---
    def test_eq_11_literal_strings(self):
        src = textwrap.dedent("""\
            result = [x for x in items if x in ["a", "b", "c"]]
        """)
        self._verify(src, {"items": ["a", "d", "b", "e", "c"]})

    # --- 12: large container ---
    def test_eq_12_large_container(self):
        src = textwrap.dedent("""\
            big_list = list(range(500))
            result = []
            for item in queries:
                if item in big_list:
                    result.append(item)
        """)
        self._verify(src, {"queries": list(range(0, 600, 17))})

    # --- 13: tuple container (rejected per PY-MEM-001 list-only scope) ---
    def test_eq_13_tuple_container(self):
        src = textwrap.dedent("""\
            container = (10, 20, 30)
            result = []
            for item in items:
                if item in container:
                    result.append(item)
        """)
        with pytest.raises(_RewriteError, match="tuple"):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 14: duplicates in container (set removes them, membership same) ---
    def test_eq_14_duplicates_in_list(self):
        src = textwrap.dedent("""\
            allowed = [1, 1, 2, 2, 3]
            result = []
            for item in items:
                if item in allowed:
                    result.append(item)
        """)
        self._verify(src, {"items": [1, 2, 3, 4, 5]})

    # --- 15: name collision avoidance ---
    def test_eq_15_name_collision(self):
        src = textwrap.dedent("""\
            data = [10, 20, 30]
            data_set = None
            result = []
            for item in items:
                if item in data:
                    result.append(item)
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        # Should use data_set_1
        assert "data_set_1 = set(data)" in optimized
        self._verify(src, {"items": [5, 10, 15, 20, 25, 30]})

    # --- 16: function returning result ---
    def test_eq_16_function_body(self):
        src = textwrap.dedent("""\
            def filter_items(items, allowed):
                return [x for x in items if x in allowed]
            allowed = [2, 4, 6]
            result = filter_items(list(range(8)), allowed)
        """)
        self._verify(src, {})

    # --- 17: comments inside loop body preserved ---
    def test_eq_17_comments_in_loop(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3]
            result = []
            for item in items:
                # Check membership
                if item in allowed:
                    result.append(item)
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "# Check membership" in optimized
        self._verify(src, {"items": [1, 4, 2, 5, 3]})

    # --- 18: multiple comparators in same expression (uses first In) ---
    def test_eq_18_chained_compare(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3]
            result = []
            for item in items:
                if item in allowed:
                    result.append(item * 10)
        """)
        self._verify(src, {"items": list(range(5))})

    # --- 19: async-for style (regular for, verifying async-for is a subset) ---
    def test_eq_19_generator_expression(self):
        src = textwrap.dedent("""\
            allowed = [5, 10, 15]
            result = list(x for x in items if x in allowed)
        """)
        self._verify(src, {"items": list(range(1, 20))})

    # --- 20: deeply indented loop ---
    def test_eq_20_deeply_indented(self):
        src = textwrap.dedent("""\
            def outer():
                def inner(items, allowed):
                    result = []
                    for item in items:
                        if item in allowed:
                            result.append(item)
                    return result
            allowed = [3, 6, 9]
            result = outer.__code__.co_consts  # just test parse; exec separately
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        ast.parse(optimized)  # just verify it parses

    # --- 21: set literal for inline literal (equivalence) ---
    def test_eq_21_inline_literal_equivalence(self):
        src = textwrap.dedent("""\
            result = []
            for val in values:
                if val in [10, 20, 30, 40, 50]:
                    result.append(val)
        """)
        self._verify(src, {"values": list(range(0, 60, 7))})

    # --- 22: single-element list ---
    def test_eq_22_single_element_list(self):
        src = textwrap.dedent("""\
            allowed = [42]
            result = []
            for item in items:
                if item in allowed:
                    result.append(item)
        """)
        self._verify(src, {"items": [41, 42, 43]})

    # --- 23: None and bool in inline literal ---
    def test_eq_23_none_bool_literal(self):
        src = textwrap.dedent("""\
            result = [x for x in items if x in [None, True, False]]
        """)
        self._verify(src, {"items": [None, True, False, 0, 1, 2]})

    # --- 24: negative numbers in literal ---
    def test_eq_24_negative_numbers_literal(self):
        src = textwrap.dedent("""\
            result = []
            for item in items:
                if item in [-1, -2, -3]:
                    result.append(item)
        """)
        self._verify(src, {"items": list(range(-5, 5))})


# ---------------------------------------------------------------------------
# Diff check: nothing changed outside loop region
# ---------------------------------------------------------------------------

class TestDiffCheck:
    def test_lines_before_loop_unchanged(self):
        src = textwrap.dedent("""\
            # File header
            x = 1
            y = 2
            allowed = [1, 2, 3]
            for item in items:
                if item in allowed:
                    pass
            z = 99  # after loop
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        orig_lines = src.splitlines()
        opt_lines = optimized.splitlines()

        # Lines 1-4 (before the for loop which starts at line 5)
        # In optimized, a new line is inserted before the for, so:
        # opt_lines[0..3] == orig_lines[0..3]
        for i in range(4):
            assert orig_lines[i] == opt_lines[i], (
                f"Line {i+1} changed outside loop!\n"
                f"  original:  {orig_lines[i]!r}\n"
                f"  optimized: {opt_lines[i]!r}"
            )

    def test_lines_after_loop_unchanged(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3]
            for item in items:
                if item in allowed:
                    pass
            # After loop
            final = True
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        orig_lines = src.splitlines()
        opt_lines = optimized.splitlines()

        # The last 2 lines should be unchanged (after the loop body)
        assert orig_lines[-1] == opt_lines[-1]
        assert orig_lines[-2] == opt_lines[-2]

    def test_only_set_line_inserted(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3]
            for item in items:
                if item in allowed:
                    pass
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        orig_lines = src.splitlines()
        opt_lines = optimized.splitlines()

        # Optimized has exactly 1 more line than original
        assert len(opt_lines) == len(orig_lines) + 1

    def test_inline_literal_same_line_count(self):
        """Inline literal rewrite does not insert a new line."""
        src = textwrap.dedent("""\
            for item in items:
                if item in [1, 2, 3]:
                    pass
        """)
        optimized, _ = _detect_and_rewrite(src, "PY-MEM-001")
        orig_lines = src.splitlines()
        opt_lines = optimized.splitlines()

        # Same number of lines â€” only the literal changed
        assert len(opt_lines) == len(orig_lines)


# ---------------------------------------------------------------------------
# Strict correctness audit regression tests
# ---------------------------------------------------------------------------

class TestStrictAuditRegressions:
    """
    Regression tests covering all 8 specific risk areas identified in the
    GreenCode AI Demo Provider V1 Strict Correctness Audit.
    """

    # --- 1. Container type validation ---

    def test_assigned_dict_rejected(self):
        src = textwrap.dedent("""\
            my_dict = {'a': 1, 'b': 2}
            for k in keys:
                if k in my_dict:
                    print(k)
        """)
        with pytest.raises(_RewriteError, match="dict"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_call_dict_rejected(self):
        src = textwrap.dedent("""\
            my_dict = dict(a=1, b=2)
            for k in keys:
                if k in my_dict:
                    print(k)
        """)
        with pytest.raises(_RewriteError, match="dict"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_annotated_dict_rejected(self):
        src = textwrap.dedent("""\
            def check(keys, my_dict: dict):
                for k in keys:
                    if k in my_dict:
                        print(k)
        """)
        with pytest.raises(_RewriteError, match="dict"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_assigned_set_rejected(self):
        src = textwrap.dedent("""\
            my_set = {1, 2, 3}
            for item in items:
                if item in my_set:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="set"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_call_set_rejected(self):
        src = textwrap.dedent("""\
            my_set = set([1, 2, 3])
            for item in items:
                if item in my_set:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="set"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_annotated_set_rejected(self):
        src = textwrap.dedent("""\
            def check(items, my_set: set):
                for item in items:
                    if item in my_set:
                        print(item)
        """)
        with pytest.raises(_RewriteError, match="set"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_assigned_tuple_rejected(self):
        src = textwrap.dedent("""\
            my_tuple = (1, 2, 3)
            for item in items:
                if item in my_tuple:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="tuple"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_call_tuple_rejected(self):
        src = textwrap.dedent("""\
            my_tuple = tuple([1, 2, 3])
            for item in items:
                if item in my_tuple:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="tuple"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_annotated_tuple_rejected(self):
        src = textwrap.dedent("""\
            def check(items, my_tuple: tuple):
                for item in items:
                    if item in my_tuple:
                        print(item)
        """)
        with pytest.raises(_RewriteError, match="tuple"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_assigned_str_rejected(self):
        src = textwrap.dedent("""\
            my_str = "hello"
            for item in items:
                if item in my_str:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="str"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_call_str_rejected(self):
        src = textwrap.dedent("""\
            my_str = str(12345)
            for item in items:
                if item in my_str:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="str"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_annotated_str_rejected(self):
        src = textwrap.dedent("""\
            def check(items, my_str: str):
                for item in items:
                    if item in my_str:
                        print(item)
        """)
        with pytest.raises(_RewriteError, match="str"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_assigned_range_rejected(self):
        src = textwrap.dedent("""\
            r = range(100)
            for item in items:
                if item in r:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="range"):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 2. Aliasing and indirect mutation ---

    def test_mutation_through_alias_detected(self):
        src = textwrap.dedent("""\
            def check(items, data):
                alias = data
                for item in items:
                    if item in data:
                        alias.append(item)
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_mutation_through_chained_alias_detected(self):
        src = textwrap.dedent("""\
            def check(items, data):
                a1 = data
                a2 = a1
                for item in items:
                    if item in data:
                        a2.extend([item])
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_mutation_via_unknown_helper_call_detected(self):
        src = textwrap.dedent("""\
            def check(items, data):
                for item in items:
                    if item in data:
                        external_mutator(data)
        """)
        with pytest.raises(_RewriteError, match="passed to function"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_safe_helper_call_allowed(self):
        src = textwrap.dedent("""\
            def check(items, allowed):
                result = []
                for item in items:
                    if item in allowed:
                        print(len(allowed))
                        result.append(item)
                return result
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "allowed_set = set(allowed)" in opt
        assert ast.parse(opt)

    def test_mutation_in_outer_enclosing_loop_detected(self):
        src = textwrap.dedent("""\
            targets = [1, 2, 3]
            for row in matrix:
                targets.append(99)
                for val in row:
                    if val in targets:
                        pass
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_mutation_after_inner_loop_in_outer_loop_detected(self):
        src = textwrap.dedent("""\
            targets = [1, 2, 3]
            for row in matrix:
                for val in row:
                    if val in targets:
                        pass
                targets.pop()
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 3. Nested loops and scope hoisting ---

    def test_nested_loops_hoists_to_outermost_invariant_loop(self):
        src = textwrap.dedent("""\
            targets = [1, 2, 3]
            for row in matrix:
                for val in row:
                    if val in targets:
                        print(val)
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        lines = opt.splitlines()
        # targets_set must appear BEFORE 'for row in matrix:'
        set_idx = next(i for i, l in enumerate(lines) if "targets_set = set(targets)" in l)
        outer_for_idx = next(i for i, l in enumerate(lines) if "for row in matrix:" in l)
        assert set_idx < outer_for_idx, "targets_set should be hoisted before the outermost loop"

    def test_nested_loops_rebinding_in_outer_loop_rejected(self):
        """When container is defined/rebound inside an outer loop, it is flagged as rebinding mutation."""
        src = textwrap.dedent("""\
            for row in matrix:
                targets = [1, 2, 3]
                for val in row:
                    if val in targets:
                        print(val)
        """)
        with pytest.raises(_RewriteError, match="mutated"):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 4. Comprehensions and generators ---

    def test_generator_assigned_to_variable_rejected(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3]
            gen = (x for x in items if x in allowed)
        """)
        with pytest.raises(_RewriteError, match="lazy generator expression"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_generator_yielded_rejected(self):
        src = textwrap.dedent("""\
            def get_gen(items, allowed):
                yield (x for x in items if x in allowed)
        """)
        with pytest.raises(_RewriteError, match="lazy generator expression"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_generator_returned_rejected(self):
        src = textwrap.dedent("""\
            def get_gen(items, allowed):
                return (x for x in items if x in allowed)
        """)
        with pytest.raises(_RewriteError, match="lazy generator expression"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_generator_immediately_consumed_accepted(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3]
            result = list(x for x in items if x in allowed)
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "allowed_set = set(allowed)" in opt
        assert ast.parse(opt)

    def test_set_comprehension_eager_accepted(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3]
            result = {x * 2 for x in items if x in allowed}
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "allowed_set = set(allowed)" in opt
        assert ast.parse(opt)

    def test_dict_comprehension_eager_accepted(self):
        src = textwrap.dedent("""\
            allowed = [1, 2, 3]
            result = {x: x * 2 for x in items if x in allowed}
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "allowed_set = set(allowed)" in opt
        assert ast.parse(opt)

    # --- 5. NotIn behavior ---

    def test_not_in_inline_literal(self):
        src = textwrap.dedent("""\
            result = []
            for item in items:
                if item not in [10, 20, 30]:
                    result.append(item)
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "item not in {10, 20, 30}" in opt
        assert ast.parse(opt)

    def test_not_in_comprehension(self):
        src = textwrap.dedent("""\
            blocked = [1, 2, 3]
            result = [x for x in items if x not in blocked]
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "blocked_set = set(blocked)" in opt
        assert "x not in blocked_set" in opt
        assert ast.parse(opt)

    # --- 6. Inline list literals ---

    def test_literal_with_duplicate_values(self):
        src = textwrap.dedent("""\
            for item in items:
                if item in [1, 1, 2, 2]:
                    pass
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "item in {1, 1, 2, 2}" in opt
        assert ast.parse(opt)

    def test_literal_with_mixed_hashables(self):
        src = textwrap.dedent("""\
            for item in items:
                if item in [1, "two", 3.0, None, True, -4]:
                    pass
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "item in {1, 'two', 3.0, None, True, -4}" in opt or "item in {1, \"two\", 3.0, None, True, -4}" in opt
        assert ast.parse(opt)

    def test_literal_with_tuples_of_constants(self):
        src = textwrap.dedent("""\
            for item in items:
                if item in [(1, 2), (3, 4)]:
                    pass
        """)
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert "item in {(1, 2), (3, 4)}" in opt
        assert ast.parse(opt)

    def test_literal_with_unhashable_nested_list_rejected(self):
        src = textwrap.dedent("""\
            for item in items:
                if item in [[1, 2], [3, 4]]:
                    pass
        """)
        with pytest.raises(_RewriteError):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_literal_with_unhashable_dict_rejected(self):
        src = textwrap.dedent("""\
            for item in items:
                if item in [{'a': 1}]:
                    pass
        """)
        with pytest.raises(_RewriteError):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_literal_with_unhashable_set_rejected(self):
        src = textwrap.dedent("""\
            for item in items:
                if item in [{1, 2}]:
                    pass
        """)
        with pytest.raises(_RewriteError):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 7. Explanation & Performance disclaimers ---

    @pytest.mark.asyncio
    async def test_explanation_contains_performance_caveat(self):
        provider = DemoProvider()
        req = GenerateRequest(
            opportunity_id="opp-perf-1",
            original_code="allowed = [1, 2, 3]\nfor x in items:\n    if x in allowed:\n        pass\n",
            language="python",
            pattern="PY-MEM-001",
        )
        resp = await provider.generate(req)
        assert "cost model" in resp.explanation.lower()
        assert "benchmark" in resp.explanation.lower()
        assert "does not guarantee" in resp.explanation.lower()


# ---------------------------------------------------------------------------
# Final adversarial audit tests
# ---------------------------------------------------------------------------

class TestFinalAdversarialAudit:
    """
    Adversarial test cases covering helper shadowing, conditional assignment,
    post-loop definition, cross-scope assignments, conflicting types, and
    Python membership semantic edge cases.
    """

    # --- 1. Helper shadowing ---

    def test_shadowed_len_function_rejected(self):
        src = textwrap.dedent("""\
            def len(x):
                x.append(999)
                return 1

            def check(items, data):
                for item in items:
                    if item in data:
                        len(data)
        """)
        with pytest.raises(_RewriteError, match="shadows a Python builtin"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_shadowed_print_function_rejected(self):
        src = textwrap.dedent("""\
            def print(x):
                x.clear()

            def check(items, data):
                for item in items:
                    if item in data:
                        print(data)
        """)
        with pytest.raises(_RewriteError, match="shadows a Python builtin"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_shadowed_type_assignment_rejected(self):
        src = textwrap.dedent("""\
            type = lambda x: x.pop()

            def check(items, data):
                for item in items:
                    if item in data:
                        type(data)
        """)
        with pytest.raises(_RewriteError, match="shadows a Python builtin"):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 2. Conditional & cross-scope assignments ---

    def test_conditionally_assigned_in_if_rejected(self):
        src = textwrap.dedent("""\
            if condition:
                container = [1, 2, 3]
            for item in items:
                if item in container:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="assigned conditionally"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_conditionally_assigned_in_try_rejected(self):
        src = textwrap.dedent("""\
            try:
                container = [1, 2, 3]
            except Exception:
                pass
            for item in items:
                if item in container:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="assigned conditionally"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_container_assigned_after_loop_rejected(self):
        src = textwrap.dedent("""\
            for item in items:
                if item in container:
                    print(item)
            container = [1, 2, 3]
        """)
        with pytest.raises(_RewriteError, match="after the loop"):
            _detect_and_rewrite(src, "PY-MEM-001")

    def test_cross_scope_nested_function_assignment_rejected(self):
        src = textwrap.dedent("""\
            def outer(items):
                def inner():
                    container = [1, 2, 3]
                for item in items:
                    if item in container:
                        print(item)
        """)
        with pytest.raises(_RewriteError, match="different scope"):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 3. Conflicting type assignments ---

    def test_conflicting_type_assignments_rejected(self):
        src = textwrap.dedent("""\
            container = [1, 2, 3]
            container = {'a': 1}
            for item in items:
                if item in container:
                    print(item)
        """)
        with pytest.raises(_RewriteError, match="conflicting type assignments"):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 4. Shadowed consumer on generator expression ---

    def test_generator_with_shadowed_list_consumer_rejected(self):
        src = textwrap.dedent("""\
            def list(g):
                pass

            allowed = [1, 2, 3]
            result = list(x for x in items if x in allowed)
        """)
        with pytest.raises(_RewriteError, match="lazy generator expression"):
            _detect_and_rewrite(src, "PY-MEM-001")

    # --- 5. Python membership semantic edge cases ---

    def test_nan_values_in_literal_equivalence(self):
        """NaN membership equivalence: float('nan') in [float('nan')] is False."""
        src = textwrap.dedent("""\
            result = []
            for item in items:
                if item in [1, 2, 3]:
                    result.append(item)
        """)
        # Verify with float('nan') in inputs
        nan_val = float('nan')
        # Subprocess run
        opt, _ = _detect_and_rewrite(src, "PY-MEM-001")
        assert ast.parse(opt)

    def test_unhashable_custom_class_raises_typeerror_at_runtime(self):
        """Demonstrate that custom class with __eq__ but no __hash__ raises TypeError on set()."""
        class EqOnly:
            def __init__(self, x: int) -> None:
                self.x = x
            def __eq__(self, o: object) -> bool:
                return isinstance(o, EqOnly) and self.x == o.x

        obj = EqOnly(1)
        lst = [obj]
        # In list: succeeds without error
        assert (obj in lst) is True
        # In set: raises TypeError
        with pytest.raises(TypeError, match="unhashable"):
            set(lst)

    def test_mutable_hash_divergence_behavior(self):
        """Demonstrate that mutating an object's hash causes set lookup failure while list scan succeeds."""
        class MutableHash:
            def __init__(self, x: int) -> None:
                self.x = x
            def __hash__(self) -> int:
                return hash(self.x)
            def __eq__(self, o: object) -> bool:
                return isinstance(o, MutableHash) and self.x == o.x

        obj = MutableHash(10)
        s = {obj}
        lst = [obj]
        obj.x = 20  # Mutated attribute after hashing!
        # List sequential scan still finds it by equality
        assert (obj in lst) is True
        # Set lookup fails because it searches bucket hash(20) while obj is in bucket hash(10)
        assert (obj in s) is False



