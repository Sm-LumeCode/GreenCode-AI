"""
Unit tests for PythonLanguageAdapter.
"""
import os
import tempfile
import pytest

from services.analysis.language_adapters.python_adapter import (
    PythonLanguageAdapter,
    SourceEncodingError,
)


def test_parse_valid_string():
    adapter = PythonLanguageAdapter()
    code = """def add(a, b):
    # Sum two numbers
    return a + b

class Math:
    def multiply(self, x, y):
        return x * y
"""
    parsed = adapter.parse_string(code)
    assert parsed.is_valid
    assert parsed.syntax_error is None
    assert len(parsed.functions) == 2  # add + Math.multiply
    assert len(parsed.classes) == 1

    fn_add = next(f for f in parsed.functions if f.name == "add")
    assert fn_add.qualified_name == "add"
    assert fn_add.range.start_line == 1
    assert "return a + b" in fn_add.snippet

    fn_mult = next(f for f in parsed.functions if f.name == "multiply")
    assert fn_mult.qualified_name == "Math.multiply"
    assert fn_mult.range.start_line == 6


def test_parse_syntax_error():
    adapter = PythonLanguageAdapter()
    invalid_code = "def broken(\n    return 42\n"
    parsed = adapter.parse_string(invalid_code)

    assert not parsed.is_valid
    assert parsed.syntax_error is not None
    assert parsed.syntax_error["line"] >= 1
    assert "message" in parsed.syntax_error


def test_cyclomatic_complexity_and_features():
    adapter = PythonLanguageAdapter()
    code = """def complex_logic(items):
    total = 0
    for x in items:
        if x > 10:
            if x % 2 == 0:
                total += x
        elif x < 0:
            total -= 1
    return total
"""
    parsed = adapter.parse_string(code)
    assert parsed.is_valid
    fn = parsed.functions[0]

    # Cyclomatic complexity: 1 (base) + 1 (for) + 1 (if) + 1 (if) + 1 (elif) = 5
    assert fn.cyclomatic_complexity == 5
    assert fn.loop_depth == 1
    assert not fn.has_nested_loops

    # Verify Member 1 feature vector serialization
    feat = fn.to_member1_feature_vector("test.py")
    assert feat.file_path == "test.py"
    assert feat.cyclomatic_complexity == 5
    assert feat.loop_depth == 1
    assert not feat.has_nested_loops
    assert not feat.has_unsafe_eval
    assert not feat.has_side_effects


def test_safety_markers_detection():
    adapter = PythonLanguageAdapter()
    code = """def risky_func(cmd):
    eval(cmd)
    with open("log.txt", "w") as f:
        f.write("done")
"""
    parsed = adapter.parse_string(code)
    assert parsed.is_valid
    fn = parsed.functions[0]
    assert fn.has_unsafe_eval is True
    assert fn.has_side_effects is True


def test_pep263_encoding_detection():
    adapter = PythonLanguageAdapter()

    # Create temporary file with declared latin-1 encoding
    with tempfile.NamedTemporaryFile("wb", suffix=".py", delete=False) as f:
        # PEP 263 header
        content = b"# -*- coding: latin-1 -*-\n# Comentario con acento: acci\xf3n\nx = 'espa\xf1ol'\n"
        f.write(content)
        temp_path = f.name

    try:
        parsed = adapter.parse_file(temp_path)
        assert parsed.is_valid
        assert parsed.encoding.lower() in ("latin-1", "iso-8859-1")
        assert "español" in parsed.source_text
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def test_unsupported_encoding_error():
    adapter = PythonLanguageAdapter()

    # Create temporary file with invalid bytes that violate declared UTF-8
    with tempfile.NamedTemporaryFile("wb", suffix=".py", delete=False) as f:
        # Declare utf-8 but write raw invalid byte 0xFF
        content = b"# -*- coding: utf-8 -*-\nx = b'\xff'\n\xff\xff"
        f.write(content)
        temp_path = f.name

    try:
        parsed = adapter.parse_file(temp_path)
        assert not parsed.is_valid
        assert parsed.encoding_error is not None
        assert "invalid byte sequences" in parsed.encoding_error.lower()
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

