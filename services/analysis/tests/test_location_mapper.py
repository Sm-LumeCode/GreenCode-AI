"""
Unit tests for CoordinateMapper.

Verifies accurate translation between Python AST positions (UTF-8 byte offsets computed
from decoded Unicode text) and VS Code LSP positions (0-based UTF-16 code unit offsets).

Includes regression tests for:
- PEP 263 Latin-1 encoded files where disk byte offsets differ from AST UTF-8 byte offsets
- UTF-8 files with multibyte Unicode characters
- Emojis (astral plane / surrogate pairs) before AST nodes
- Tab characters and CRLF/LF line endings
- Exact snippet extraction without byte corruption
"""
import ast
import os
import tempfile
import pytest

from services.analysis.language_adapters.python_adapter import PythonLanguageAdapter
from services.analysis.location_mapper.mapper import CoordinateMapper


def test_ascii_mapping():
    code = "x = 42\ny = 100\n"
    mapper = CoordinateMapper(code)

    # Line 1, byte offset 4 is '4' in 'x = 42'
    src_pos, vsc_pos = mapper.ast_to_vscode_position(1, 4)
    assert src_pos.line == 1
    assert src_pos.column == 5  # 1-based char
    assert vsc_pos.line == 0
    assert vsc_pos.character == 4  # 0-based UTF-16 code unit

    # Line 2, byte offset 0 is 'y'
    src_pos2, vsc_pos2 = mapper.ast_to_vscode_position(2, 0)
    assert src_pos2.line == 2
    assert src_pos2.column == 1
    assert vsc_pos2.line == 1
    assert vsc_pos2.character == 0


def test_multibyte_unicode():
    # 'é' is 2 bytes in UTF-8 (0xC3 0xA9), but 1 UTF-16 code unit
    # 'λ' is 2 bytes in UTF-8 (0xCE 0xBB), but 1 UTF-16 code unit
    code = 'name = "café"\nx = 1\n'
    mapper = CoordinateMapper(code)

    # In 'name = "café"', prefix:
    # 'name = "' -> 8 bytes
    # 'caf'      -> 3 bytes
    # 'é'        -> 2 bytes
    # '"'        -> 1 byte
    # Total bytes before '"': 8 + 3 + 2 = 13 bytes.
    # At byte 13, the trailing quote begins.
    src_pos, vsc_pos = mapper.ast_to_vscode_position(1, 13)
    # Character count: 'name = "café' has 12 characters -> column 13 (1-based)
    assert src_pos.column == 13
    # In UTF-16, 'name = "café' has 12 code units -> index 12 (0-based)
    assert vsc_pos.character == 12


def test_emoji_astral_plane_surrogate_pairs():
    # '🐍' is U+1F40D:
    # 4 bytes in UTF-8
    # 1 Unicode character
    # 2 UTF-16 code units (surrogate pair: 0xD83D 0xDC0D)
    code = 'msg = "🐍"\nx = 1\n'
    raw_bytes = code.encode("utf-8")
    mapper = CoordinateMapper(code, raw_bytes)

    # Parse AST to get exact AST col_offset for 'x'
    tree = ast.parse(code)
    # tree.body[1] is 'x = 1'
    x_node = tree.body[1]
    assert x_node.lineno == 2
    assert x_node.col_offset == 0

    # Let's inspect position right after the emoji on line 1:
    # 'msg = "' -> 7 bytes
    # '🐍'     -> 4 bytes
    # Total: 11 bytes in UTF-8
    src_pos, vsc_pos = mapper.ast_to_vscode_position(1, 11)

    # 1-based character column: len('msg = "🐍') + 1 = 8 + 1 = 9
    assert src_pos.column == 9

    # VS Code UTF-16 code unit offset:
    # 'msg = "' (7 code units) + '🐍' (2 code units) = 9 code units
    assert vsc_pos.character == 9


def test_tabs_handling():
    # '\t' is 1 byte in UTF-8 and 1 UTF-16 code unit
    code = "\t\tx = 1\n"
    mapper = CoordinateMapper(code)

    # Byte offset 2 is 'x'
    src_pos, vsc_pos = mapper.ast_to_vscode_position(1, 2)
    assert src_pos.column == 3  # 1-based: two tabs + 1
    assert vsc_pos.character == 2  # 0-based: index 2 in UTF-16


def test_crlf_vs_lf():
    # CRLF line endings
    crlf_code = "line1 = 10\r\nline2 = 20\r\n"
    mapper_crlf = CoordinateMapper(crlf_code)

    assert mapper_crlf.line_count == 2
    src_pos, vsc_pos = mapper_crlf.ast_to_vscode_position(2, 0)
    assert src_pos.line == 2
    assert vsc_pos.line == 1
    assert vsc_pos.character == 0

    # LF line endings
    lf_code = "line1 = 10\nline2 = 20\n"
    mapper_lf = CoordinateMapper(lf_code)
    assert mapper_lf.line_count == 2
    src_pos_lf, vsc_pos_lf = mapper_lf.ast_to_vscode_position(2, 0)
    assert src_pos_lf.line == 2
    assert vsc_pos_lf.line == 1
    assert vsc_pos_lf.character == 0


def test_snippet_extraction():
    code = 'def greet():\n    return "hello"\n'
    mapper = CoordinateMapper(code)

    tree = ast.parse(code)
    fn_node = tree.body[0]
    assert isinstance(fn_node, ast.FunctionDef)

    snippet = mapper.extract_node_snippet(fn_node)
    assert "def greet():" in snippet
    assert 'return "hello"' in snippet

    # Slice exact single token
    ret_stmt = fn_node.body[0]
    ret_snippet = mapper.extract_node_snippet(ret_stmt)
    assert ret_snippet == 'return "hello"'


# ─────────────────────────────────────────────────────────────
#  REGRESSION TESTS: PEP 263 Latin-1 vs AST UTF-8 Byte Offsets
# ─────────────────────────────────────────────────────────────

def test_latin1_pep263_file_with_accent_before_ast_node():
    """
    CRITICAL REGRESSION TEST:
    In a Latin-1 file, 'é' is 1 byte (0xE9) on disk.
    However, Python AST parses the decoded Unicode string and calculates
    col_offset as the UTF-8 byte offset (where 'é' is 2 bytes: 0xC3 0xA9).
    This test verifies that:
    1. The AST col_offset reflects the UTF-8 byte offset of the decoded text.
    2. CoordinateMapper accurately converts this to VS Code UTF-16 code units.
    3. Snippet extraction extracts the exact node text without byte corruption.
    """
    adapter = PythonLanguageAdapter()

    # Raw Latin-1 bytes:
    # Line 1: # -*- coding: latin-1 -*- (26 bytes)
    # Line 2: prefix = "caf\xe9"; target = 42\n
    # On disk in Latin-1, prefix = "caf\xe9"; has:
    # 9 ('prefix = "') + 3 ('caf') + 1 ('\xe9') + 3 ('"; ') = 16 bytes.
    # IN UTF-8 (what AST sees after decoding):
    # 'prefix = "café"; ' has:
    # 9 + 3 + 2 (UTF-8 'é') + 3 = 17 bytes!
    raw_content = b'# -*- coding: latin-1 -*-\nprefix = "caf\xe9"; target = 42\n'

    with tempfile.NamedTemporaryFile("wb", suffix=".py", delete=False) as f:
        f.write(raw_content)
        temp_path = f.name

    try:
        parsed = adapter.parse_file(temp_path)
        assert parsed.is_valid
        assert parsed.encoding.lower() in ("latin-1", "iso-8859-1")
        assert 'prefix = "café"' in parsed.source_text

        # Target node is the second statement on line 2 ('target = 42')
        tree = parsed.tree
        assert tree is not None
        target_stmt = tree.body[1]

        # Python AST reports col_offset = 18 (UTF-8 byte offset of decoded line)
        # Note: on disk in Latin-1, prefix was 17 bytes. In UTF-8, it is 18 bytes.
        assert target_stmt.col_offset == 18

        # Extract range and snippet using CoordinateMapper
        rng = parsed.mapper.extract_node_range(target_stmt)
        snippet = parsed.mapper.extract_node_snippet(target_stmt)

        # Snippet MUST be exactly 'target = 42' without leading/trailing corruption
        assert snippet == "target = 42"

        # VS Code position verification:
        # In 'prefix = "café"; ', there are 17 UTF-16 code units
        # So 0-based VS Code character offset must be 17!
        assert rng.vscode_start.line == 1  # 0-based line 2
        assert rng.vscode_start.character == 17

        # 1-based character column: 17 characters + 1 = 18
        assert rng.start_col == 18

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


def test_utf8_multibyte_greek_characters_before_ast_node():
    """
    Verifies that multibyte UTF-8 characters (e.g. Greek 'α', 'β', 'γ' - 2 bytes each in UTF-8)
    correctly map to VS Code UTF-16 code units and snippet extraction remains exact.
    """
    code = 'alpha = "αβγ"; finish = True\n'
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    assert parsed.is_valid

    tree = parsed.tree
    assert tree is not None
    finish_stmt = tree.body[1]

    # In 'alpha = "αβγ"; ':
    # 'alpha = "' -> 9 bytes
    # 'αβγ'      -> 6 bytes (2 bytes each in UTF-8)
    # '"; '      -> 3 bytes
    # Total UTF-8 bytes = 18 bytes.
    assert finish_stmt.col_offset == 18

    rng = parsed.mapper.extract_node_range(finish_stmt)
    snippet = parsed.mapper.extract_node_snippet(finish_stmt)

    assert snippet == "finish = True"

    # In UTF-16, 'alpha = "αβγ"; ' has 15 code units:
    # 9 + 3 + 3 = 15 code units.
    assert rng.vscode_start.character == 15
    assert rng.start_col == 16


def test_emoji_before_ast_node_exact_vscode_position():
    """
    Verifies that astral plane emojis (4 bytes in UTF-8, 2 code units in UTF-16)
    before an AST node produce exact VS Code coordinates and clean snippets.
    """
    code = 'icon = "🚀"; launch = True\n'
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    assert parsed.is_valid

    tree = parsed.tree
    assert tree is not None
    launch_stmt = tree.body[1]

    # In 'icon = "🚀"; ':
    # 'icon = "' -> 8 bytes
    # '🚀'       -> 4 bytes in UTF-8
    # '"; '      -> 3 bytes
    # Total UTF-8 bytes = 15 bytes.
    assert launch_stmt.col_offset == 15

    rng = parsed.mapper.extract_node_range(launch_stmt)
    snippet = parsed.mapper.extract_node_snippet(launch_stmt)

    assert snippet == "launch = True"

    # In UTF-16:
    # 'icon = "' -> 8 code units
    # '🚀'       -> 2 code units (surrogate pair)
    # '"; '      -> 3 code units
    # Total UTF-16 code units = 13 code units.
    assert rng.vscode_start.character == 13

    # In Unicode code points:
    # 'icon = "' -> 8 code points
    # '🚀'       -> 1 code point
    # '"; '      -> 3 code points
    # Total code points = 12. 1-based column = 13!
    assert rng.start_col == 13


def test_multiline_snippet_extraction_with_unicode():
    """
    Verifies that multiline functions with mixed Unicode characters
    are extracted completely and accurately without off-by-one errors.
    """
    code = '''def process_data(items):
    # Handle accented entries like café
    note = "café"
    for item in items:
        if item in note:
            return "🚀"
    return None
'''
    adapter = PythonLanguageAdapter()
    parsed = adapter.parse_string(code)
    assert parsed.is_valid

    fn = parsed.functions[0]
    snippet = fn.snippet

    assert snippet.startswith("def process_data(items):")
    assert 'note = "café"' in snippet
    assert 'return "🚀"' in snippet
    assert snippet.strip().endswith("return None")


def test_unicode_line_separator_does_not_break_python_line_numbers():
    """
    CRITICAL REGRESSION TEST:
    Unicode line separators (U+2028 LINE SEPARATOR, U+2029 PARAGRAPH SEPARATOR, \\x85 NEL)
    are treated by str.splitlines() as line breaks, BUT Python's source grammar and tokenizer
    do NOT treat them as newlines.
    This test verifies that CoordinateMapper splits strictly on LF/CRLF/CR,
    preserving exact parity with Python AST lineno.
    """
    code = 'text = "hello\u2028world"\nx = 42\n'
    mapper = CoordinateMapper(code)

    # Must be 2 lines according to Python, NOT 3 lines!
    assert mapper.line_count == 2
    assert "hello\u2028world" in mapper.lines_str[0]
    assert mapper.lines_str[1] == "x = 42\n"

    tree = ast.parse(code)
    x_node = tree.body[1]
    # AST reports x = 42 is on line 2
    assert x_node.lineno == 2

    # Map position for x
    src_pos, vsc_pos = mapper.ast_to_vscode_position(x_node.lineno, x_node.col_offset)
    assert src_pos.line == 2
    assert vsc_pos.line == 1  # 0-based line 2
    assert vsc_pos.character == 0


def test_invalid_utf8_byte_boundary_raises_value_error():
    """
    Verifies that slicing into the middle of a multibyte UTF-8 sequence
    raises a clean ValueError rather than silently producing replacement characters.
    """
    # 'é' is 2 bytes: 0xC3 (leading) 0xA9 (continuation: 0x80..0xBF)
    line = 'é = 1'
    mapper = CoordinateMapper(line)

    # Offset 1 is between 0xC3 and 0xA9 (inside the multibyte character)
    with pytest.raises(ValueError, match="Invalid UTF-8 byte boundary"):
        mapper.ast_to_vscode_position(1, 1)

    with pytest.raises(ValueError, match="Invalid UTF-8 byte boundary"):
        mapper._byte_offset_to_char_index(line, 1)

