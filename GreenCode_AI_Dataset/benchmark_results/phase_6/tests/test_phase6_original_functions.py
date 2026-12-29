"""Unit, edge-case, and determinism tests for all 40 Phase 6 original functions."""
import ast
import csv
import importlib.util
import pathlib
import random
import sys
import unittest

BASE = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\benchmark_results\phase_6")
META_CSV = BASE / "metadata" / "functions_metadata_phase6.csv"
sys.path.insert(0, str(BASE / "scripts"))
from specs_phase6 import SPECS_PHASE6


def load_func(fid):
    with META_CSV.open(encoding="utf-8") as f:
        rows = {r["function_id"]: r for r in csv.DictReader(f)}
    p = BASE / rows[fid]["filename"]
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tree = ast.parse(p.read_text(encoding="utf-8"))
    for n in tree.body:
        if isinstance(n, ast.FunctionDef):
            return getattr(mod, n.name)
    raise AssertionError(fid)


class TestPhase6Originals(unittest.TestCase):
    def test_40_unique_ids_and_no_overlap_with_existing_80(self):
        with META_CSV.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 40)
        p6_names = set()
        for r in rows:
            p = BASE / r["filename"]
            tree = ast.parse(p.read_text(encoding="utf-8"))
            self.assertIsNotNone(ast.get_docstring(tree), r["function_id"])
            fns = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
            self.assertEqual(len(fns), 1)
            p6_names.add(fns[0])
        self.assertEqual(len(p6_names), 40)

        existing = set()
        for base, mp in [
            (r"D:\GreenCode-AI\GreenCode_AI_Dataset", r"D:\GreenCode-AI\GreenCode_AI_Dataset\metadata\functions_metadata.csv"),
            (r"D:\GreenCode-AI\GreenCode_AI_Dataset\benchmark_results\phase_4", r"D:\GreenCode-AI\GreenCode_AI_Dataset\benchmark_results\phase_4\metadata\functions_metadata_phase4.csv"),
        ]:
            with open(mp, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    t = ast.parse((pathlib.Path(base) / r["filename"]).read_text(encoding="utf-8"))
                    for n in t.body:
                        if isinstance(n, ast.FunctionDef):
                            existing.add(n.name)
        self.assertEqual(p6_names & existing, set())

    def test_workloads_deterministic(self):
        for fid, spec in SPECS_PHASE6.items():
            fn = load_func(fid)
            size, _ = spec["workloads"][0]
            a1 = spec["build"](size, random.Random(7))
            a2 = spec["build"](size, random.Random(7))
            self.assertEqual(a1, a2, fid)
            self.assertEqual(fn(*a1), fn(*a2), fid)


if __name__ == "__main__":
    unittest.main()
