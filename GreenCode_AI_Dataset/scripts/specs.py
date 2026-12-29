"""Per-function inputs: correctness cases, random cases and benchmark workloads across all 40 functions.

"contract" inputs follow the documented input types and must match exactly.
"probe" inputs break the contract; differences are recorded but do not fail a candidate.
"""
import random

WORDS = ["", "a", "b", "A", "tea", "eat", "x y", "é"]


def _ignore(value):
    return None


def _lts4_random(r):
    pool = [f"C{i}" for i in range(r.randint(1, 8))]
    pick = lambda k: [r.choice(pool) for _ in range(r.randint(0, k))]
    return ({f"K{i}": pick(5) for i in range(r.randint(0, 6))}, pick(8))


def _lts4_work(n, r):
    courses, done = n
    completed = [f"C{i}" for i in range(done)]
    pool = [f"C{i}" for i in range(done * 2)]
    return ({f"K{i}": [r.choice(pool) for _ in range(5)] for i in range(courses)}, completed)


def _lts6_random(r):
    nodes = [f"R{i}" for i in range(r.randint(1, 7))]
    g = {u: [r.choice(nodes) for _ in range(r.randint(0, 4))] for u in nodes}
    return (g, r.choice(nodes))


def _lts6_work(n, r):
    nodes = [f"R{i}" for i in range(n)]
    g = {u: [r.choice(nodes) for _ in range(4)] for u in nodes}
    return (g, nodes[0])


def _bookings(r):
    out = []
    for i in range(r.randint(0, 7)):
        start = r.randint(0, 10)
        out.append((f"b{i}", start, start + r.randint(1, 5)))
    return (out,)


def _bookings_work(n, r):
    return ([(f"b{i}", s := r.randint(0, n * 5), s + r.randint(1, 10)) for i in range(n)],)


def _matrix_rand(r):
    rows_a = r.randint(0, 4)
    cols_a = r.randint(1, 4) if rows_a else 0
    rows_b = cols_a if r.random() < 0.8 else cols_a + 1
    cols_b = r.randint(1, 4) if rows_b else 0
    a = [[r.randint(-5, 5) for _ in range(cols_a)] for _ in range(rows_a)]
    b = [[r.randint(-5, 5) for _ in range(cols_b)] for _ in range(rows_b)]
    return (a, b)


def _matrix_work(n, r):
    a = [[r.randint(-5, 5) for _ in range(n)] for _ in range(n)]
    b = [[r.randint(-5, 5) for _ in range(n)] for _ in range(n)]
    return (a, b)


SPECS = {
    # ── list_to_set ───────────────────────────────────────────────────────────
    "LTS_001": dict(
        contract=[([], ["x.com"]), (["a@ok.io", "b@X.COM", "bad", "a@ok.io"], ["x.com"])],
        random=lambda r: ([f"u{i}@d{r.randint(0, 5)}.com" if r.random() < 0.85 else "invalid" for i in range(r.randint(0, 15))],
                          [f"d{r.randint(0, 5)}.com" for _ in range(r.randint(0, 6))]),
        probe=[],
        workloads=[(n, f"{n} emails, {n} blocked domains") for n in (10, 200, 1500)],
        build=lambda n, r: ([f"u{i}@d{r.randrange(n * 2)}.com" for i in range(n)],
                            [f"d{i}.com" for i in range(n)])),
    "LTS_002": dict(
        contract=[([],), ([3, 1, 3, 2, 1],)],
        random=lambda r: ([r.randint(0, 8) for _ in range(r.randint(0, 15))],),
        probe=[],
        workloads=[(n, f"{n} items with ~{max(2, n // 3)} unique") for n in (10, 200, 1500)],
        build=lambda n, r: ([r.randrange(max(2, n // 3)) for _ in range(n)],)),
    "LTS_003": dict(
        contract=[("",), ("The end of a day",)],
        random=lambda r: (" ".join(r.choice(["a", "an", "the", "of", "to", "cat", "dog", "run"]) for _ in range(r.randint(0, 15))),),
        probe=[],
        workloads=[(n, f"{n}-word sentence") for n in (10, 200, 2000)],
        build=lambda n, r: (" ".join(r.choice(["a", "an", "the", "of", "to", "cat", "dog", "run"]) for _ in range(n)),)),
    "LTS_004": dict(
        contract=[({}, []), ({"A": []}, []), ({"B": ["A", "A"]}, []), ({"B": ["A"]}, ["A", "A"]),
                  ({"Z": ["y", "x"], "A": ["x"]}, ["q"])],
        random=_lts4_random,
        probe=[({"A": ["x"]}, None), ({"A": [["u"]]}, [["u"]]), ({}, None), (None, [])],
        workloads=[((10, 10), "10 courses x 5 prereqs, 10 completed"),
                   ((100, 200), "100 courses x 5 prereqs, 200 completed"),
                   ((300, 2000), "300 courses x 5 prereqs, 2000 completed")],
        build=_lts4_work),
    "LTS_005": dict(
        contract=[([], []), ([{"ip": "1"}, {"ip": "2"}, {"ip": "3"}], ["3", "2"])],
        random=lambda r: ([{"ip": f"10.0.0.{r.randint(0, 10)}"} for _ in range(r.randint(0, 15))],
                          [f"10.0.0.{r.randint(0, 10)}" for _ in range(r.randint(0, 6))]),
        probe=[],
        workloads=[(n, f"{n} events, {n} flagged IPs, match near end") for n in (10, 200, 1500)],
        build=lambda n, r: ([{"ip": f"10.0.{i // 256}.{i % 256}"} for i in range(n)],
                            [f"192.168.{i // 256}.{i % 256}" for i in range(n - 1)] + [f"10.0.{(n - 1) // 256}.{(n - 1) % 256}"])),
    "LTS_006": dict(
        contract=[({}, "a"), ({"a": ["b", "c", "b"], "b": ["a", "d"], "c": ["c"]}, "a")],
        random=_lts6_random,
        probe=[],
        workloads=[(n, f"{n}-node graph, avg degree 4") for n in (10, 150, 800)],
        build=_lts6_work),
    "LTS_007": dict(
        contract=[([], []), (["a", "z", "a"], ["a"])],
        random=lambda r: ([f"S{r.randint(0, 10)}" for _ in range(r.randint(0, 15))],
                          [f"S{r.randint(0, 10)}" for _ in range(r.randint(0, 8))]),
        probe=[],
        workloads=[(n, f"{n} scans against {n} catalog SKUs") for n in (10, 200, 1500)],
        build=lambda n, r: ([f"SKU-{r.randrange(n * 2)}" for _ in range(n)],
                            [f"SKU-{i}" for i in range(n)])),
    "LTS_008": dict(
        contract=[([0] * 9,), ([1, 2, 3, 4, 5, 6, 7, 8, 9],), ([5, 0, 5],)],
        random=lambda r: ([r.randint(0, 9) for _ in range(r.randint(0, 9))],),
        probe=[],
        workloads=[(n, f"Sudoku-like row of length {n}") for n in (3, 9, 9)],
        build=lambda n, r: ([i + 1 for i in range(n)],)),
    "LTS_009": dict(
        contract=[(["a", "b", "a"], ["b"], ["c", "c", "a"]), (["a"], ["a"], ["a"])],
        random=lambda r: ([f"t{r.randint(0, 8)}" for _ in range(r.randint(0, 10))],
                          [f"t{r.randint(0, 8)}" for _ in range(r.randint(0, 6))],
                          [f"t{r.randint(0, 8)}" for _ in range(r.randint(0, 6))]),
        probe=[],
        workloads=[(n, f"{n} tags, {n // 2} removals, {n // 2} additions") for n in (10, 200, 1500)],
        build=lambda n, r: ([f"t{r.randrange(n)}" for _ in range(n)],
                            [f"t{i}" for i in range(0, n, 2)],
                            [f"n{i}" for i in range(n // 2)])),
    "LTS_010": dict(
        contract=[("",), ("aaaa",), ("abcabcbb",), ("pwwkew",)],
        random=lambda r: ("".join(r.choice("abcdefg123") for _ in range(r.randint(0, 20))),),
        probe=[],
        workloads=[(n, f"string of length {n}") for n in (10, 200, 2000)],
        build=lambda n, r: ("".join(chr(65 + (i % 50)) for i in range(n)),)),

    # ── nested_loops ──────────────────────────────────────────────────────────
    "NL_001": dict(
        contract=[([], 0), ([1], 2), ([2, 2, 2], 4), ([0, 0], 0), ([-3, 3, -3], 0), ([1, 2], 99),
                  ([10**30, -10**30], 0)],
        random=lambda r: ([r.randint(-5, 5) for _ in range(r.randint(0, 14))], r.randint(-8, 8)),
        probe=[([0.1, 0.2], 0.30000000000000004), ([1, None], 3), ([[1], [2]], 3), (None, 1),
               ([float("inf"), 1.0], float("inf"))],
        workloads=[(n, f"{n} ints in [-{n}, {n}], target 0, sparse matches") for n in (10, 200, 2000)],
        build=lambda n, r: ([r.randint(-n, n) for _ in range(n)], 0)),
    "NL_002": dict(
        contract=[([], []), ([{"order_id": 1, "customer_id": 7}], [{"id": 7, "name": "Asha"}])],
        random=lambda r: ([{"order_id": i, "customer_id": r.randint(1, 8)} for i in range(r.randint(0, 10))],
                          [{"id": r.randint(1, 8), "name": f"C{i}"} for i in range(r.randint(0, 8))]),
        probe=[],
        workloads=[(n, f"{n} orders joined with {n} customers") for n in (10, 200, 1500)],
        build=lambda n, r: ([{"order_id": i, "customer_id": r.randrange(n)} for i in range(n)],
                            [{"id": i, "name": f"Cust-{i}"} for i in range(n)])),
    "NL_003": dict(
        contract=[([],), ([("a", 1, 3), ("b", 3, 5), ("c", 2, 4)],), ([("a", 1, 2), ("a", 1, 2)],)],
        random=_bookings,
        probe=[],
        workloads=[(n, f"{n} room bookings, sparse overlaps") for n in (10, 150, 800)],
        build=_bookings_work),
    "NL_004": dict(
        contract=[([], []), ([[1, 2], [3, 4]], [[5, 6], [7, 8]])],
        random=_matrix_rand,
        probe=[],
        workloads=[(n, f"{n}x{n} dense integer matrices") for n in (4, 20, 60)],
        build=_matrix_work),
    "NL_005": dict(
        contract=[([],), ([(1, 1)],), ([(0, 0), (1, 0), (5, 0), (0, 5)],)],
        random=lambda r: ([(r.randint(-20, 20), r.randint(-20, 20)) for _ in range(r.randint(0, 12))],),
        probe=[],
        workloads=[(n, f"{n} 2D points") for n in (10, 100, 400)],
        build=lambda n, r: ([(r.randint(-1000, 1000), r.randint(-1000, 1000)) for _ in range(n)],)),
    "NL_006": dict(
        contract=[([],), ([5, 2, 6, 1],), ([-1, -1],)],
        random=lambda r: ([r.randint(-20, 20) for _ in range(r.randint(0, 15))],),
        probe=[],
        workloads=[(n, f"{n} ints") for n in (10, 200, 1500)],
        build=lambda n, r: ([r.randint(-1000, 1000) for _ in range(n)],)),
    "NL_007": dict(
        contract=[([], [1]), ([5], []), ([5, 0], [8, 2])],
        random=lambda r: ([r.randint(-20, 20) for _ in range(r.randint(0, 10))],
                          [r.randint(-20, 20) for _ in range(r.randint(0, 10))]),
        probe=[],
        workloads=[(n, f"{n} stores, {n} warehouses") for n in (10, 200, 1500)],
        build=lambda n, r: ([r.randint(-10000, 10000) for _ in range(n)],
                            [r.randint(-10000, 10000) for _ in range(n)])),
    "NL_008": dict(
        contract=[([],), ([-3, -1, -2],), ([2, -1, 3, -5, 1],)],
        random=lambda r: ([r.randint(-10, 10) for _ in range(r.randint(0, 15))],),
        probe=[],
        workloads=[(n, f"{n} daily profits") for n in (10, 150, 800)],
        build=lambda n, r: ([r.randint(-100, 100) for _ in range(n)],)),
    "NL_009": dict(
        contract=[([], ["a"]), (["ca", "", "x"], ["cat", "dog", "car"])],
        random=lambda r: ([r.choice(["a", "ab", "c", ""]) for _ in range(r.randint(0, 6))],
                          [r.choice(["ab", "ac", "ba", "ca", "cat"]) for _ in range(r.randint(0, 12))]),
        probe=[],
        workloads=[(n, f"{max(5, n // 4)} prefix queries over {n} words") for n in (10, 200, 1200)],
        build=lambda n, r: ([f"w{i % 20}"[:2] for i in range(max(5, n // 4))],
                            [f"w{i % 50}_{i}" for i in range(n)])),
    "NL_010": dict(
        contract=[([],), (["tea", "eat", "tan", "ate", "Tea"],)],
        random=lambda r: ([r.choice(["tea", "eat", "ate", "tan", "nat", "cat", "act"]) for _ in range(r.randint(0, 12))],),
        probe=[],
        workloads=[(n, f"{n} words") for n in (10, 150, 800)],
        build=lambda n, r: ([r.choice(["tea", "eat", "ate", "tan", "nat", "cat", "act", "dog", "god", "xyz"]) for _ in range(n)],)),

    # ── loop_invariant ────────────────────────────────────────────────────────
    "LI_001": dict(
        contract=[([],), ([5],), ([0],), ([0, 0],), ([-1, -5],), ([50, 25, 50],), ([1.5, 3.0],),
                  ([-2, 0],)],
        random=lambda r: ([r.randint(-20, 100) for _ in range(r.randint(0, 12))],),
        probe=[([1, "a"],), (None,), ([float("nan"), 1.0],), ((),)],
        workloads=[(n, f"{n} ints in [1, 100]") for n in (10, 200, 2000)],
        build=lambda n, r: ([r.randint(1, 100) for _ in range(n)],)),
    "LI_002": dict(
        contract=[([], {}, "EUR", 0.1), ([10, 0], {"EUR": 2}, "EUR", 0.5)],
        random=lambda r: ([round(r.uniform(0, 100), 2) for _ in range(r.randint(0, 12))],
                          {"EUR": 1.1, "USD": 1.0}, r.choice(["EUR", "USD"]), 0.15),
        probe=[],
        workloads=[(n, f"{n} prices") for n in (10, 200, 2000)],
        build=lambda n, r: ([round(r.uniform(1, 500), 2) for _ in range(n)], {"EUR": 1.12}, "EUR", 0.08)),
    "LI_003": dict(
        contract=[([], ["a"]), ([" hi ", "x"], ["api", "auth"])],
        random=lambda r: ([f" msg {i} " for i in range(r.randint(0, 12))],
                          [f"svc{i}" for i in range(r.randint(0, 8))]),
        probe=[],
        workloads=[(n, f"{n} log lines, 8-segment service path") for n in (10, 200, 2000)],
        build=lambda n, r: ([f"  event {i} ok  " for i in range(n)],
                            ["edge", "gw", "auth", "v2", "us", "east", "prod", "node1"])),
    "LI_004": dict(
        contract=[(10, 45, []), (10, 0, [0, 1])],
        random=lambda r: (r.uniform(1, 100), r.uniform(0, 90), [round(r.uniform(0, 5), 2) for _ in range(r.randint(0, 12))]),
        probe=[],
        workloads=[(n, f"{n} time samples") for n in (10, 200, 2000)],
        build=lambda n, r: (50.0, 45.0, [i * 0.01 for i in range(n)])),
    "LI_005": dict(
        contract=[([],), ([2, 2],), ([1, 5, 9, 9],)],
        random=lambda r: ([r.randint(-50, 50) for _ in range(r.randint(0, 14))],),
        probe=[],
        workloads=[(n, f"{n} sensor readings") for n in (10, 200, 2000)],
        build=lambda n, r: ([r.randint(0, 1000) for _ in range(n)],)),
    "LI_006": dict(
        contract=[([], "AB"), (["AB-1 and AB-22", "XY-3"], "AB"), (["a.b-4 aXb-5"], "a.b")],
        random=lambda r: ([f"AB-{i} XY-{i + 1}" for i in range(r.randint(0, 12))], "AB"),
        probe=[],
        workloads=[(n, f"{n} log lines") for n in (10, 200, 2000)],
        build=lambda n, r: ([f"PROJ-{i} ok PROJ-{i + 10}" for i in range(n)], "PROJ")),
    "LI_007": dict(
        contract=[([], 0, 259), ([[]], 0, 259), ([[0, 128, 255]], 0, 0)],
        random=lambda r: ([[r.randint(0, 255) for _ in range(r.randint(0, 6))] for _ in range(r.randint(0, 6))],
                          r.randint(-20, 20), r.randint(-50, 50)),
        probe=[],
        workloads=[(n, f"{n}x{n} grayscale pixels") for n in (4, 32, 100)],
        build=lambda n, r: ([[r.randint(0, 255) for _ in range(n)] for _ in range(n)], 10, 25)),
    "LI_008": dict(
        contract=[(100, 0.12, 10, 0), (100, 0.12, 10, 2)],
        random=lambda r: (1000.0, 0.06, 100.0, r.randint(0, 24)),
        probe=[],
        workloads=[(n, f"{n} months projection") for n in (10, 200, 2000)],
        build=lambda n, r: (1000.0, 0.06, 100.0, n)),
    "LI_009": dict(
        contract=[([], {"limits": {"max": 5}, "scale": 2}, _ignore)],
        random=lambda r: ([r.randint(0, 100) for _ in range(r.randint(0, 12))],
                          {"limits": {"max": 45}, "scale": 2}, _ignore),
        probe=[],
        workloads=[(n, f"{n} int readings, about 10% rejected, no-op callback") for n in (10, 200, 2000)],
        build=lambda n, r: ([r.randint(1, 100) for _ in range(n)],
                            {"limits": {"max": 45}, "scale": 2}, _ignore)),
    "LI_010": dict(
        contract=[([1, 0], []), ([1, 0], [[2, 0], [0, 3], [0, 0]])],
        random=lambda r: ([r.randint(-5, 5) for _ in range(4)],
                          [[r.randint(-5, 5) for _ in range(4)] for _ in range(r.randint(0, 10))]),
        probe=[],
        workloads=[(n, f"{n} documents of dim 32") for n in (10, 200, 1500)],
        build=lambda n, r: ([r.uniform(-1, 1) for _ in range(32)],
                            [[r.uniform(-1, 1) for _ in range(32)] for _ in range(n)])),

    # ── repeated_lookup ───────────────────────────────────────────────────────
    "RL_001": dict(
        contract=[([],), (["a"],), (["a", "a", "a"],), (["b", "a", "b"],), (["A", "a", ""],)],
        random=lambda r: ([r.choice(WORDS) for _ in range(r.randint(0, 25))],),
        probe=[([["u"]],), (None,), ([1, 1.0, True],), ("abca",)],
        workloads=[(n, f"{n} words, about {max(2, n // 4)} distinct") for n in (10, 200, 2000)],
        build=lambda n, r: ([f"w{r.randrange(max(2, n // 4))}" for _ in range(n)],)),
    "RL_002": dict(
        contract=[("",), ("aabb",), ("swiss",)],
        random=lambda r: ("".join(r.choice("abcdefghij") for _ in range(r.randint(0, 25))),),
        probe=[],
        workloads=[(n, f"string of length {n}, unique char at end") for n in (10, 200, 2000)],
        build=lambda n, r: ("".join(chr(97 + (i % 25)) for i in range(max(0, n - 1))) + "z",)),
    "RL_003": dict(
        contract=[([], []), ([("pen", 3), ("pad", 1)], [("pen", 10), ("pad", 25), ("pen", 99)])],
        random=lambda r: ([(f"i{r.randint(0, 4)}", r.randint(1, 5)) for _ in range(r.randint(0, 8))],
                          [(f"i{k}", r.randint(10, 100)) for k in range(5)]),
        probe=[],
        workloads=[(n, f"{n} cart items, {n} catalog entries") for n in (10, 200, 1500)],
        build=lambda n, r: ([(f"item-{r.randrange(n)}", r.randint(1, 5)) for _ in range(n)],
                            [(f"item-{i}", (i % 100) + 1) for i in range(n)])),
    "RL_004": dict(
        contract=[(["a"], []), (["a", "b"], [["a", "a"], []])],
        random=lambda r: ([f"s{i}" for i in range(r.randint(0, 6))],
                          [[f"s{r.randint(0, 5)}" for _ in range(r.randint(0, 6))] for _ in range(r.randint(0, 6))]),
        probe=[],
        workloads=[(n, f"{n} students, {max(5, n // 5)} sessions") for n in (10, 150, 800)],
        build=lambda n, r: ([f"s{i}" for i in range(n)],
                            [[f"s{r.randrange(n)}" for _ in range(max(5, n // 4))] for _ in range(max(5, n // 5))])),
    "RL_005": dict(
        contract=[([],), (["y", "x", "x", "y"],), (["a", "b", "b"],)],
        random=lambda r: ([r.choice(["a", "b", "c", "d"]) for _ in range(r.randint(0, 15))],),
        probe=[],
        workloads=[(n, f"{n} votes, {max(2, n // 4)} candidates") for n in (10, 200, 2000)],
        build=lambda n, r: ([f"c{r.randrange(max(2, n // 4))}" for _ in range(n)],)),
    "RL_006": dict(
        contract=[({}, []), ({"a": 1}, [("a", 2), ("b", -1), ("b", 4)])],
        random=lambda r: ({f"p{i}": r.randint(0, 10) for i in range(r.randint(0, 5))},
                          [(f"p{r.randint(0, 6)}", r.randint(-5, 5)) for _ in range(r.randint(0, 10))]),
        probe=[],
        workloads=[(n, f"{n} score events") for n in (10, 200, 2000)],
        build=lambda n, r: ({f"p{i}": i for i in range(max(2, n // 4))},
                            [(f"p{r.randrange(max(2, n // 2))}", r.randint(-5, 10)) for _ in range(n)])),
    "RL_007": dict(
        contract=[([],), ([70, 90, 70, 50],)],
        random=lambda r: ([r.randint(0, 100) for _ in range(r.randint(0, 15))],),
        probe=[],
        workloads=[(n, f"{n} scores") for n in (10, 200, 2000)],
        build=lambda n, r: ([r.randint(0, 500) for _ in range(n)],)),
    "RL_008": dict(
        contract=[([], [], []), ([("a", 5), ("z", 1), ("b", 1), ("a", 4)], ["a", "b", "a"], [2, 3, 100])],
        random=lambda r: ([(f"k{r.randint(0, 6)}", r.randint(1, 10)) for _ in range(r.randint(0, 8))],
                          [f"k{r.randint(0, 5)}" for _ in range(r.randint(0, 6))],
                          [r.randint(0, 5) for _ in range(6)]),
        probe=[],
        workloads=[(n, f"{n} requests, {n} inventory items") for n in (10, 200, 1500)],
        build=lambda n, r: ([(f"k{r.randrange(n)}", r.randint(1, 20)) for i in range(n)],
                            [f"k{i}" for i in range(n)],
                            [r.randint(0, 10) for _ in range(n)])),
    "RL_009": dict(
        contract=[("", ""), ("aa", "a"), ("ab a", "a ab")],
        random=lambda r: ("".join(r.choice("abcde ") for _ in range(r.randint(0, 10))),
                          "".join(r.choice("abcde ") for _ in range(r.randint(0, 15)))),
        probe=[],
        workloads=[(n, f"note of {n // 2} chars, magazine of {n} chars") for n in (10, 200, 2000)],
        build=lambda n, r: ("".join(chr(97 + (i % 26)) for i in range(n // 2)),
                            "".join(chr(97 + (i % 26)) for i in range(n)))),
    "RL_010": dict(
        contract=[([],), ([("x", 5), ("y", 2), ("x", -7)],)],
        random=lambda r: ([(r.choice(["a", "b", "c"]), r.randint(-20, 20)) for _ in range(r.randint(0, 15))],),
        probe=[],
        workloads=[(n, f"{n} ledger transactions") for n in (10, 200, 1500)],
        build=lambda n, r: ([(f"acc-{r.randrange(max(2, n // 10))}", r.randint(-100, 100)) for _ in range(n)],)),
}
