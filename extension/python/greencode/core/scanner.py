"""
Repository Scanner & Project Structure Graph Construction
"""

import os
from dataclasses import dataclass, field
from typing import Dict, List, Set, Any


@dataclass
class ProjectFile:
    filepath: str
    relative_path: str
    language: str
    file_size_bytes: int
    is_test_file: bool = False
    imports: List[str] = field(default_factory=list)


@dataclass
class RepositorySummary:
    root_path: str
    total_files: int
    languages: Dict[str, int]
    files: List[ProjectFile]
    project_layers: Dict[str, List[str]]
    dependency_graph: Dict[str, List[str]]


class RepositoryScanner:
    """Scans repository files, categorizes languages, and extracts project structure."""

    LANGUAGE_MAP = {
        ".py": "Python",
        ".js": "JavaScript",
        ".ts": "TypeScript",
        ".jsx": "JavaScript (React)",
        ".tsx": "TypeScript (React)",
        ".html": "HTML",
        ".css": "CSS",
        ".sql": "SQL",
        ".java": "Java",
        ".cs": "C#",
        ".cpp": "C++",
        ".c": "C",
        ".go": "Go",
        ".rs": "Rust",
        ".php": "PHP",
    }

    IGNORE_DIRS = {
        ".git",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        "venv",
        ".venv",
        "dist",
        "build",
        ".idea",
        ".vscode",
    }

    def scan(self, repo_path: str) -> RepositorySummary:
        abs_repo_path = os.path.abspath(repo_path)
        project_files: List[ProjectFile] = []
        language_counts: Dict[str, int] = {}
        project_layers = {
            "frontend": [],
            "backend": [],
            "database": [],
            "tests": [],
            "config_other": [],
        }
        dep_graph: Dict[str, List[str]] = {}

        for root, dirs, files in os.walk(abs_repo_path):
            # Prune ignored directories
            dirs[:] = [d for d in dirs if d not in self.IGNORE_DIRS]

            for file in files:
                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, abs_repo_path)
                ext = os.path.splitext(file)[1].lower()

                lang = self.LANGUAGE_MAP.get(ext, "Unknown/Other")
                if lang != "Unknown/Other":
                    language_counts[lang] = language_counts.get(lang, 0) + 1

                is_test = (
                    "test" in file.lower()
                    or "spec" in file.lower()
                    or "tests" in rel_path.lower()
                )

                size = os.path.getsize(full_path)
                pfile = ProjectFile(
                    filepath=full_path,
                    relative_path=rel_path,
                    language=lang,
                    file_size_bytes=size,
                    is_test_file=is_test,
                )
                project_files.append(pfile)

                # Classify into layers
                if is_test:
                    project_layers["tests"].append(rel_path)
                elif lang in ["JavaScript", "TypeScript", "HTML", "CSS", "JavaScript (React)", "TypeScript (React)"]:
                    project_layers["frontend"].append(rel_path)
                elif lang in ["Python", "Java", "C#", "Go", "Rust", "PHP"]:
                    project_layers["backend"].append(rel_path)
                elif lang == "SQL" or "schema" in rel_path.lower() or "migration" in rel_path.lower():
                    project_layers["database"].append(rel_path)
                else:
                    project_layers["config_other"].append(rel_path)

                # Basic dependency graph node
                dep_graph[rel_path] = []

        return RepositorySummary(
            root_path=abs_repo_path,
            total_files=len(project_files),
            languages=language_counts,
            files=project_files,
            project_layers=project_layers,
            dependency_graph=dep_graph,
        )
