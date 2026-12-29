"""Shared helpers for the benchmark collector (standard library only)."""
import ast
import csv
import hashlib
import importlib.util
import platform
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmark_results"
PILOT = ["LTS_004", "NL_001", "NL_003", "LI_001", "LI_009", "RL_001"]  # NL_003 is the negative test
SOURCES = ("greencode_demo", "greencode_llm", "handwritten_reference", "no_candidate")


def metadata():
    with open(ROOT / "metadata" / "functions_metadata.csv", newline="", encoding="utf-8") as h:
        return {row["function_id"]: row for row in csv.DictReader(h)}


def all_function_ids():
    return list(metadata().keys())


def function_name(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    return next(n.name for n in tree.body if isinstance(n, ast.FunctionDef))


def load(path, name, tag):
    spec = importlib.util.spec_from_file_location(tag, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as h:
        return list(csv.DictReader(h))


def write_csv(path, rows, fields):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as h:
        writer = csv.DictWriter(h, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def cpu_information():
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()
