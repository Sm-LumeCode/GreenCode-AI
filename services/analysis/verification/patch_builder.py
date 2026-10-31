"""
Patch Builder for GreenCode AI - Member 2 (Milestone 4).

Safely reconstructs a complete patched source file by splicing a function-level
or block-level optimization snippet into the original source file at a specified
line coordinate range.

Guarantees:
- Never modifies or overwrites original source code or files on disk.
- Preserves all surrounding code (imports, other functions, module-level statements).
- Preserves file newline conventions and formatting.
- Generates standard unified diff for code review and Member 3 diff views.
- Validates line-range boundary conditions and raises descriptive errors.
"""
from __future__ import annotations

import difflib
from typing import Optional, Tuple

from services.analysis.schemas import PatchCandidate, ReconstructedPatch


def _detect_newline(source: str) -> str:
    """Detects primary newline character in source string, defaulting to LF."""
    if "\r\n" in source:
        return "\r\n"
    return "\n"


def reconstruct_patch(candidate: PatchCandidate) -> ReconstructedPatch:
    """
    Splices candidate.optimized_snippet into candidate.original_source replacing
    lines candidate.start_line through candidate.end_line (inclusive, 1-based).

    Raises ValueError if line coordinates are out of bounds or invalid.
    """
    if candidate.start_line < 1:
        raise ValueError(f"start_line must be >= 1, got {candidate.start_line}")
    if candidate.end_line < candidate.start_line:
        raise ValueError(
            f"end_line ({candidate.end_line}) cannot be less than start_line ({candidate.start_line})"
        )

    orig_source = candidate.original_source
    newline = _detect_newline(orig_source)
    ends_with_newline = orig_source.endswith("\n") or orig_source.endswith("\r\n")

    # Split lines preserving line content without trailing line breaks
    orig_lines = orig_source.splitlines()
    total_lines = len(orig_lines)

    # Edge case: empty original source
    if total_lines == 0:
        if candidate.start_line != 1 or candidate.end_line != 1:
            raise ValueError("Cannot patch empty original source with non-line-1 coordinates.")
        snippet_lines = candidate.optimized_snippet.splitlines()
        patched_source = newline.join(snippet_lines)
        if ends_with_newline and patched_source:
            patched_source += newline
        return ReconstructedPatch(
            patched_source=patched_source,
            original_source=orig_source,
            original_fragment="",
            optimized_snippet=candidate.optimized_snippet,
            start_line=1,
            end_line=1,
            unified_diff=None,
        )

    if candidate.start_line > total_lines:
        raise ValueError(
            f"start_line ({candidate.start_line}) exceeds total line count ({total_lines}) of original source"
        )
    if candidate.end_line > total_lines:
        raise ValueError(
            f"end_line ({candidate.end_line}) exceeds total line count ({total_lines}) of original source"
        )

    # 1. Extract original fragment being replaced (1-based inclusive: start_line..end_line)
    start_idx = candidate.start_line - 1
    end_idx = candidate.end_line  # slicing is exclusive of end_idx
    fragment_lines = orig_lines[start_idx:end_idx]
    original_fragment = newline.join(fragment_lines)
    if ends_with_newline and fragment_lines:
        original_fragment += newline

    # 2. Extract surrounding code
    prefix_lines = orig_lines[:start_idx]
    suffix_lines = orig_lines[end_idx:]

    # 3. Prepare optimized snippet lines
    snippet_lines = candidate.optimized_snippet.splitlines()

    # 4. Splice together
    patched_lines = prefix_lines + snippet_lines + suffix_lines
    patched_source = newline.join(patched_lines)
    if ends_with_newline and patched_lines:
        patched_source += newline

    # 5. Generate standard unified diff
    diff_generator = difflib.unified_diff(
        orig_lines,
        patched_lines,
        fromfile=f"a/{candidate.file_path}",
        tofile=f"b/{candidate.file_path}",
        lineterm="",
    )
    diff_lines = list(diff_generator)
    unified_diff = "\n".join(diff_lines) if diff_lines else None

    return ReconstructedPatch(
        patched_source=patched_source,
        original_source=orig_source,
        original_fragment=original_fragment,
        optimized_snippet=candidate.optimized_snippet,
        start_line=candidate.start_line,
        end_line=candidate.end_line,
        unified_diff=unified_diff,
    )

