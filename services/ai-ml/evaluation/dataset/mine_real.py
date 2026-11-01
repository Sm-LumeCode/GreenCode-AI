"""
AST Miner for Real Codebases (PY-MEM-001 Candidates).

Scans Python repositories using AST visitors to identify loop-plus-membership patterns.
Extracts target loop regions, surrounding context lines, and sets up human annotation
columns for 2 independent reviewers plus adjudication.
"""
from __future__ import annotations

import argparse
import ast
from pathlib import Path
from typing import Any, List, Optional
import pandas as pd


class LoopMembershipVisitor(ast.NodeVisitor):
    """
    AST visitor detecting loops and comprehensions containing membership tests (In / NotIn).
    """

    def __init__(self, source_lines: list[str], rel_path: str) -> None:
        self.source_lines = source_lines
        self.rel_path = rel_path
        self.matches: list[dict[str, Any]] = []

    def _check_membership_in_node(self, node: ast.AST) -> list[ast.Compare]:
        """Find Compare nodes using In or NotIn inside the given AST subtree."""
        comps: list[ast.Compare] = []
        for child in ast.walk(node):
            if isinstance(child, ast.Compare):
                if any(isinstance(op, (ast.In, ast.NotIn)) for op in child.ops):
                    comps.append(child)
        return comps

    def visit_For(self, node: ast.For) -> None:
        # Check membership comparisons in body and orelse
        comps: list[ast.Compare] = []
        for stmt in node.body + node.orelse:
            comps.extend(self._check_membership_in_node(stmt))

        if comps:
            self._record_match(node, comps, "for")
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        comps: list[ast.Compare] = []
        # Check test condition as well as body
        comps.extend(self._check_membership_in_node(node.test))
        for stmt in node.body + node.orelse:
            comps.extend(self._check_membership_in_node(stmt))

        if comps:
            self._record_match(node, comps, "while")
        self.generic_visit(node)

    def visit_ListComp(self, node: ast.ListComp) -> None:
        comps = self._check_membership_in_node(node)
        if comps:
            self._record_match(node, comps, "comprehension")
        self.generic_visit(node)

    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        comps = self._check_membership_in_node(node)
        if comps:
            self._record_match(node, comps, "generator")
        self.generic_visit(node)

    def _record_match(self, loop_node: ast.AST, comps: list[ast.Compare], loop_form: str) -> None:
        start_line = getattr(loop_node, "lineno", 1)
        end_line = getattr(loop_node, "end_lineno", start_line)

        # Slice target lines
        target_lines = self.source_lines[start_line - 1 : end_line]
        target_code = "\n".join(target_lines)

        # Extract context
        pre_start = max(0, start_line - 16)
        pre_lines = self.source_lines[pre_start : start_line - 1]
        surrounding_pre = "\n".join(pre_lines)

        post_end = min(len(self.source_lines), end_line + 15)
        post_lines = self.source_lines[end_line:post_end]
        surrounding_post = "\n".join(post_lines)

        # Extract comparator details from the first matching compare node
        primary_comp = comps[0]
        try:
            comp_expr = ast.unparse(primary_comp)
        except Exception:
            comp_expr = "<unparse_error>"

        container_repr = "<unknown>"
        if primary_comp.comparators:
            try:
                container_repr = ast.unparse(primary_comp.comparators[0])
            except Exception:
                container_repr = "<unparse_error>"

        self.matches.append({
            "file_path": self.rel_path,
            "start_line": start_line,
            "end_line": end_line,
            "loop_form": loop_form,
            "comparator_expr": comp_expr,
            "container_name": container_repr,
            "target_code": target_code,
            "surrounding_pre": surrounding_pre,
            "surrounding_post": surrounding_post,
            # Human annotation columns
            "annotator_1_safe": "",
            "annotator_1_worth": "",
            "annotator_1_notes": "",
            "annotator_2_safe": "",
            "annotator_2_worth": "",
            "annotator_2_notes": "",
            "adjudicated_label": "",
        })


def mine_repository(
    repo_root: Path,
    exclude_dirs: Optional[list[str]] = None,
) -> pd.DataFrame:
    """Scan a repository for loop-plus-membership candidate snippets."""
    if exclude_dirs is None:
        exclude_dirs = [".git", ".venv", "venv", "__pycache__", ".pytest_cache", "site-packages", "node_modules"]

    all_matches: list[dict[str, Any]] = []

    for py_file in repo_root.rglob("*.py"):
        # Check exclusion
        parts = py_file.parts
        if any(ex in parts for ex in exclude_dirs):
            continue

        try:
            content = py_file.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(content, filename=str(py_file))
        except (SyntaxError, UnicodeDecodeError):
            continue

        lines = content.splitlines()
        try:
            rel_path = str(py_file.relative_to(repo_root))
        except ValueError:
            rel_path = str(py_file)

        visitor = LoopMembershipVisitor(lines, rel_path)
        visitor.visit(tree)
        all_matches.extend(visitor.matches)

    df = pd.DataFrame(all_matches)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Mine loop-plus-membership candidates from Python code")
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path.cwd(),
        help="Repository root directory to scan",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).parent / "real_mined_candidates.csv",
        help="Target output CSV file",
    )
    args = parser.parse_args()

    print(f"Scanning repository at: {args.repo}...")
    df = mine_repository(args.repo)
    df.to_csv(args.output, index=False)
    print(f"Found {len(df)} candidate loop-plus-membership regions.")
    print(f"Saved annotation file to: {args.output}")


if __name__ == "__main__":
    main()

