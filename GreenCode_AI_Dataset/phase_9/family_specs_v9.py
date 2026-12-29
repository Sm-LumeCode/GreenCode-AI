"""Frozen Phase 9 family sources, contracts, and workload builders."""
import random


FAMILIES = {
    "P9_LTS_001": {
        "category": "list_to_set", "name": "select_maintenance_slots",
        "contract_version": "1.0",
        "source": '''def select_maintenance_slots(requests, approved_slots):\n    """Return requested maintenance slots approved for dispatch."""\n    selected = []\n    for request in requests:\n        slot = request["slot"]\n        if slot in approved_slots:\n            selected.append(request)\n    return selected\n''',
        "contract": "Each request is a dict with a hashable string slot key. Return original request objects in input order when slot is exactly present in approved_slots; preserve duplicates and object identity. Missing slot raises KeyError. Inputs are not mutated.",
        "pattern": "PY-MEM-001", "preflight": "Applicable: AST has a loop, a list accumulator, and membership of a loaded approved_slots list; keys are contractually hashable strings.",
        "workloads": [12, 120, 1200],
        "build": lambda n, rng: ([{"slot": f"bay-{rng.randrange(max(1,n//8))}", "job": i} for i in range(n)], [f"bay-{i}" for i in range(max(1,n//12))]),
        "edges": [([], []), ([{"slot":"bay-0","job":1},{"slot":"bay-0","job":1}], ["bay-0"]), ([{"slot":"bay-1"}], ["bay-0"])],
    },
    "P9_NL_001": {
        "category": "nested_loops", "name": "pair_route_windows",
        "contract_version": "1.0",
        "source": '''def pair_route_windows(trips, windows):\n    """Return trip/window pairs sharing an exact route key."""\n    pairs = []\n    for trip in trips:\n        for window in windows:\n            if trip["route_key"] == window["route_key"]:\n                pairs.append((trip, window))\n    return pairs\n''',
        "contract": "For every trip in order, pair it with every window in order whose route_key equals exactly; retain duplicates and object references. Missing route_key raises KeyError. Inputs are unchanged.",
        "pattern": "PY-INDEX-001", "preflight": "Rejected: canonical PY-INDEX-001 prompt is specifically first-record ID lookup and omits all-pairs multiplicity; transformation semantics do not match.",
        "workloads": [8, 80, 400],
        "build": lambda n, rng: ([{"route_key": f"r{rng.randrange(max(1,n//10))}", "t": i} for i in range(n)], [{"route_key": f"r{rng.randrange(max(1,n//10))}", "w": i} for i in range(n)]),
        "edges": [([], []), ([{"route_key":"x"}], [{"route_key":"x"},{"route_key":"x"}]), ([{"route_key":"a"}], [{"route_key":"b"}])],
    },
    "P9_LI_001": {
        "category": "loop_invariant", "name": "render_station_receipts",
        "contract_version": "1.0",
        "source": '''def render_station_receipts(stations, tariff):\n    """Render station labels with the shared tariff suffix."""\n    out = []\n    for station in stations:\n        suffix = " / ".join(tariff)\n        out.append(station + suffix)\n    return out\n''',
        "contract": "Join tariff strings with literal ' / ' for each station and append. Preserve order, duplicates, empty inputs, and Python TypeError behavior. Inputs are not mutated.",
        "pattern": "PY-INVARIANT-HOIST-001", "preflight": "Rejected: canonical provider recipe is hard-coded to surcharge_rate/orders arithmetic. No task-compatible invariant-hoist route exists.",
        "workloads": [4, 100, 1000],
        "build": lambda n, rng: ([f"station-{i}" for i in range(n)], ["day", "night", "reserve"]),
        "edges": [([], ["day"]), (["A","A"], ["day","night"]), (["A"], [])],
    },
    "P9_RL_001": {
        "category": "repeated_lookup", "name": "resolve_archive_profiles",
        "contract_version": "1.0",
        "source": '''def resolve_archive_profiles(records, profile_table):\n    """Resolve archive profile names from a string-keyed table."""\n    names = []\n    for record in records:\n        key = record["archive_code"]\n        if key in profile_table:\n            names.append(profile_table[key])\n        else:\n            names.append(None)\n    return names\n''',
        "contract": "For each record in order, append profile_table[archive_code] when present else None. Duplicate records remain duplicated. Missing archive_code raises KeyError. Preserve lookup exceptions; inputs unchanged.",
        "pattern": "PY-CATEGORY-COUNT-001", "preflight": "Rejected: canonical category-count prompt requires product/category aggregation and changes this mapping task's result shape.",
        "workloads": [8, 200, 2000],
        "build": lambda n, rng: ([{"archive_code": f"arc-{rng.randrange(max(1,n//10))}"} for _ in range(n)], {f"arc-{i}": f"profile-{i}" for i in range(max(1,n//12))}),
        "edges": [([], {}), ([{"archive_code":"a"}], {"a":"x"}), ([{"archive_code":"z"}], {}), ([{"archive_code":"a"}], {})],
    },
}


def build(fid, size, rng):
    return FAMILIES[fid]["build"](size, rng)
