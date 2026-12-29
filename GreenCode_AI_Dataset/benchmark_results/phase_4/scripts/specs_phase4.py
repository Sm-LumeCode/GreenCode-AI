"""Deterministic small / medium / large workload specifications for Phase 4 (40 new families)."""
import datetime
import math
import random
import string


def _rand_words(rng, count, alpha=string.ascii_lowercase, min_len=3, max_len=7):
    return ["".join(rng.choices(alpha, k=rng.randint(min_len, max_len))) for _ in range(count)]


def _build_lts_011(size, rng):
    muted = [f"bot{i}" for i in range(size)]
    tokens = [f"@{rng.choice(muted if rng.random() < 0.4 else [f'user{j}' for j in range(max(1, size // 2))])}"
              for _ in range(size * 2)]
    return (" ".join(tokens), muted)


def _build_lts_012(size, rng):
    allowed = [f"col_{i}" for i in range(size)]
    headers = [rng.choice(allowed) if rng.random() < 0.8 else f"bad_{i}" for i in range(size)]
    return (headers, allowed)


def _build_lts_013(size, rng):
    blocked = [f".b{i}" for i in range(min(size, 50))] if size <= 10 else [f".b{i}" for i in range(size)]
    exts = blocked[:10] + [".html", ".json", ".png"]
    urls = [f"https://example.com/a/b/file_{i}{rng.choice(exts)}?v=1" for i in range(size * 2)]
    return (urls, blocked)


def _build_lts_014(size, rng):
    exclude = [f"id_{i}" for i in range(0, size, 2)]
    records = [{"id": f"id_{i}", "val": i} for i in range(size)]
    rng.shuffle(records)
    return (records, exclude)


def _build_lts_015(size, rng):
    nodes = [f"n{i}" for i in range(size)]
    graph = {nodes[i]: ([nodes[i + 1]] if i + 1 < size else []) for i in range(size)}
    if size >= 2:
        graph[nodes[-1]].append(nodes[size // 2])
    return (graph, nodes[0] if nodes else "n0")


def _build_lts_016(size, rng):
    required = [f"perm_{i}" for i in range(size)]
    user_roles = [f"other_{i}" for i in range(size)] + ([required[-1]] if required else [])
    return (user_roles, required)


def _build_lts_017(size, rng):
    b = [f"SKU-{i}" for i in range(size)]
    a = [f"SKU-{rng.randint(0, size * 2)}" for _ in range(size)]
    return (a, b)


def _build_lts_018(size, rng):
    vocab = [f"w{i}" for i in range(max(4, size // 5))]
    tokens = [rng.choice(vocab) for _ in range(size)]
    banned = [(rng.choice(vocab), rng.choice(vocab)) for _ in range(max(1, size // 3))]
    return (tokens, 2, banned)


def _build_lts_019(size, rng):
    slots = [f"slot_{i:04d}" for i in range(size)]
    booked = slots[:-1] if size > 0 else []
    return (slots, booked)


def _build_lts_020(size, rng):
    codes = [f"E{rng.randint(0, max(1, size // 2))}" for _ in range(size)]
    return (codes,)


def _build_nl_011(size, rng):
    payments = [{"ref": f"P{i}", "vendor": f"V{i % max(1, size // 5)}", "amount": i * 10} for i in range(size)]
    invoices = [{"id": f"I{i}", "vendor": f"V{i % max(1, size // 5)}", "amount": (i * 10) if i % 2 == 0 else -1}
                for i in range(size)]
    return (invoices, payments)


def _build_nl_012(size, rng):
    values = [rng.randint(-100, 100) for _ in range(size)]
    win = max(2, size // 4)
    return (values, win)


def _build_nl_013(size, rng):
    strings = ["".join(rng.choices("abcdef", k=rng.randint(2, 6))) for _ in range(size)]
    return (strings,)


def _build_nl_014(size, rng):
    values = [rng.randint(-50, 50) for _ in range(size)]
    win = max(2, size // 4)
    return (values, win, 0)


def _build_nl_015(size, rng):
    rects = []
    for i in range(size):
        x1 = i * 10
        y1 = (i % 5) * 20
        rects.append((x1, y1, x1 + 5, y1 + 5))
    return (rects,)


def _build_nl_016(size, rng):
    zones = [{"sku": f"S{i}", "zone": f"Z{i % 10}"} for i in range(size)]
    shipments = [{"sku": f"S{rng.randint(0, size + 10)}", "qty": rng.randint(1, 5)} for _ in range(size)]
    return (shipments, zones)


def _build_nl_017(size, rng):
    sessions = [(f"u{i}", f"10.0.0.{i % 250}") for i in range(size)]
    if size >= 2:
        sessions[-1] = sessions[size // 2]
    return (sessions,)


def _build_nl_018(size, rng):
    return ([rng.randint(0, 1000) for _ in range(size)],)


def _build_nl_019(size, rng):
    windows = [(i * 3, i * 3 + rng.randint(1, 6)) for i in range(size)]
    rng.shuffle(windows)
    return (windows,)


def _build_nl_020(size, rng):
    words = sorted({f"pre{i % 20}_{w}" for i, w in enumerate(_rand_words(rng, size, min_len=2, max_len=5))})
    queries = [f"pre{i % 25}" for i in range(max(1, size // 5))]
    return (words, queries)


def _build_li_011(size, rng):
    return ([rng.uniform(-100.0, 100.0) for _ in range(size)],)


def _build_li_012(size, rng):
    prices = [round(rng.uniform(1.0, 500.0), 2) for _ in range(size)]
    config = {"tiers": {"gold": {"discount": 0.15}, "silver": {"discount": 0.05}}}
    return (prices, config, "gold")


def _build_li_013(size, rng):
    paths = [f"/api/v1/items/{i}" for i in range(size)]
    return (paths, "  HTTPS://API.EXAMPLE.COM///  ")


def _build_li_014(size, rng):
    samples = [rng.uniform(-10.0, 10.0) for _ in range(size)]
    meta = {"gain": 1.25, "scale": 0.8, "offset": 0.5}
    return (samples, meta)


def _build_li_015(size, rng):
    exts = [".py", ".txt", ".log", ".md", ".csv"]
    names = [f"mod_{i:04d}{rng.choice(exts)}" for i in range(size)]
    return (names, r"mod_\d+", [".py", ".log"])


def _build_li_016(size, rng):
    base = datetime.datetime(2025, 1, 1)
    stamps = [(base + datetime.timedelta(minutes=rng.randint(0, 10000))).isoformat() for _ in range(size)]
    cutoff = (base + datetime.timedelta(minutes=5000)).isoformat()
    return (stamps, cutoff)


def _build_li_017(size, rng):
    w_len = max(2, min(40, size // 5))
    weights = [rng.uniform(0.5, 5.0) for _ in range(w_len)]
    rows = [[rng.uniform(0.0, 10.0) for _ in range(w_len)] for _ in range(size)]
    return (rows, weights)


def _build_li_018(size, rng):
    points = [(rng.uniform(-100.0, 100.0), rng.uniform(-100.0, 100.0)) for _ in range(size)]
    return (points, math.pi / 6.0)


def _build_li_019(size, rng):
    defaults = {"Accept": "application/json", "X-Client": "greencode", "User-Agent": "bench/1.0"}
    overrides = {"X-Client": "phase4", "Cache-Control": "no-cache"}
    endpoints = [{"path": f"/v1/res/{i}", "headers": {"X-Req": str(i)}} for i in range(size)]
    return (endpoints, defaults, overrides)


def _build_li_020(size, rng):
    vocab = [f"tok{i}" for i in range(50)]
    docs = [" ".join(rng.choices(vocab, k=15)) for _ in range(size)]
    query = " ".join(rng.choices(vocab, k=10))
    return (docs, query)


def _build_rl_011(size, rng):
    depts = [f"dept_{i % max(2, size // 10)}" for i in range(size)]
    employees = [{"dept": d, "salary": rng.randint(40000, 180000)} for d in depts]
    return (employees,)


def _build_rl_012(size, rng):
    alpha = string.ascii_lowercase
    text = "".join(rng.choices(alpha, k=size))
    return (text, max(2, size // 20))


def _build_rl_013(size, rng):
    readings = [(f"dev_{i % max(2, size // 10)}", rng.randint(-50, 150)) for i in range(size)]
    return (readings,)


def _build_rl_014(size, rng):
    aliases = [(f"a{i}", f"a{i + 1}") for i in range(size)]
    requests = [f"a{max(0, size - 1 - (i % max(1, min(5, size))))}" for i in range(size)]
    return (aliases, requests)


def _build_rl_015(size, rng):
    codes = [f"C{i}" for i in range(size)]
    discounts = [float((i % 30) + 1) for i in range(size)]
    orders = [rng.choice(codes) if rng.random() < 0.7 else f"MISS{i}" for i in range(size)]
    return (orders, codes, discounts)


def _build_rl_016(size, rng):
    pool = [100, 200, 201, 301, 404, 500, 999]
    return ([rng.choice(pool) for _ in range(size)],)


def _build_rl_017(size, rng):
    alpha = string.ascii_lowercase
    s1 = "".join(rng.choices(alpha, k=size))
    s2 = list(s1)
    rng.shuffle(s2)
    return (s1, "".join(s2))


def _build_rl_018(size, rng):
    keys = [f"k{rng.randint(0, max(1, size // 5))}" for _ in range(size)]
    return (keys, 3)


def _build_rl_019(size, rng):
    brackets = [(90, "A"), (80, "B"), (70, "C"), (60, "D")]
    scores = [rng.randint(0, 100) for _ in range(size)]
    return (scores, brackets)


def _build_rl_020(size, rng):
    n_users = max(4, size // 5)
    edges = [(f"u{rng.randint(0, n_users - 1)}", f"u{rng.randint(0, n_users - 1)}") for _ in range(size)]
    pairs = [(f"u{rng.randint(0, n_users - 1)}", f"u{rng.randint(0, n_users - 1)}") for _ in range(max(1, size // 4))]
    return (edges, pairs)


SPECS_PHASE4 = {
    "LTS_011": {"workloads": [(10, "10 muted"), (200, "200 muted"), (1500, "1500 muted")], "build": _build_lts_011},
    "LTS_012": {"workloads": [(5, "5 cols"), (100, "100 cols"), (1000, "1000 cols")], "build": _build_lts_012},
    "LTS_013": {"workloads": [(10, "10 exts"), (200, "200 exts"), (1200, "1200 exts")], "build": _build_lts_013},
    "LTS_014": {"workloads": [(10, "10 records"), (200, "200 records"), (2000, "2000 records")], "build": _build_lts_014},
    "LTS_015": {"workloads": [(10, "10 nodes"), (150, "150 nodes"), (800, "800 nodes")], "build": _build_lts_015},
    "LTS_016": {"workloads": [(5, "5 roles"), (100, "100 roles"), (1500, "1500 roles")], "build": _build_lts_016},
    "LTS_017": {"workloads": [(10, "10 skus"), (200, "200 skus"), (2000, "2000 skus")], "build": _build_lts_017},
    "LTS_018": {"workloads": [(10, "10 tokens"), (150, "150 tokens"), (800, "800 tokens")], "build": _build_lts_018},
    "LTS_019": {"workloads": [(10, "10 slots"), (200, "200 slots"), (2000, "2000 slots")], "build": _build_lts_019},
    "LTS_020": {"workloads": [(10, "10 codes"), (200, "200 codes"), (2000, "2000 codes")], "build": _build_lts_020},

    "NL_011": {"workloads": [(10, "10 invoices"), (150, "150 invoices"), (1000, "1000 invoices")], "build": _build_nl_011},
    "NL_012": {"workloads": [(10, "10 values"), (200, "200 values"), (1000, "1000 values")], "build": _build_nl_012},
    "NL_013": {"workloads": [(10, "10 strings"), (100, "100 strings"), (400, "400 strings")], "build": _build_nl_013},
    "NL_014": {"workloads": [(10, "10 values"), (200, "200 values"), (1000, "1000 values")], "build": _build_nl_014},
    "NL_015": {"workloads": [(10, "10 rects"), (100, "100 rects"), (400, "400 rects")], "build": _build_nl_015},
    "NL_016": {"workloads": [(10, "10 shipments"), (200, "200 shipments"), (1200, "1200 shipments")], "build": _build_nl_016},
    "NL_017": {"workloads": [(10, "10 sessions"), (150, "150 sessions"), (800, "800 sessions")], "build": _build_nl_017},
    "NL_018": {"workloads": [(10, "10 scores"), (150, "150 scores"), (800, "800 scores")], "build": _build_nl_018},
    "NL_019": {"workloads": [(10, "10 windows"), (150, "150 windows"), (800, "800 windows")], "build": _build_nl_019},
    "NL_020": {"workloads": [(10, "10 words"), (200, "200 words"), (1000, "1000 words")], "build": _build_nl_020},

    "LI_011": {"workloads": [(10, "10 values"), (150, "150 values"), (800, "800 values")], "build": _build_li_011},
    "LI_012": {"workloads": [(10, "10 prices"), (200, "200 prices"), (2000, "2000 prices")], "build": _build_li_012},
    "LI_013": {"workloads": [(10, "10 paths"), (200, "200 paths"), (2000, "2000 paths")], "build": _build_li_013},
    "LI_014": {"workloads": [(10, "10 samples"), (200, "200 samples"), (2000, "2000 samples")], "build": _build_li_014},
    "LI_015": {"workloads": [(10, "10 files"), (200, "200 files"), (2000, "2000 files")], "build": _build_li_015},
    "LI_016": {"workloads": [(10, "10 stamps"), (200, "200 stamps"), (2000, "2000 stamps")], "build": _build_li_016},
    "LI_017": {"workloads": [(10, "10 rows"), (100, "100 rows"), (600, "600 rows")], "build": _build_li_017},
    "LI_018": {"workloads": [(10, "10 points"), (200, "200 points"), (2000, "2000 points")], "build": _build_li_018},
    "LI_019": {"workloads": [(10, "10 endpoints"), (200, "200 endpoints"), (2000, "2000 endpoints")], "build": _build_li_019},
    "LI_020": {"workloads": [(10, "10 docs"), (200, "200 docs"), (1500, "1500 docs")], "build": _build_li_020},

    "RL_011": {"workloads": [(10, "10 employees"), (200, "200 employees"), (1500, "1500 employees")], "build": _build_rl_011},
    "RL_012": {"workloads": [(10, "10 chars"), (200, "200 chars"), (2000, "2000 chars")], "build": _build_rl_012},
    "RL_013": {"workloads": [(10, "10 readings"), (200, "200 readings"), (1500, "1500 readings")], "build": _build_rl_013},
    "RL_014": {"workloads": [(10, "10 aliases"), (100, "100 aliases"), (500, "500 aliases")], "build": _build_rl_014},
    "RL_015": {"workloads": [(10, "10 orders"), (200, "200 orders"), (1500, "1500 orders")], "build": _build_rl_015},
    "RL_016": {"workloads": [(10, "10 codes"), (200, "200 codes"), (2000, "2000 codes")], "build": _build_rl_016},
    "RL_017": {"workloads": [(10, "10 chars"), (200, "200 chars"), (1500, "1500 chars")], "build": _build_rl_017},
    "RL_018": {"workloads": [(10, "10 keys"), (200, "200 keys"), (2000, "2000 keys")], "build": _build_rl_018},
    "RL_019": {"workloads": [(10, "10 scores"), (200, "200 scores"), (2000, "2000 scores")], "build": _build_rl_019},
    "RL_020": {"workloads": [(10, "10 edges"), (150, "150 edges"), (800, "800 edges")], "build": _build_rl_020},
}
