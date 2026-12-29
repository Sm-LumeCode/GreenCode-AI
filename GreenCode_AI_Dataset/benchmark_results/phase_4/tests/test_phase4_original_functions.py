"""Unit, edge-case, adversarial, and determinism tests for all 40 Phase 4 original functions."""
import ast
import csv
import importlib.util
import pathlib
import random
import sys
import unittest

BASE = pathlib.Path(r"D:\GreenCode-AI\GreenCode_AI_Dataset\benchmark_results\phase_4")
META_CSV = BASE / "metadata" / "functions_metadata_phase4.csv"
sys.path.insert(0, str(BASE / "scripts"))
from specs_phase4 import SPECS_PHASE4


def load_module(rel_path):
    path = BASE / rel_path
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_func(fid):
    rows = {r["function_id"]: r for r in csv.DictReader(META_CSV.open(encoding="utf-8"))}
    row = rows[fid]
    mod = load_module(row["filename"])
    tree = ast.parse((BASE / row["filename"]).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            return getattr(mod, node.name)
    raise AssertionError(f"No function in {row['filename']}")


class TestPhase4MetadataAndWorkloads(unittest.TestCase):
    def test_40_ids_unique_and_have_docstrings(self):
        rows = list(csv.DictReader(META_CSV.open(encoding="utf-8")))
        self.assertEqual(len(rows), 40)
        ids = [r["function_id"] for r in rows]
        self.assertEqual(len(set(ids)), 40)
        expected = (
            [f"LTS_{i:03d}" for i in range(11, 21)]
            + [f"NL_{i:03d}" for i in range(11, 21)]
            + [f"LI_{i:03d}" for i in range(11, 21)]
            + [f"RL_{i:03d}" for i in range(11, 21)]
        )
        self.assertEqual(ids, expected)
        names = []
        for r in rows:
            p = BASE / r["filename"]
            self.assertTrue(p.exists(), f"Missing {p}")
            tree = ast.parse(p.read_text(encoding="utf-8"))
            self.assertIsNotNone(ast.get_docstring(tree), f"Missing docstring in {p}")
            fn_defs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
            self.assertEqual(len(fn_defs), 1, f"Expected 1 function in {p}")
            names.append(fn_defs[0])
        self.assertEqual(len(set(names)), 40, "Duplicate function names detected")

    def test_all_40_workloads_deterministic(self):
        self.assertEqual(set(SPECS_PHASE4.keys()), {
            f"{p}_{i:03d}" for p in ("LTS", "NL", "LI", "RL") for i in range(11, 21)
        })
        for fid, spec in SPECS_PHASE4.items():
            fn = load_func(fid)
            self.assertEqual(len(spec["workloads"]), 3, fid)
            size, _ = spec["workloads"][0]
            a1 = spec["build"](size, random.Random(42))
            a2 = spec["build"](size, random.Random(42))
            self.assertEqual(a1, a2, f"Non-deterministic builder for {fid}")
            self.assertEqual(fn(*a1), fn(*a2), f"Non-deterministic output for {fid}")


class TestPhase4ListToSet(unittest.TestCase):
    def test_lts_011(self):
        f = load_func("LTS_011")
        self.assertEqual(f("hi @Alice, @bot! @alice @ @BOB.", ["bot"]), ["alice", "alice", "bob"])
        self.assertEqual(f("", ["a"]), [])

    def test_lts_012(self):
        f = load_func("LTS_012")
        self.assertEqual(f(["a", "b"], ["a", "b", "c"]), {"valid": True, "unknown": []})
        self.assertEqual(f(["a", "x", "x"], ["a"]), {"valid": False, "unknown": ["x", "x"]})
        self.assertEqual(f([], []), {"valid": True, "unknown": []})

    def test_lts_013(self):
        f = load_func("LTS_013")
        self.assertEqual(
            f(["https://x/a.EXE?q=1", "https://x/noext", "https://x/b.png#h"], [".exe"]),
            ["https://x/noext", "https://x/b.png#h"],
        )

    def test_lts_014(self):
        f = load_func("LTS_014")
        recs = [{"id": "1"}, {"id": "2"}, {"id": "1"}]
        self.assertEqual(f(recs, ["1"]), ([{"id": "2"}], [{"id": "1"}, {"id": "1"}]))
        with self.assertRaises(KeyError):
            f([{}], ["1"])

    def test_lts_015(self):
        f = load_func("LTS_015")
        self.assertEqual(f({"a": ["b"], "b": ["a"]}, "a"), ("a", True))
        self.assertEqual(f({"a": ["b"], "b": []}, "a"), (None, False))
        self.assertEqual(f({"a": ["a"]}, "a"), ("a", True))
        self.assertEqual(f({}, "missing"), (None, False))

    def test_lts_016(self):
        f = load_func("LTS_016")
        self.assertTrue(f(["guest", "admin"], ["admin", "owner"]))
        self.assertFalse(f(["Admin"], ["admin"]))
        self.assertFalse(f([], ["admin"]))

    def test_lts_017(self):
        f = load_func("LTS_017")
        self.assertEqual(f(["a", "b", "a", "c"], ["c", "a"]), ["a", "a", "c"])
        self.assertEqual(f([], ["a"]), [])

    def test_lts_018(self):
        f = load_func("LTS_018")
        self.assertEqual(f(["a", "b", "a", "b"], 2, [("b", "a")]), 1)
        self.assertEqual(f(["a"], 2, []), 0)
        with self.assertRaises(ValueError):
            f(["a"], 0, [])

    def test_lts_019(self):
        f = load_func("LTS_019")
        self.assertEqual(f(["9", "10", "11"], ["9"]), "10")
        self.assertIsNone(f(["9"], ["9"]))
        self.assertIsNone(f([], []))

    def test_lts_020(self):
        f = load_func("LTS_020")
        self.assertEqual(f(["a", "b", "a", "c", "b"]), ["a", "c", "b"])
        self.assertEqual(f([]), [])


class TestPhase4NestedLoops(unittest.TestCase):
    def test_nl_011(self):
        f = load_func("NL_011")
        inv = [{"id": "i1", "vendor": "v", "amount": 10}, {"id": "i2", "vendor": "v", "amount": 20}]
        pay = [{"ref": "p1", "vendor": "v", "amount": 10}, {"ref": "p2", "vendor": "v", "amount": 10}]
        self.assertEqual(f(inv, pay), [("i1", "p1"), ("i2", None)])

    def test_nl_012(self):
        f = load_func("NL_012")
        self.assertEqual(f([1, 2, 3, 4], 2), [1, 3, 5, 7])
        self.assertEqual(f([], 2), [])
        with self.assertRaises(ValueError):
            f([1], 0)

    def test_nl_013(self):
        f = load_func("NL_013")
        self.assertEqual(f(["ab", "ba", "aabb", "cd"]), 3)
        self.assertEqual(f(["a"]), 0)

    def test_nl_014_clarified(self):
        f = load_func("NL_014")
        # window=2, threshold=2 (strictly greater than 2)
        self.assertEqual(f([1, 2, 3, 2, 5], 2, 2), [0, 0, 1, 1, 1])
        self.assertEqual(f([2, 2, 2], 3, 2), [0, 0, 0])
        self.assertEqual(f([], 2, 0), [])
        with self.assertRaises(ValueError):
            f([1], 0, 0)

    def test_nl_015(self):
        f = load_func("NL_015")
        self.assertFalse(f([(0, 0, 1, 1), (1, 0, 2, 1)]))  # touching edge
        self.assertTrue(f([(0, 0, 2, 2), (1, 1, 3, 3)]))
        self.assertFalse(f([(0, 0, 1, 1)]))

    def test_nl_016(self):
        f = load_func("NL_016")
        s = [{"sku": "A", "qty": 2}, {"sku": "B", "qty": 1}]
        z = [{"sku": "A", "zone": "Z1"}, {"sku": "A", "zone": "Z2"}]
        self.assertEqual(f(s, z), [("A", 2, "Z1"), ("B", 1, "UNASSIGNED")])

    def test_nl_017(self):
        f = load_func("NL_017")
        self.assertEqual(f([("u", "1"), ("v", "2"), ("u", "1"), ("v", "2")]), ("u", "1"))
        self.assertIsNone(f([("u", "1")]))

    def test_nl_018(self):
        f = load_func("NL_018")
        self.assertEqual(f([10, 20, 20, 5]), [2, 0, 0, 3])
        self.assertEqual(f([]), [])

    def test_nl_019(self):
        f = load_func("NL_019")
        inp = [(5, 7), (1, 3), (3, 4), (10, 12)]
        self.assertEqual(f(inp), [(1, 4), (5, 7), (10, 12)])
        self.assertEqual(inp, [(5, 7), (1, 3), (3, 4), (10, 12)])  # no mutation
        self.assertEqual(f([]), [])

    def test_nl_020_clarified(self):
        f = load_func("NL_020")
        words = ["flower", "flow", "flight", "dog"]
        self.assertEqual(f(words, ["fl", "flo", "z", "fl", ""]), {"fl": "fl", "flo": "flow", "z": "", "": ""})
        self.assertEqual(f([], ["a"]), {"a": ""})


class TestPhase4LoopInvariant(unittest.TestCase):
    def test_li_011(self):
        f = load_func("LI_011")
        self.assertEqual(f([]), [])
        self.assertEqual(f([5, 5, 5]), [0.0, 0.0, 0.0])
        self.assertEqual(f([0, 2]), [-1.0, 1.0])

    def test_li_012(self):
        f = load_func("LI_012")
        self.assertEqual(f([], {}, "missing"), [])
        self.assertEqual(f([100], {"tiers": {"g": {"discount": 0.2}}}, "g"), [80.0])

    def test_li_013(self):
        f = load_func("LI_013")
        self.assertEqual(f(["/a", "b"], " HTTP://EX.COM/// "), ["http://ex.com/a", "http://ex.com/b"])

    def test_li_014(self):
        f = load_func("LI_014")
        self.assertEqual(f([], {}), [])
        self.assertEqual(f([2], {"gain": 3, "scale": 0.5, "offset": 1}), [4.0])

    def test_li_015_clarified(self):
        f = load_func("LI_015")
        self.assertEqual(f([], r"\d+", [".py"]), [])
        self.assertEqual(f(["a1.py", "a1.txt", "ab.py"], r"\d+", [".py"]), ["a1.py"])
        self.assertEqual(f(["a1.py"], r"\d+", []), [])

    def test_li_016(self):
        f = load_func("LI_016")
        self.assertEqual(f([], "bad"), [])
        self.assertEqual(f(["2025-01-01", "2025-01-02"], "2025-01-01"), ["2025-01-02"])

    def test_li_017(self):
        f = load_func("LI_017")
        self.assertEqual(f([], [0, 0]), [])
        self.assertEqual(f([[10, 20]], [1, 1]), [15.0])
        with self.assertRaises(ZeroDivisionError):
            f([[1, 2]], [0, 0])

    def test_li_018(self):
        import math
        f = load_func("LI_018")
        self.assertEqual(f([(1.0, 0.0)], math.pi / 2), [(0.0, 1.0)])
        self.assertEqual(f([], 1.0), [])

    def test_li_019_clarified(self):
        f = load_func("LI_019")
        eps = [{"path": "/a", "headers": {"Accept": "text/plain", "accept": "xml"}}]
        out = f(eps, {"Accept": "json", "X": "1"}, {"X": "2"})
        self.assertEqual(out, ["/a|Accept:text/plain;X:2;accept:xml"])
        self.assertEqual(f([], {}, {}), [])

    def test_li_020(self):
        f = load_func("LI_020")
        self.assertEqual(f(["hello world hello", "other"], "HELLO foo"), [1, 0])
        self.assertEqual(f(["a"], ""), [0])


class TestPhase4RepeatedLookup(unittest.TestCase):
    def test_rl_011(self):
        f = load_func("RL_011")
        emps = [{"dept": "eng", "salary": 10}, {"dept": "hr", "salary": 5}, {"dept": "eng", "salary": 20}]
        self.assertEqual(f(emps), {"eng": 30, "hr": 5})

    def test_rl_012(self):
        f = load_func("RL_012")
        self.assertEqual(f("abca", 2), "a")
        self.assertIsNone(f("abc", 2))
        with self.assertRaises(ValueError):
            f("a", 0)

    def test_rl_013(self):
        f = load_func("RL_013")
        self.assertEqual(f([("d1", 5), ("d2", -1), ("d1", 2)]), {"d1": (2, 5), "d2": (-1, -1)})

    def test_rl_014_clarified(self):
        f = load_func("RL_014")
        self.assertEqual(f([("a", "b"), ("b", "c"), ("a", "z")], ["a", "missing"]), ["c", "missing"])
        with self.assertRaises(ValueError):
            f([("a", "b"), ("b", "a")], ["a"])
        with self.assertRaises(ValueError):
            f([("x", "x")], ["x"])

    def test_rl_015(self):
        f = load_func("RL_015")
        self.assertEqual(f(["A", "B", "C"], ["A", "A"], [10.0, 20.0]), [10.0, 0.0, 0.0])

    def test_rl_016(self):
        f = load_func("RL_016")
        self.assertEqual(
            f([100, 200, 204, 404, 599, 600, 0]),
            {"1xx": 1, "2xx": 2, "3xx": 0, "4xx": 1, "5xx": 1, "other": 2},
        )

    def test_rl_017(self):
        f = load_func("RL_017")
        self.assertTrue(f("listen", "silent"))
        self.assertFalse(f("a", "A"))
        self.assertFalse(f("ab", "abc"))

    def test_rl_018_clarified(self):
        f = load_func("RL_018")
        self.assertEqual(
            f(["a", "a", "a", "a"], 2),
            {"hit": 2, "miss": 1, "evicted_miss": 1, "counts": {"a": 4}},
        )
        with self.assertRaises(ValueError):
            f(["a"], -1)

    def test_rl_019(self):
        f = load_func("RL_019")
        self.assertEqual(f([95, 80, 50], [(90, "A"), (80, "B")]), ["A", "B", "F"])
        self.assertEqual(f([90], []), ["F"])

    def test_rl_020(self):
        f = load_func("RL_020")
        edges = [("a", "x"), ("a", "y"), ("b", "y"), ("b", "y"), ("b", "z")]
        self.assertEqual(f(edges, [("a", "b"), ("a", "unknown")]), [1, 0])


if __name__ == "__main__":
    unittest.main()
