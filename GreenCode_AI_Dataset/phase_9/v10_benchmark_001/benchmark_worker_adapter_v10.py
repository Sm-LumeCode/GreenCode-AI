"""Isolated adapter into the unchanged canonical Phase 9 benchmark worker."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
family_id = sys.argv[2]
workload_index = int(sys.argv[3])
input_seed = int(sys.argv[4])
original = sys.argv[5]
candidate = sys.argv[6]
sys.path.insert(0, str(repo / "GreenCode_AI_Dataset" / "scripts"))
sys.path.insert(0, str(repo / "GreenCode_AI_Dataset" / "phase_9"))

import run_benchmarks as canonical  # noqa: E402
from family_specs_v10 import FAMILIES, build  # noqa: E402

if family_id not in {"P9_NL_001", "P9_RL_001"}:
    raise SystemExit(f"Family is not approved for this benchmark pilot: {family_id}")
family = FAMILIES[family_id]
size = family["sizes"][workload_index]
canonical.SPECS[family_id] = {
    "workloads": [(n, f"v10 prespecified family builder input size n={n}") for n in family["sizes"]],
    "build": lambda n, rng, fid=family_id: build(fid, n, rng),
}
job = {"function_id": family_id, "workload": workload_index, "input_seed": input_seed,
       "original": original, "candidate": candidate}
observations = canonical.worker(job)
print(json.dumps({"family_id": family_id, "workload_index": workload_index, "input_size": size,
                  "input_seed": input_seed, "observations": observations}))
