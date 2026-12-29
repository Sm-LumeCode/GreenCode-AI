"""Correctness tests for the original (unoptimized) benchmark functions.

Run from GreenCode_AI_Dataset/:  python -m unittest discover -s tests -v
Optimized versions should pass the same cases.
"""
import ast
import copy
import csv
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ["list_to_set", "nested_loops", "loop_invariant", "repeated_lookup"]


def rows():
    with open(ROOT / "metadata" / "functions_metadata.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(category, number):
    """Import a file by path and return its single public function."""
    path = ROOT / "original_functions" / category / f"function_{number:03d}.py"
    spec = importlib.util.spec_from_file_location(f"{category}_{number}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tree = ast.parse(path.read_text(encoding="utf-8"))
    name = next(n.name for n in tree.body if isinstance(n, ast.FunctionDef))
    return getattr(module, name)


# Each case is (positional arguments, expected result).
CASES = {
    ("list_to_set", 1): [(([], ["x.com"]), []), ((["a@ok.io", "b@X.COM", "bad", "a@ok.io"], ["x.com"]), ["a@ok.io", "a@ok.io"])],
    ("list_to_set", 2): [(([],), []), (([3, 1, 3, 2, 1],), [3, 1, 2]), (([[1], [1]],), [[1]])],
    ("list_to_set", 3): [(("",), []), (("The end of a day",), ["end", "day"])],
    ("list_to_set", 4): [(({}, []), {}), (({"B": ["A"], "C": ["A", "Z", "Z"], "D": []}, ["A"]), {"C": ["Z", "Z"]})],
    ("list_to_set", 5): [(([], []), None), (([{"ip": "1"}, {"ip": "2"}, {"ip": "3"}], ["3", "2"]), {"ip": "2"})],
    ("list_to_set", 6): [(({}, "a"), ["a"]), (({"a": ["b", "c", "b"], "b": ["a", "d"], "c": ["c"]}, "a"), ["a", "b", "c", "d"])],
    ("list_to_set", 7): [(([], []), ([], [])), ((["a", "z", "a"], ["a"]), (["a", "a"], ["z"]))],
    ("list_to_set", 8): [(([0] * 9,), True), (([1, 2, 3, 4, 5, 6, 7, 8, 9],), True), (([5, 0, 5],), False), (([10],), False), (([-1],), False)],
    ("list_to_set", 9): [((["a", "b", "a"], ["b"], ["c", "c", "a"]), ["a", "a", "c"]), ((["a"], ["a"], ["a"]), ["a"])],
    ("list_to_set", 10): [(("",), 0), (("aaaa",), 1), (("abcabcbb",), 3), (("pwwkew",), 3), (("dvdf",), 3)],
    ("nested_loops", 1): [(([], 4), []), (([2, 2, 2], 4), [(0, 1), (0, 2), (1, 2)]), (([1, 5, 3, 3], 6), [(0, 1), (2, 3)])],
    ("nested_loops", 2): [(([], []), []), (([{"order_id": 1, "customer_id": 7}, {"order_id": 2, "customer_id": 9}],
                                            [{"id": 7, "name": "Asha"}, {"id": 7, "name": "Dup"}]), [(1, "Asha"), (2, None)])],
    ("nested_loops", 3): [(([],), []), (([("a", 1, 3), ("b", 3, 5), ("c", 2, 4)],), [("a", "c"), ("b", "c")])],
    ("nested_loops", 4): [(([], []), []), (([[1, 2], [3, 4]], [[5, 6], [7, 8]]), [[19, 22], [43, 50]]), (([[1, 2, 3]], [[1], [1], [1]]), [[6]])],
    ("nested_loops", 5): [(([],), None), (([(1, 1)],), None), (([(0, 0), (1, 0), (5, 0), (0, 5)],), ((5, 0), (0, 5))), (([(2, 2), (2, 2)],), ((2, 2), (2, 2)))],
    ("nested_loops", 6): [(([],), []), (([5, 2, 6, 1],), [2, 1, 1, 0]), (([-1, -1],), [0, 0])],
    ("nested_loops", 7): [(([], [1]), []), (([5], []), [None]), (([5, 0], [8, 2]), [8, 2])],
    ("nested_loops", 8): [(([],), 0), (([-3, -1, -2],), -1), (([2, -1, 3, -5, 1],), 4)],
    ("nested_loops", 9): [(([], ["a"]), {}), ((["ca", "", "x"], ["cat", "dog", "car"]), {"ca": ["cat", "car"], "": ["cat", "dog", "car"], "x": []})],
    ("nested_loops", 10): [(([],), []), ((["tea", "eat", "tan", "ate", "Tea"],), [("tea", "eat"), ("tea", "ate"), ("eat", "ate")])],
    ("loop_invariant", 1): [(([],), []), (([50, 25, 50],), [100.0, 50.0, 100.0])],
    ("loop_invariant", 2): [(([], {}, "EUR", 0.1), []), (([10, 0], {"EUR": 2}, "EUR", 0.5), [30.0, 0.0])],
    ("loop_invariant", 3): [(([], ["a"]), []), (([" hi ", "x"], ["api", "auth"]), ["[API/AUTH] hi", "[API/AUTH] x"])],
    ("loop_invariant", 4): [((10, 45, []), []), ((10, 0, [0, 1]), [(0.0, 0.0), (10.0, -4.905)])],
    ("loop_invariant", 5): [(([],), []), (([2, 2],), []), (([1, 5, 9, 9],), [9, 9])],
    ("loop_invariant", 6): [(([], "AB"), []), ((["AB-1 and AB-22", "XY-3"], "AB"), ["1", "22"]), ((["a.b-4 aXb-5"], "a.b"), ["4"])],
    ("loop_invariant", 7): [(([], 0, 259), []), (([[]], 0, 259), [[]]), (([[0, 128, 255]], 0, 0), [[0, 128, 255]]), (([[250, 5]], 20, 0), [[255, 25]])],
    ("loop_invariant", 8): [((100, 0.12, 10, 0), []), ((100, 0.12, 10, 2), [111.0, 122.11]), ((100, 0, -10, 2), [90, 80])],
    ("loop_invariant", 10): [(([1, 0], []), []), (([1, 0], [[2, 0], [0, 3], [0, 0]]), [1.0, 0.0, 0.0]), (([0, 0], [[1, 1]]), [0.0])],
    ("repeated_lookup", 1): [(([],), {}), ((["b", "a", "b"],), {"b": 2, "a": 1})],
    ("repeated_lookup", 2): [(("",), None), (("aabb",), None), (("swiss",), "w")],
    ("repeated_lookup", 3): [(([], []), 0), (([("pen", 3), ("pad", 1)], [("pen", 10), ("pad", 25), ("pen", 99)]), 55)],
    ("repeated_lookup", 4): [((["a"], []), {"a": 0.0}), ((["a", "b"], [["a", "a"], []]), {"a": 0.5, "b": 0.0})],
    ("repeated_lookup", 5): [(([],), None), ((["y", "x", "x", "y"],), "y"), ((["a", "b", "b"],), "b")],
    ("repeated_lookup", 6): [(({}, []), {}), (({"a": 1}, [("a", 2), ("b", -1), ("b", 4)]), {"a": 3, "b": 3})],
    ("repeated_lookup", 7): [(([],), []), (([70, 90, 70, 50],), [2, 1, 2, 4])],
    ("repeated_lookup", 8): [(([], [], []), {}), (([("a", 5), ("z", 1), ("b", 1), ("a", 4)], ["a", "b", "a"], [2, 3, 100]), {"a": 2, "z": 1})],
    ("repeated_lookup", 9): [(("", ""), True), (("aa", "a"), False), (("ab a", "a ab"), True)],
    ("repeated_lookup", 10): [(([],), []), (([("x", 5), ("y", 2), ("x", -7)],), [5, 2, -2])],
}
# Functions documented to modify their first argument.
MUTATORS = {("list_to_set", 9), ("repeated_lookup", 6)}


class BehaviourTests(unittest.TestCase):
    def test_cases(self):
        for key, cases in CASES.items():
            function = load(*key)
            for index, (args, expected) in enumerate(cases):
                with self.subTest(function=key, case=index):
                    actual_args = copy.deepcopy(args)
                    result = function(*actual_args)
                    self.assertEqual(result, expected)
                    if key in MUTATORS:
                        self.assertIs(result, actual_args[0])
                        self.assertEqual(actual_args[1:], args[1:])
                    else:
                        self.assertEqual(actual_args, args)

    def test_callback_order_and_empty_config(self):
        accept = load("loop_invariant", 9)
        rejected = []
        config = {"limits": {"max": 5}, "scale": 2}
        self.assertEqual(accept([10, 11, 3, 12], config, rejected.append), [10, 3])
        self.assertEqual(rejected, [11, 12])
        self.assertEqual(accept([], {}, rejected.append), [])

    def test_errors(self):
        for key, args, error in [
            (("nested_loops", 4), ([[1, 2]], [[1, 2]]), ValueError),
            (("repeated_lookup", 3), ([("no", 1)], []), KeyError),
            (("loop_invariant", 1), ([0],), ZeroDivisionError),
            (("loop_invariant", 7), ([[1]], 0, 259), ZeroDivisionError),
            (("list_to_set", 5), ([{}], []), KeyError),
        ]:
            with self.subTest(function=key), self.assertRaises(error):
                load(*key)(*args)

    def test_aliasing_and_generators(self):
        tags = ["a", "b"]
        self.assertEqual(load("list_to_set", 9)(tags, tags, ["c"]), ["c"])
        scans = (s for s in ["a", "b"])
        self.assertEqual(load("list_to_set", 7)(scans, ["b"]), (["b"], ["a"]))


class StructureTests(unittest.TestCase):
    def test_counts_and_metadata(self):
        metadata = rows()
        self.assertEqual(len(metadata), 40)
        self.assertEqual(len({r["function_id"] for r in metadata}), 40)
        on_disk = {p.relative_to(ROOT).as_posix() for p in (ROOT / "original_functions").rglob("*.py")}
        self.assertEqual({r["filename"] for r in metadata}, on_disk)
        for category in CATEGORIES:
            self.assertEqual(sum(r["category"] == category for r in metadata), 10)
        self.assertTrue(all(all(v.strip() for v in r.values()) for r in metadata))

    def test_compile_import_and_docstrings(self):
        for category in CATEGORIES:
            for number in range(1, 11):
                with self.subTest(category=category, number=number):
                    path = ROOT / "original_functions" / category / f"function_{number:03d}.py"
                    compile(path.read_text(encoding="utf-8"), str(path), "exec")
                    self.assertTrue(load(category, number).__doc__)

    def test_every_function_has_cases(self):
        covered = set(CASES) | {("loop_invariant", 9)}
        self.assertEqual(covered, {(c, n) for c in CATEGORIES for n in range(1, 11)})


if __name__ == "__main__":
    unittest.main()
