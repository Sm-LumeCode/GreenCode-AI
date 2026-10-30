"""
Unit tests for ListToSetDetector and Conservative SafetyChecker.

Tests all required safety conditions:
- Valid safe local literal list
- Mutation inside loop
- Reassignment inside loop
- Unhashable elements
- Parameter origin (uncertain)
- Function call in loop passing collection (uncertain)
- Cost-benefit heuristic on tiny lists
"""
import pytest
from services.analysis.detectors.list_to_set_detector import ListToSetDetector
from services.analysis.language_adapters.python_adapter import PythonLanguageAdapter


def test_safe_local_literal_list(sample_safe_code):
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(sample_safe_code, file_path="safe_sample.py")
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.rule_id == "R-LOOP-LIST-MEMBERSHIP"
    assert finding.symbol == "filter_users"
    assert "101 in allowed_ids" in finding.snippet

    # Rigorous safety verification
    assert finding.safety.is_safe is True
    assert finding.safety.status == "safe"
    assert len(finding.safety.reasons) == 0
    assert len(finding.safety.assumptions) >= 1


def test_mutation_in_loop_is_unsafe(sample_mutated_in_loop_code):
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(sample_mutated_in_loop_code, file_path="mutated_sample.py")
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]

    # Must be marked UNSAFE
    assert finding.safety.is_safe is False
    assert finding.safety.status == "unsafe"
    assert any(".append()" in r for r in finding.safety.reasons)


def test_reassignment_in_loop_is_unsafe(sample_reassigned_in_loop_code):
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(sample_reassigned_in_loop_code, file_path="reassigned_sample.py")
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]

    assert finding.safety.is_safe is False
    assert finding.safety.status == "unsafe"
    assert any("reassigned" in r.lower() for r in finding.safety.reasons)


def test_unhashable_elements_is_unsafe(sample_unhashable_elements_code):
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(sample_unhashable_elements_code, file_path="unhashable_sample.py")
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]

    # Must be marked UNSAFE because elements are lists!
    assert finding.safety.is_safe is False
    assert finding.safety.status == "unsafe"
    assert any("unhashable" in r.lower() for r in finding.safety.reasons)


def test_parameter_origin_is_uncertain(sample_parameter_uncertain_code):
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(sample_parameter_uncertain_code, file_path="param_sample.py")
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]

    # Per the Uncertainty Principle: parameter cannot be proven safe statically!
    assert finding.safety.is_safe is False
    assert finding.safety.status == "uncertain"
    assert any("parameter" in r.lower() for r in finding.safety.reasons)
    assert any("Assumes all elements" in a for a in finding.safety.assumptions)


def test_function_call_in_loop_is_uncertain(sample_function_call_uncertain_code):
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(sample_function_call_uncertain_code, file_path="fn_call_sample.py")
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]

    # Passing collection to a function in loop means external code could mutate it!
    assert finding.safety.is_safe is False
    assert finding.safety.status == "uncertain"
    assert any("passed to a function call" in r.lower() for r in finding.safety.reasons)


def test_tiny_literal_cost_benefit_heuristic():
    code = """def check_tiny(items):
    modes = [1, 2]
    for x in items:
        if x in modes:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]

    # For tiny list (len <= 2), set construction cost may exceed benefit
    assert finding.safety.is_safe is False
    assert finding.safety.status == "uncertain"
    assert any("overhead of set() allocation" in r for r in finding.safety.reasons)


# --- Regression Tests for Reviewer Requirements ---


def test_alias_mutation_is_unsafe():
    code = """def process(items):
    allowed = [10, 20, 30, 40]
    alias = allowed
    alias.append(99)
    for x in items:
        if x in allowed:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "unsafe"
    assert any("alias" in r.lower() and "mutated" in r.lower() for r in finding.safety.reasons)


def test_alias_without_mutation_is_uncertain():
    code = """def process(items):
    allowed = [10, 20, 30, 40]
    alias = allowed
    for x in items:
        if x in allowed:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "uncertain"
    assert any("alias" in r.lower() for r in finding.safety.reasons)


def test_alias_escapes_via_function_call_is_uncertain():
    code = """def process(items):
    allowed = [10, 20, 30, 40]
    alias = allowed
    for x in items:
        helper(alias)
        if x in allowed:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "uncertain"
    assert any("alias" in r.lower() and "passed to a function call" in r.lower() for r in finding.safety.reasons)


def test_nested_unhashable_tuple_elements_is_unsafe():
    code = """def process(items):
    allowed = [(1, (2, [3, 4])), (5, 6)]
    for x in items:
        if x in allowed:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "unsafe"
    assert any("unhashable" in r.lower() for r in finding.safety.reasons)


def test_hashable_nested_tuple_is_safe():
    code = """def process(items):
    allowed = [(1, (2, 3)), (4, (5, 6)), (7, 8)]
    for x in items:
        if (1, (2, 3)) in allowed:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is True
    assert finding.safety.status == "safe"


def test_non_list_collections_are_skipped():
    # Sets, dicts, tuples, strings, ranges must NOT be flagged for list-to-set conversion
    code = """def check_collections(items):
    already_set = {10, 20, 30, 40}
    already_dict = {"a": 1, "b": 2, "c": 3}
    static_tuple = (10, 20, 30, 40)
    str_collection = "abcdefg"
    for x in items:
        if x in already_set:
            pass
        if x in already_dict:
            pass
        if x in static_tuple:
            pass
        if x in str_collection:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    # None of these should be flagged because none of them are lists!
    assert len(findings) == 0


def test_nested_functions_no_duplicate_findings():
    code = """def outer():
    def inner(items):
        allowed = [10, 20, 30, 40]
        for x in items:
            if x in allowed:
                pass
    return inner
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    # Exactly 1 finding for inner function, outer must not duplicate it
    assert len(findings) == 1
    assert findings[0].symbol in ("inner", "outer.inner")


def test_module_level_loops_alongside_functions():
    code = """# Top-level code
module_list = [10, 20, 30, 40]
for x in [1, 2, 3]:
    if x in module_list:
        pass

def func_scope(items):
    func_list = [100, 200, 300, 400]
    for y in items:
        if y in func_list:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 2
    symbols = {f.symbol for f in findings}
    assert symbols == {"<module>", "func_scope"}


def test_variable_defined_after_loop_is_not_treated_as_origin():
    code = """def process(items):
    for x in items:
        if x in target:
            pass
    target = [1, 2, 3, 4]
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    # The definition is AFTER the loop, so origin must NOT be literal_local
    assert finding.safety.status == "uncertain"
    assert finding.safety.is_safe is False
    assert any("global or non-local" in r.lower() or "origin" in r.lower() or "not statically proven" in r.lower() for r in finding.safety.reasons)


# --- Regression Tests for Lookup Candidate Hashability ---


def test_dynamic_variable_lookup_candidate_is_uncertain():
    """
    Dynamic variable lookup candidate (e.g. item in allowed) cannot be proven hashable
    statically; unhashable items raise TypeError in sets. Status must be 'uncertain'.
    """
    code = """def process(items):
    allowed = [10, 20, 30, 40]
    for item in items:
        if item in allowed:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "uncertain"
    assert any("lookup candidate" in r.lower() and "cannot be verified statically" in r.lower() for r in finding.safety.reasons)
    assert any("Assumes lookup candidate" in a for a in finding.safety.assumptions)


def test_dynamic_attribute_lookup_candidate_is_uncertain():
    """
    Dynamic attribute lookup candidate (e.g. user.id in allowed) is uncertain.
    """
    code = """def filter_users(users):
    allowed_ids = [101, 102, 103, 104, 105]
    for user in users:
        if user.id in allowed_ids:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "uncertain"
    assert any("lookup candidate" in r.lower() for r in finding.safety.reasons)


def test_statically_unhashable_lookup_candidate_is_unsafe():
    """
    Statically unhashable lookup candidate (e.g. [1, 2] in allowed) must be marked 'unsafe'.
    """
    code = """def check(items):
    allowed = [10, 20, 30, 40]
    for x in items:
        if [1, 2] in allowed:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "unsafe"
    assert any("unhashable" in r.lower() for r in finding.safety.reasons)


def test_statically_hashable_constant_lookup_candidate_is_safe():
    """
    Statically hashable constant literal lookup candidate (e.g. 42 in allowed) retains 'safe'.
    """
    code = """def check(items):
    allowed = [10, 20, 30, 40, 50]
    for x in items:
        if 42 in allowed:
            pass
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is True
    assert finding.safety.status == "safe"
    assert len(finding.safety.reasons) == 0


def test_annotated_alias_mutation_is_unsafe():
    """
    Annotated assignment alias: list = allowed followed by mutation inside the loop
    must be marked 'unsafe'.
    """
    code = """def process(items):
    allowed = [1, 2, 3, 4]
    alias: list = allowed

    for x in items:
        alias.append(5)
        if 1 in allowed:
            print(x)
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "unsafe"
    assert any("alias" in r.lower() and "mutated" in r.lower() for r in finding.safety.reasons)


def test_annotated_alias_without_mutation_is_uncertain():
    """
    Annotated assignment alias: list = allowed without mutation in the loop
    cannot be proven safe statically. Must be marked 'uncertain'.
    """
    code = """def process(items):
    allowed = [1, 2, 3, 4]
    alias: list = allowed

    for x in items:
        if 1 in allowed:
            print(x)
"""
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    detector = ListToSetDetector()
    findings = detector.detect(parsed)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.safety.is_safe is False
    assert finding.safety.status == "uncertain"
    assert any("alias" in r.lower() for r in finding.safety.reasons)




