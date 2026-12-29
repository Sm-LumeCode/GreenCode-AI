"""Family-aware adapter over the unchanged canonical verifier worker."""
from __future__ import annotations

import ast
import json
import random
import sys
from pathlib import Path

from hypothesis import strategies as st

REPO = Path(sys.argv[1]).resolve()
FAMILY_ID = sys.argv[2]
ORIGINAL = Path(sys.argv[3]).resolve()
CANDIDATE = Path(sys.argv[4]).resolve()
sys.path.insert(0, str(REPO / "GreenCode_AI_Dataset" / "scripts"))
sys.path.insert(0, str(REPO))

import verify_candidates as canonical  # noqa: E402
from contracts import Gen  # noqa: E402


def random_nl(rng: random.Random):
    keys = ["r0", "r1", "", "route"]
    trips = [{"route_key": rng.choice(keys), "i": i} for i in range(rng.randrange(0, 8))]
    windows = [{"route_key": rng.choice(keys), "j": j} for j in range(rng.randrange(0, 8))]
    return trips, windows


def random_li(rng: random.Random):
    stations = [rng.choice(["A", "B", "station", ""]) for _ in range(rng.randrange(0, 8))]
    tariff = [rng.choice(["day", "night", "", "reserve"]) for _ in range(rng.randrange(0, 5))]
    return stations, tariff


def random_rl(rng: random.Random):
    keys = ["a", "b", "c", ""]
    records = [{"archive_code": rng.choice(keys)} for _ in range(rng.randrange(0, 9))]
    table = {key: rng.choice([None, "profile-a", "profile-b"]) for key in keys if rng.random() < .7}
    return records, table


def family_setup(fid: str):
    if fid == "P9_NL_001":
        route_record = st.fixed_dictionaries({"route_key": st.text(max_size=6), "i": st.integers(0, 10)})
        windows = st.lists(route_record, max_size=8)
        trips = st.lists(route_record, max_size=8)
        edges = [([], [{}]), ([{}], []),
                 ([{"route_key": "a"}], [{"route_key": "a"}, {"route_key": "a"}]),
                 ([{"route_key": "a"}, {"route_key": "b"}], [{"route_key": "b"}, {"route_key": "a"}]),
                 ([{"route_key": 1}], [{"route_key": 1}]),
                 ([{"route_key": "a"}], Gen([{"route_key": "a"}, {"route_key": "a"}])),
                 ([{}], [{"route_key": "a"}]), ([{"route_key": "a"}], [{}])]
        return edges, {"contract": [], "random": random_nl}, st.tuples(trips, st.one_of(windows, windows.map(tuple)))
    if fid == "P9_LI_001":
        strings = st.text(max_size=8)
        edges = [([], object()), ([], [1]), (["A"], []), (["A", "A"], ["day", "night"]),
                 (["A", "B"], Gen(["x", "y"])), (["A"], [""])]
        return edges, {"contract": [], "random": random_li}, st.tuples(st.lists(strings, max_size=8), st.one_of(st.lists(strings, max_size=5), st.lists(strings, max_size=5).map(tuple)))
    if fid == "P9_RL_001":
        strings = st.text(max_size=8)
        record = st.fixed_dictionaries({"archive_code": strings})
        table_value = st.one_of(st.none(), strings)
        edges = [([], {}), ([{"archive_code": "present"}, {"archive_code": "absent"}, {"archive_code": "present"}], {"present": None}),
                 ([{"archive_code": 1}], {1: "fallback"}), ([{}], {}),
                 ([{"archive_code": "a"}, {"archive_code": "a"}], {"a": "profile"}),
                 (Gen([{"archive_code": "a"}, {"archive_code": "a"}]), {"a": "profile"})]
        return edges, {"contract": [], "random": random_rl}, st.tuples(st.lists(record, max_size=9), st.dictionaries(strings, table_value, max_size=8))
    raise ValueError(f"Unsupported Phase 9 v10 family: {fid}")


edges, spec, strategy = family_setup(FAMILY_ID)
canonical.EDGES[FAMILY_ID] = edges
canonical.SPECS[FAMILY_ID] = spec
canonical.STRATEGIES[FAMILY_ID] = strategy
report = canonical.worker(FAMILY_ID, str(ORIGINAL), str(CANDIDATE))
static_status = canonical.static_check(str(REPO), ORIGINAL.read_text(encoding="utf-8"), CANDIDATE.read_text(encoding="utf-8"))
original_tree = ast.parse(ORIGINAL.read_text(encoding="utf-8"))
candidate_tree = ast.parse(CANDIDATE.read_text(encoding="utf-8"))
def_sig = lambda tree: next((ast.dump(n.args, include_attributes=False) for n in tree.body if isinstance(n, ast.FunctionDef)), None)
signature_match = def_sig(original_tree) == def_sig(candidate_tree)

# The canonical differential worker compares values and post-call mutation.
# This extra direct assertion verifies nested object identity in multi-pair output.
identity_ok = None
if FAMILY_ID == "P9_NL_001":
    namespace = {}
    exec(compile(CANDIDATE.read_text(encoding="utf-8"), str(CANDIDATE), "exec"), namespace)
    trip, window = {"route_key": "same"}, {"route_key": "same"}
    result = namespace["pair_route_windows"]([trip], [window])
    identity_ok = len(result) == 1 and result[0][0] is trip and result[0][1] is window

result = {**report, "static_validation": static_status, "exact_signature_match": signature_match,
          "nested_object_identity_check": identity_ok}
print(json.dumps(result))
