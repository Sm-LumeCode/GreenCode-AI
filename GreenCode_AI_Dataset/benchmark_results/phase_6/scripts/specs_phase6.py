"""Deterministic small / medium / large workload specifications for Phase 6 (40 negative-class/neutral families)."""
import random
import string


def _b_lts_021(size, rng):
    methods = ["GET", "POST", "PUT", "DELETE"]
    reqs = [{"method": rng.choice(methods + ["PATCH", "HEAD"]), "id": i} for i in range(size)]
    return (reqs, methods)


def _b_lts_022(size, rng):
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return ([rng.choice(days) for _ in range(size)], ["Sat", "Sun"])


def _b_lts_023(size, rng):
    lvls = ["INFO", "WARN", "ERROR", "CRIT"]
    alerts = [(rng.choice(lvls), f"msg_{i}") for i in range(size)]
    return (alerts, ["ERROR", "CRIT"])


def _b_lts_024(size, rng):
    tok = "a" * max(0, size - 1) + ("!" if size > 0 else "")
    return (tok, ["!", "@", "#", "$", "%"])


def _b_lts_025(size, rng):
    stream = ["OK"] * max(0, size)
    if size > 0:
        stream[0] = "CRIT_0"  # early match
    crit = [f"CRIT_{i}" for i in range(max(4, min(size, 50)))]
    return (stream, crit)


def _b_lts_026(size, rng):
    flags = [f"f{i % max(2, min(8, size))}" for i in range(size)]
    return (flags,)


def _b_lts_027(size, rng):
    text = "".join(rng.choices(string.ascii_lowercase + " ", k=size))
    return (text, ["a", "e", "i", "o", "u"])


def _b_lts_028(size, rng):
    present = [f"k{i}" for i in range(size)]
    req = ["missing_key"] + present[:max(0, size - 1)]
    return (req, present)


def _b_lts_029(size, rng):
    items = [f"item_{i % max(2, size)}" for i in range(size)]
    ignore = [f"item_{i}" for i in range(min(5, size))]
    return (items, ignore)


def _b_lts_030(size, rng):
    items = ["PRI_0"] + [f"x_{i}" for i in range(max(0, size - 1))] if size > 0 else []
    tags = [f"PRI_{i}" for i in range(max(4, min(size, 50)))]
    return (items, tags)


def _b_nl_021(size, rng):
    vals = [0, 1] + [100 + i for i in range(max(0, size - 2))] if size >= 2 else [0] * size
    return (vals, 5)


def _b_nl_022(size, rng):
    a = [f"x{i}" for i in range(size)]
    b = [f"x{i}" for i in range(size)]
    return (a, b)


def _b_nl_023(size, rng):
    rows = [[rng.uniform(-5.0, 5.0) for _ in range(4)] for _ in range(size)]
    basis = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]]
    return (rows, basis)


def _b_nl_024(size, rng):
    return ([rng.randint(-100, 100) for _ in range(size)], 3)


def _b_nl_025(size, rng):
    pts = [(i * 10.0, (i % 3) * 10.0) for i in range(size)]
    return (pts, 1.0)


def _b_nl_026(size, rng):
    vals = list(range(size))
    if size >= 4:
        vals[1], vals[2] = vals[2], vals[1]
    return (vals,)


def _b_nl_027(size, rng):
    words = [f"word_{i}_{'bad' if i % 7 == 0 else 'ok'}" for i in range(size)]
    return (words, ["bad", "err", "fail"])


def _b_nl_028(size, rng):
    ivs = [(0, 1), (0, 1)] + [(i * 2, i * 2 + 1) for i in range(max(0, size - 2))] if size >= 2 else [(0, 1)] * size
    return (ivs,)


def _b_nl_029(size, rng):
    strs = ["a" * (i + 1) for i in range(size)]
    if size >= 2:
        strs[1] = "b"
    return (strs,)


def _b_nl_030(size, rng):
    pts = [(rng.randint(-50, 50), rng.randint(-50, 50)) for _ in range(size)]
    return (pts,)


def _b_li_021(size, rng):
    return ([round(rng.uniform(1.0, 100.0), 2) for _ in range(size)], {"rate": 0.08})


def _b_li_022(size, rng):
    return ([(f"k{i}", f"v{i}") for i in range(size)], " : ")


def _b_li_023(size, rng):
    return ([f"line_{i}_ok" if i % 2 == 0 else "other" for i in range(size)], r"line_\d+_ok")


def _b_li_024(size, rng):
    return ([rng.uniform(0.0, 10.0) for _ in range(size)],)


def _b_li_025(size, rng):
    return ([f"msg_{i}" for i in range(size)], {"env": "prod"})


def _b_li_026(size, rng):
    return ([rng.uniform(0.0, 360.0) for _ in range(size)],)


def _b_li_027(size, rng):
    return ([rng.randint(-20, 120) for _ in range(size)], (0, 100))


def _b_li_028(size, rng):
    return ([f"f_{i}.log" if i % 2 == 0 else f"f_{i}.txt" for i in range(size)], " .LOG ")


def _b_li_029(size, rng):
    return ([rng.randint(0, 200) for _ in range(size)], {"target": 100})


def _b_li_030(size, rng):
    return (list(range(size)), " id ", 5)


def _b_rl_021(size, rng):
    return ([rng.choice(["N", "S", "E", "W"]) for _ in range(size)],)


def _b_rl_022(size, rng):
    words = ["dup", "dup"] + [f"w{i}" for i in range(max(0, size - 2))] if size >= 2 else ["a"] * size
    return (words,)


def _b_rl_023(size, rng):
    names = ["LOW", "MED", "HIGH", "CRIT"]
    weights = [1, 2, 5, 10]
    codes = [rng.choice(names + ["NONE"]) for _ in range(size)]
    return (codes, names, weights)


def _b_rl_024(size, rng):
    text = ("z" if size > 0 else "") + "a" * max(0, size - 1)
    return (text,)


def _b_rl_025(size, rng):
    return ("".join(rng.choices(string.ascii_lowercase, k=size)),)


def _b_rl_026(size, rng):
    hay = "".join(rng.choices("abcd", k=size))
    needle = "xyz" + ("a" * min(3, size))
    return (needle, hay)


def _b_rl_027(size, rng):
    regs = [("US", "United States"), ("EU", "Europe"), ("AP", "Asia"), ("SA", "South America")]
    codes = [rng.choice(["US", "EU", "AP", "XX"]) for _ in range(size)]
    return (codes, regs)


def _b_rl_028(size, rng):
    stats = {"a": 0, "b": 0, "c": 0}
    keys = [rng.choice(["a", "b", "c", "d"]) for _ in range(size)]
    return (stats, keys)


def _b_rl_029(size, rng):
    return ("".join(rng.choices("abcde", k=size)), max(1, size // 10))


def _b_rl_030(size, rng):
    skus = ["S1", "S2", "S3"]
    items = [(rng.choice(skus + ["S4"]), rng.randint(1, 5)) for _ in range(size)]
    return (items, skus)


SPECS_PHASE6 = {
    "LTS_021": {"workloads": [(10, "10 reqs"), (200, "200 reqs"), (2000, "2000 reqs")], "build": _b_lts_021},
    "LTS_022": {"workloads": [(10, "10 days"), (200, "200 days"), (2000, "2000 days")], "build": _b_lts_022},
    "LTS_023": {"workloads": [(10, "10 alerts"), (200, "200 alerts"), (2000, "2000 alerts")], "build": _b_lts_023},
    "LTS_024": {"workloads": [(10, "10 chars"), (200, "200 chars"), (2000, "2000 chars")], "build": _b_lts_024},
    "LTS_025": {"workloads": [(10, "10 codes"), (200, "200 codes"), (2000, "2000 codes")], "build": _b_lts_025},
    "LTS_026": {"workloads": [(5, "5 flags"), (50, "50 flags"), (500, "500 flags")], "build": _b_lts_026},
    "LTS_027": {"workloads": [(10, "10 chars"), (200, "200 chars"), (2000, "2000 chars")], "build": _b_lts_027},
    "LTS_028": {"workloads": [(5, "5 keys"), (100, "100 keys"), (1000, "1000 keys")], "build": _b_lts_028},
    "LTS_029": {"workloads": [(10, "10 items"), (200, "200 items"), (2000, "2000 items")], "build": _b_lts_029},
    "LTS_030": {"workloads": [(10, "10 items"), (200, "200 items"), (2000, "2000 items")], "build": _b_lts_030},

    "NL_021": {"workloads": [(10, "10 vals"), (150, "150 vals"), (1000, "1000 vals")], "build": _b_nl_021},
    "NL_022": {"workloads": [(10, "10 items"), (150, "150 items"), (1000, "1000 items")], "build": _b_nl_022},
    "NL_023": {"workloads": [(10, "10 rows"), (200, "200 rows"), (2000, "2000 rows")], "build": _b_nl_023},
    "NL_024": {"workloads": [(10, "10 vals"), (200, "200 vals"), (2000, "2000 vals")], "build": _b_nl_024},
    "NL_025": {"workloads": [(10, "10 pts"), (100, "100 pts"), (400, "400 pts")], "build": _b_nl_025},
    "NL_026": {"workloads": [(10, "10 vals"), (150, "150 vals"), (600, "600 vals")], "build": _b_nl_026},
    "NL_027": {"workloads": [(10, "10 words"), (200, "200 words"), (2000, "2000 words")], "build": _b_nl_027},
    "NL_028": {"workloads": [(10, "10 ivs"), (150, "150 ivs"), (1000, "1000 ivs")], "build": _b_nl_028},
    "NL_029": {"workloads": [(5, "5 strs"), (100, "100 strs"), (800, "800 strs")], "build": _b_nl_029},
    "NL_030": {"workloads": [(10, "10 pts"), (100, "100 pts"), (400, "400 pts")], "build": _b_nl_030},

    "LI_021": {"workloads": [(10, "10 amts"), (200, "200 amts"), (2000, "2000 amts")], "build": _b_li_021},
    "LI_022": {"workloads": [(10, "10 pairs"), (200, "200 pairs"), (2000, "2000 pairs")], "build": _b_li_022},
    "LI_023": {"workloads": [(10, "10 lines"), (200, "200 lines"), (2000, "2000 lines")], "build": _b_li_023},
    "LI_024": {"workloads": [(10, "10 items"), (200, "200 items"), (2000, "2000 items")], "build": _b_li_024},
    "LI_025": {"workloads": [(10, "10 entries"), (200, "200 entries"), (2000, "2000 entries")], "build": _b_li_025},
    "LI_026": {"workloads": [(10, "10 degs"), (200, "200 degs"), (2000, "2000 degs")], "build": _b_li_026},
    "LI_027": {"workloads": [(10, "10 vals"), (200, "200 vals"), (2000, "2000 vals")], "build": _b_li_027},
    "LI_028": {"workloads": [(10, "10 files"), (200, "200 files"), (2000, "2000 files")], "build": _b_li_028},
    "LI_029": {"workloads": [(10, "10 counts"), (200, "200 counts"), (2000, "2000 counts")], "build": _b_li_029},
    "LI_030": {"workloads": [(10, "10 ids"), (200, "200 ids"), (2000, "2000 ids")], "build": _b_li_030},

    "RL_021": {"workloads": [(10, "10 moves"), (200, "200 moves"), (2000, "2000 moves")], "build": _b_rl_021},
    "RL_022": {"workloads": [(10, "10 words"), (200, "200 words"), (2000, "2000 words")], "build": _b_rl_022},
    "RL_023": {"workloads": [(10, "10 codes"), (200, "200 codes"), (2000, "2000 codes")], "build": _b_rl_023},
    "RL_024": {"workloads": [(10, "10 chars"), (200, "200 chars"), (2000, "2000 chars")], "build": _b_rl_024},
    "RL_025": {"workloads": [(10, "10 chars"), (200, "200 chars"), (2000, "2000 chars")], "build": _b_rl_025},
    "RL_026": {"workloads": [(10, "10 chars"), (200, "200 chars"), (2000, "2000 chars")], "build": _b_rl_026},
    "RL_027": {"workloads": [(10, "10 codes"), (200, "200 codes"), (2000, "2000 codes")], "build": _b_rl_027},
    "RL_028": {"workloads": [(10, "10 keys"), (200, "200 keys"), (2000, "2000 keys")], "build": _b_rl_028},
    "RL_029": {"workloads": [(10, "10 chars"), (200, "200 chars"), (2000, "2000 chars")], "build": _b_rl_029},
    "RL_030": {"workloads": [(10, "10 items"), (200, "200 items"), (2000, "2000 items")], "build": _b_rl_030},
}
