"""Versioned Phase 9 v10 family specifications; v9 definitions remain frozen."""
from __future__ import annotations

import random

FAMILIES = {
    "P9_NL_001": {
        "category": "nested_loops", "name": "pair_route_windows", "contract_version": "v10.0",
        "pattern": "PY-ORDERED-MULTI-MATCH-001",
        "source": '''def pair_route_windows(trips, windows):\n    """Return trip/window pairs sharing an exact route key."""\n    pairs = []\n    for trip in trips:\n        for window in windows:\n            if trip["route_key"] == window["route_key"]:\n                pairs.append((trip, window))\n    return pairs\n''',
        "sizes": (8, 80, 400),
        "build": lambda n, rng: ([{"route_key": f"r{rng.randrange(max(1,n//10))}", "t": i} for i in range(n)], [{"route_key": f"r{rng.randrange(max(1,n//10))}", "w": i} for i in range(n)]),
        "edge_cases": ("empty trips with malformed window key", "empty windows with malformed trip key", "duplicate matches", "no matches", "missing trip/window keys", "stable output order and object identity"),
    },
    "P9_LI_001": {
        "category": "loop_invariant", "name": "render_station_receipts", "contract_version": "v10.0",
        "pattern": "PY-LAZY-JOIN-HOIST-001",
        "source": '''def render_station_receipts(stations, tariff):\n    """Render station labels with the shared tariff suffix."""\n    out = []\n    for station in stations:\n        suffix = " / ".join(tariff)\n        out.append(station + suffix)\n    return out\n''',
        "sizes": (4, 100, 1000),
        "build": lambda n, rng: ([f"station-{i}" for i in range(n)], ["day", "night", "reserve"]),
        "edge_cases": ("empty stations does not evaluate join", "one station", "empty tariff", "duplicate stations", "unsupported iterator domains refused"),
    },
    "P9_RL_001": {
        "category": "repeated_lookup", "name": "resolve_archive_profiles", "contract_version": "v10.0",
        "pattern": "PY-REPEATED-DICT-LOOKUP-001",
        "source": '''def resolve_archive_profiles(records, profile_table):\n    """Resolve archive profile names from a string-keyed table."""\n    names = []\n    for record in records:\n        key = record["archive_code"]\n        if key in profile_table:\n            names.append(profile_table[key])\n        else:\n            names.append(None)\n    return names\n''',
        "sizes": (8, 200, 2000),
        "build": lambda n, rng: ([{"archive_code": f"arc-{rng.randrange(max(1,n//10))}"} for _ in range(n)], {f"arc-{i}": f"profile-{i}" for i in range(max(1,n//12))}),
        "edge_cases": ("present None versus absent key", "duplicate records", "missing archive_code", "mixed hits and misses", "mapping must remain stable"),
    },
}


def build(family_id: str, size: int, rng: random.Random):
    """Build a workload with a caller-owned seeded RNG."""
    return FAMILIES[family_id]["build"](size, rng)
