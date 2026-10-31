"""
Source Coordinate Mapper for GreenCode AI.

Provides mathematically exact conversion between:
- Python AST positions (1-based lines, 0-based UTF-8 byte offsets computed from decoded text)
- VS Code / LSP positions (0-based lines, 0-based UTF-16 code-unit offsets)

Correctly accounts for:
- Python source newline conventions: splits strictly on LF (\n) and CRLF (\r\n),
  ignoring arbitrary Unicode line breaks (\u2028, \u2029, \x85) which Python treats as regular characters.
- UTF-8 byte boundaries: validates byte boundaries strictly instead of silently using replacement characters.
- PEP 263 source encodings (e.g. Latin-1 / ISO-8859-1): AST offsets are defined on the
  UTF-8 representation of the *decoded* Unicode source line, NOT on the file's raw bytes on disk.
- Multibyte Unicode characters (2, 3, and 4-byte UTF-8 sequences)
- Astral plane / supplementary characters (emojis, surrogate pairs in UTF-16)
- Tab characters (\t)
"""
from __future__ import annotations

import ast
import re
from typing import List, Optional, Tuple
from services.analysis.schemas import SourcePosition, SourceRange, VSCodePosition

# Python source line breaks are strictly \r\n, \r, or \n.
# We do not treat Unicode separators (\u2028, \u2029, \x85) as newlines,
# keeping line counts in exact parity with Python's tokenizer and AST parser.
_LINE_BREAK_REGEX = re.compile(r"(\r\n|\r|\n)")


def _split_python_lines(text: str) -> List[str]:
    """
    Splits source text strictly following Python's newline conventions (\\r\\n, \\n, \\r).
    Preserves trailing delimiters on each line (equivalent to keepends=True).
    """
    if not text:
        return []
    tokens = _LINE_BREAK_REGEX.split(text)
    lines: List[str] = []
    i = 0
    while i < len(tokens):
        chunk = tokens[i]
        if i + 1 < len(tokens):
            delimiter = tokens[i + 1]
            lines.append(chunk + delimiter)
            i += 2
        else:
            if chunk:  # Trailing line without newline
                lines.append(chunk)
            i += 1
    return lines


class CoordinateMapper:
    """
    Translates positions and extracts source snippets from decoded Unicode text.
    Handles encoding differences by projecting decoded Unicode lines into UTF-8
    for exact alignment with Python's AST parser offsets.
    """

    def __init__(
        self,
        source_text: str,
        source_bytes: Optional[bytes] = None,
        encoding: str = "utf-8",
    ) -> None:
        self.source_text = source_text
        self.encoding = encoding
        self.source_bytes = source_bytes

        # Split preserving line breaks strictly according to Python's newline grammar
        self.lines_str = _split_python_lines(source_text)

    @property
    def line_count(self) -> int:
        return len(self.lines_str)

    def _byte_offset_to_char_index(self, line_str: str, utf8_byte_offset: int) -> int:
        """
        Converts a UTF-8 byte offset into a Unicode character index (code point count)
        for a given decoded Unicode line.
        Validates UTF-8 byte boundaries strictly instead of silently replacing invalid offsets.
        """
        line_utf8 = line_str.encode("utf-8")
        clamped_offset = max(0, min(utf8_byte_offset, len(line_utf8)))

        # Validate that offset does not fall in the middle of a multibyte UTF-8 sequence
        if clamped_offset < len(line_utf8):
            next_byte = line_utf8[clamped_offset]
            if 0x80 <= next_byte <= 0xBF:
                raise ValueError(
                    f"Invalid UTF-8 byte boundary: offset {utf8_byte_offset} falls inside "
                    f"a multibyte sequence in line"
                )

        prefix_utf8 = line_utf8[:clamped_offset]
        prefix_str = prefix_utf8.decode("utf-8", errors="strict")
        return len(prefix_str)

    def ast_to_vscode_position(
        self, lineno_1based: int, utf8_byte_offset: int
    ) -> Tuple[SourcePosition, VSCodePosition]:
        """
        Converts a 1-based AST line and 0-based UTF-8 byte offset into:
        - SourcePosition (1-based line, 1-based Unicode character column)
        - VSCodePosition (0-based line, 0-based UTF-16 code unit offset)

        Python's AST parser defines col_offset as the UTF-8 byte offset into the
        *decoded* line. Therefore, we project the decoded line into UTF-8 to calculate
        the exact prefix, then compute UTF-16 code units for VS Code.
        """
        line_idx = max(0, lineno_1based - 1)

        if not self.lines_str or line_idx >= len(self.lines_str):
            return (
                SourcePosition(line=lineno_1based, column=1),
                VSCodePosition(line=line_idx, character=0),
            )

        line_str = self.lines_str[line_idx]
        line_utf8 = line_str.encode("utf-8")
        clamped_byte_offset = max(0, min(utf8_byte_offset, len(line_utf8)))

        # Validate that the byte offset does not slice into a continuation byte
        if clamped_byte_offset < len(line_utf8):
            next_byte = line_utf8[clamped_byte_offset]
            if 0x80 <= next_byte <= 0xBF:
                raise ValueError(
                    f"Invalid UTF-8 byte boundary: offset {utf8_byte_offset} falls within "
                    f"a multibyte sequence on line {lineno_1based}"
                )

        prefix_bytes = line_utf8[:clamped_byte_offset]
        prefix_str = prefix_bytes.decode("utf-8", errors="strict")

        # In UTF-16 (VS Code / JavaScript), characters outside BMP (U+10000..U+10FFFF)
        # require 2 code units (surrogate pairs).
        utf16_code_units = len(prefix_str.encode("utf-16-le")) // 2

        # 1-based Unicode code point column
        unicode_col_1based = len(prefix_str) + 1

        source_pos = SourcePosition(line=lineno_1based, column=unicode_col_1based)
        vscode_pos = VSCodePosition(line=line_idx, character=utf16_code_units)
        return source_pos, vscode_pos

    def build_source_range(
        self,
        start_lineno: int,
        start_col_offset: int,
        end_lineno: Optional[int] = None,
        end_col_offset: Optional[int] = None,
    ) -> SourceRange:
        """
        Builds a comprehensive SourceRange from AST offsets.
        """
        if end_lineno is None:
            end_lineno = start_lineno
        if end_col_offset is None:
            line_idx = max(0, end_lineno - 1)
            if line_idx < len(self.lines_str):
                line_str = self.lines_str[line_idx]
                end_col_offset = len(line_str.rstrip("\r\n").encode("utf-8"))
            else:
                end_col_offset = start_col_offset

        src_start, vsc_start = self.ast_to_vscode_position(start_lineno, start_col_offset)
        src_end, vsc_end = self.ast_to_vscode_position(end_lineno, end_col_offset)

        return SourceRange(
            start_line=src_start.line,
            start_col=src_start.column,
            end_line=src_end.line,
            end_col=src_end.column,
            vscode_start=vsc_start,
            vscode_end=vsc_end,
        )

    def extract_node_range(self, node: ast.AST) -> SourceRange:
        """Extracts SourceRange from any AST node carrying line/col attributes."""
        start_line = getattr(node, "lineno", 1)
        start_col = getattr(node, "col_offset", 0)
        end_line = getattr(node, "end_lineno", start_line)
        end_col = getattr(node, "end_col_offset", None)
        return self.build_source_range(start_line, start_col, end_line, end_col)

    def extract_snippet(
        self,
        start_lineno: int,
        start_col_offset: int,
        end_lineno: int,
        end_col_offset: int,
    ) -> str:
        """
        Extracts exact source code slice between AST byte offsets directly from
        the decoded Unicode source text.
        Guarantees that non-UTF-8 encodings (e.g. Latin-1) are never corrupted by
        mismatched byte slicing.
        """
        if not self.lines_str:
            return ""

        start_idx = max(0, start_lineno - 1)
        end_idx = max(0, end_lineno - 1)

        if start_idx >= len(self.lines_str):
            return ""

        if start_idx == end_idx:
            line_str = self.lines_str[start_idx]
            char_start = self._byte_offset_to_char_index(line_str, start_col_offset)
            char_end = self._byte_offset_to_char_index(line_str, end_col_offset)
            return line_str[char_start:char_end]

        # Multiline slice across decoded Unicode lines
        parts = []
        first_line = self.lines_str[start_idx]
        char_start = self._byte_offset_to_char_index(first_line, start_col_offset)
        parts.append(first_line[char_start:])

        for mid in range(start_idx + 1, min(end_idx, len(self.lines_str))):
            parts.append(self.lines_str[mid])

        if end_idx < len(self.lines_str):
            last_line = self.lines_str[end_idx]
            char_end = self._byte_offset_to_char_index(last_line, end_col_offset)
            parts.append(last_line[:char_end])

        return "".join(parts)

    def extract_node_snippet(self, node: ast.AST) -> str:
        """Extracts snippet for a given AST node."""
        start_line = getattr(node, "lineno", 1)
        start_col = getattr(node, "col_offset", 0)
        end_line = getattr(node, "end_lineno", start_line)
        end_col = getattr(node, "end_col_offset", None)
        if end_col is None:
            line_idx = max(0, end_line - 1)
            if line_idx < len(self.lines_str):
                end_col = len(self.lines_str[line_idx].rstrip("\r\n").encode("utf-8"))
            else:
                end_col = start_col
        return self.extract_snippet(start_line, start_col, end_line, end_col)
