import ast
import csv
import importlib.util
import random
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
REPO = BASE.parents[1]
sys.path.insert(0, str(BASE))
import specs_phase8

def read_csv(path):
    with path.open(encoding="utf8", newline="") as handle:
        return list(csv.DictReader(handle))

class Phase8CollectionTests(unittest.TestCase):
    def test_twenty_unique_new_families_and_paths(self):
        rows = read_csv(BASE / "family_metadata_v8.csv")
        ids = [r["function_id"] for r in rows]
        self.assertEqual(len(rows), 20)
        self.assertEqual(len(set(ids)), 20)
        self.assertEqual({x.split("_")[0] for x in ids}, {"LTS", "NL", "LI", "RL"})
        for r in rows:
            p = BASE / r["original_code_path"]
            tree = ast.parse(p.read_text(encoding="utf8"))
            self.assertTrue(any(isinstance(n, ast.FunctionDef) for n in tree.body))

    def test_all_120_prior_families_exist_and_ids_do_not_overlap(self):
        prior = read_csv(BASE / "prior_family_source_inventory_v8.csv")
        new = read_csv(BASE / "family_metadata_v8.csv")
        prior_ids = {r["function_id"] for r in prior}
        new_ids = {r["function_id"] for r in new}
        self.assertEqual(len(prior), 120)
        self.assertEqual(len(prior_ids), 120)
        self.assertFalse(prior_ids & new_ids)

    def test_all_builders_and_contract_inputs_execute(self):
        cats = {"LTS": "list_to_set", "NL": "nested_loops", "LI": "loop_invariant", "RL": "repeated_lookup"}
        for fid, spec in specs_phase8.SPECS.items():
            path = BASE / "original_functions" / cats[fid.split("_")[0]] / ("function_" + fid[-3:] + ".py")
            tree = ast.parse(path.read_text(encoding="utf8"))
            module_spec = importlib.util.spec_from_file_location("phase8_" + fid, path)
            module = importlib.util.module_from_spec(module_spec); module_spec.loader.exec_module(module)
            fn = getattr(module, "function_" + fid[-3:])
            for args in specs_phase8.cases(fid):
                try: fn(*args)
                except Exception: pass  # deliberate invalid edge cases retain their native exception behavior
            for size, _ in spec["workloads"]:
                args = specs_phase8.build(fid, size, random.Random(20261228 + size))
                self.assertIsInstance(args, tuple)
                fn(*args)

    def test_no_candidate_artifact_is_unaccounted_for(self):
        manifest = read_csv(BASE / "candidates_manifest_v8.csv")
        listed = set()
        for row in manifest:
            if row["candidate_code_path"]:
                listed.add(row["candidate_code_path"])
            if row.get("invalidated_candidate_artifact"):
                listed.add(row["invalidated_candidate_artifact"])
        present = {p.relative_to(BASE).as_posix() for p in (BASE / "candidates").rglob("*.py")}
        self.assertEqual(present, listed)

    def test_raw_timing_rows_match_benchmark_experiments(self):
        results = read_csv(BASE / "results" / "benchmark_results_v8.csv")
        raw = [__import__("json").loads(x) for x in (BASE / "results" / "raw_timing_observations_v8.jsonl").read_text(encoding="utf8").splitlines()]
        groups = {}
        for row in raw:
            groups.setdefault(row["experiment_id"], []).append(row)
        self.assertEqual(len(results), 27)
        self.assertEqual(len(raw), 1242)
        self.assertEqual(set(groups), {r["experiment_id"] for r in results})
        self.assertTrue(all(len(v) == 46 for v in groups.values()))
        self.assertTrue(all(len({x["pair"] for x in v if x["phase"] == "measured"}) == 20 for v in groups.values()))

    def test_candidate_attempts_and_results_account_for_every_provider_outcome(self):
        manifest = read_csv(BASE / "candidates_manifest_v8.csv")
        results = read_csv(BASE / "correctness_results_v8.csv")
        self.assertEqual(len(manifest), 40)
        self.assertEqual(len(results), 40)
        self.assertEqual(len({(r["function_id"], r["candidate_source"]) for r in manifest}), 40)
        self.assertEqual({r["candidate_source"] for r in manifest}, {"greencode_demo", "greencode_llm"})

if __name__ == "__main__":
    unittest.main()
