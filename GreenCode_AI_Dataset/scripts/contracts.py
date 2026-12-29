"""Inputs for strict differential testing across all 40 benchmark functions.

Every input the original handles is in scope; documented types do not narrow this.
Gen marks a one-shot iterator. Callback marks a callback with a given behaviour.
"""
from hypothesis import strategies as st


class Gen:
    def __init__(self, items):
        self.items = list(items)

    def __repr__(self):
        return f"Gen({self.items!r})"


class Callback:
    MODES = ("record", "raise", "raise_second", "raise_scale", "lower_max", "break_config",
             "append_value", "print")

    def __init__(self, mode):
        self.mode = mode

    def __repr__(self):
        return f"Callback({self.mode!r})"


NAN = float("nan")
INF = float("inf")
scalar = st.one_of(st.integers(-6, 6), st.sampled_from([0.1, 0.2, 0.3, -0.0, 2.0, NAN, INF, -INF]),
                   st.booleans(), st.none(), st.sampled_from(["", "a", "ab", "1"]))
number = st.one_of(st.integers(-6, 6), st.sampled_from([0.1, 0.2, 0.3, -0.0, 2.5, NAN, INF]))
item = st.one_of(scalar, st.lists(st.integers(0, 2), max_size=2))
ANY = st.one_of(st.none(), st.integers(-2, 2), st.text("ab1", max_size=4))


def containers(element):
    lists = st.lists(element, max_size=7)
    return st.one_of(lists, lists, lists.map(tuple), lists.map(Gen), ANY,
                     st.sets(st.integers(-3, 3), max_size=4),
                     st.dictionaries(st.integers(0, 4), st.integers(-3, 3), max_size=4))


text = st.sampled_from(["", "a", "b", "ab", "CS1", "CS101"])
prereq_list = st.one_of(st.lists(st.one_of(text, text, item), max_size=4), st.none(), text)
courses = st.one_of(st.dictionaries(text, prereq_list, max_size=3),
                    st.dictionaries(text, st.lists(text, max_size=4), max_size=3), st.none())
completed = st.one_of(st.lists(text, max_size=5), containers(item), st.just("CS101"))

config = st.one_of(
    st.fixed_dictionaries({"limits": st.fixed_dictionaries({"max": number}), "scale": number}),
    st.sampled_from([{}, {"limits": {}}, {"limits": {"max": 5}}, None,
                     {"limits": {"max": "a"}, "scale": 2}, {"limits": {"max": [1]}, "scale": 2}]))

email_str = st.sampled_from(["", "bad", "a@x.com", "B@X.COM", "u@ok.io", "a@b@c.com", "@d.com"])
word_str = st.sampled_from(["", "a", "an", "the", "of", "to", "The", "end", "day", "cat", "car", "dog", "tea", "eat", "ate", "tan"])
ip_str = st.sampled_from(["1", "2", "3", "10.0.0.1", ""])
event_dict = st.one_of(
    st.fixed_dictionaries({"ip": ip_str}),
    st.fixed_dictionaries({"ip": ip_str, "user": st.sampled_from(["a", "b"])}),
    st.just({}),
)
graph = st.dictionaries(
    st.sampled_from(["a", "b", "c", "d"]),
    st.lists(st.sampled_from(["a", "b", "c", "d"]), max_size=4),
    max_size=4,
)
point = st.tuples(number, number)
matrix = st.one_of(
    st.just([]),
    st.lists(st.lists(st.integers(-4, 4), min_size=1, max_size=3), min_size=1, max_size=3),
    st.lists(st.lists(st.integers(-3, 3), max_size=3), max_size=3),
)
order_dict = st.fixed_dictionaries({"order_id": st.integers(1, 5), "customer_id": st.one_of(st.integers(1, 4), st.none())})
cust_dict = st.fixed_dictionaries({"id": st.one_of(st.integers(1, 4), st.none()), "name": st.sampled_from(["Asha", "Bo", "Cy"])})
rates_dict = st.dictionaries(st.sampled_from(["EUR", "USD", "INR"]), number, max_size=3)

STRATEGIES = {
    # list_to_set
    "LTS_001": st.tuples(st.lists(email_str, max_size=8), st.lists(st.sampled_from(["x.com", "ok.io", "X.COM"]), max_size=4)),
    "LTS_002": st.tuples(st.one_of(st.lists(item, max_size=8), containers(item))),
    "LTS_003": st.tuples(st.one_of(st.text("aAbBeEoOtThH \t\n", max_size=24), st.sampled_from(["", "The end of a day", "a an the of to"]))),
    "LTS_004": st.tuples(courses, completed),
    "LTS_005": st.tuples(st.lists(event_dict, max_size=6), st.one_of(st.lists(ip_str, max_size=4), st.just("12"))),
    "LTS_006": st.tuples(graph, st.sampled_from(["a", "b", "z"])),
    "LTS_007": st.tuples(st.one_of(st.lists(text, max_size=8), st.lists(text, max_size=8).map(Gen)), st.one_of(st.lists(text, max_size=5), st.just("ab"))),
    "LTS_008": st.tuples(st.lists(st.integers(-1, 10), max_size=11)),
    "LTS_009": st.tuples(st.lists(text, max_size=6), st.lists(text, max_size=4), st.lists(text, max_size=4)),
    "LTS_010": st.tuples(st.text("abcde12", max_size=15)),
    # nested_loops
    "NL_001": st.tuples(st.one_of(st.lists(st.integers(-4, 4), max_size=8), containers(scalar)),
                        st.one_of(st.integers(-6, 6), scalar)),
    "NL_002": st.tuples(st.lists(order_dict, max_size=6), st.lists(cust_dict, max_size=6)),
    "NL_003": st.tuples(st.lists(st.tuples(st.sampled_from("abc"), st.integers(0, 6), st.integers(0, 9)), max_size=6)),
    "NL_004": st.tuples(matrix, matrix),
    "NL_005": st.tuples(st.lists(point, max_size=7)),
    "NL_006": st.tuples(st.lists(st.integers(-5, 5), max_size=8)),
    "NL_007": st.tuples(st.lists(st.integers(-10, 10), max_size=6), st.lists(st.integers(-10, 10), max_size=5)),
    "NL_008": st.tuples(st.lists(st.integers(-6, 6), max_size=8)),
    "NL_009": st.tuples(st.lists(word_str, max_size=5), st.lists(word_str, max_size=8)),
    "NL_010": st.tuples(st.lists(st.sampled_from(["", "a", "tea", "eat", "ate", "tan", "Tea"]), max_size=7)),
    # loop_invariant
    "LI_001": st.tuples(st.one_of(st.lists(number, max_size=7), containers(scalar))),
    "LI_002": st.tuples(st.lists(number, max_size=6), rates_dict, st.sampled_from(["EUR", "USD", "MISSING"]), number),
    "LI_003": st.tuples(st.lists(st.sampled_from([" hi ", "x", "  "]), max_size=6), st.lists(st.sampled_from(["api", "auth", ""]), max_size=4)),
    "LI_004": st.tuples(number, st.integers(-90, 90), st.lists(st.floats(0.0, 5.0, allow_nan=False), max_size=6)),
    "LI_005": st.tuples(st.lists(number, max_size=8)),
    "LI_006": st.tuples(st.lists(st.sampled_from(["AB-1 and AB-22", "XY-3", "a.b-4 aXb-5", ""]), max_size=6),
                        st.sampled_from(["AB", "a.b", "XY", ""])),
    "LI_007": st.tuples(st.lists(st.lists(st.integers(-10, 260), max_size=4), max_size=4), st.integers(-50, 50), st.integers(-255, 260)),
    "LI_008": st.tuples(st.floats(0, 1000, allow_nan=False), st.floats(0, 0.5, allow_nan=False), st.floats(-50, 50, allow_nan=False), st.integers(0, 6)),
    "LI_009": st.tuples(st.one_of(st.lists(st.integers(-5, 20), max_size=7), containers(scalar)),
                        config, st.sampled_from(Callback.MODES).map(Callback)),
    "LI_010": st.tuples(st.lists(st.integers(-3, 3), min_size=1, max_size=4), st.lists(st.lists(st.integers(-3, 3), min_size=1, max_size=4), max_size=5)),
    # repeated_lookup
    "RL_001": st.tuples(st.one_of(st.lists(text, max_size=8), containers(item))),
    "RL_002": st.tuples(st.text("abcde", max_size=12)),
    "RL_003": st.tuples(st.lists(st.tuples(text, st.integers(0, 5)), max_size=5), st.lists(st.tuples(text, st.integers(1, 50)), max_size=6)),
    "RL_004": st.tuples(st.lists(text, max_size=5), st.lists(st.lists(text, max_size=5), max_size=5)),
    "RL_005": st.tuples(st.lists(text, max_size=9)),
    "RL_006": st.tuples(st.dictionaries(text, st.integers(-10, 10), max_size=4), st.lists(st.tuples(text, st.integers(-5, 5)), max_size=6)),
    "RL_007": st.tuples(st.lists(st.integers(-5, 10), max_size=8)),
    "RL_008": st.tuples(st.lists(st.tuples(text, st.integers(0, 10)), max_size=5), st.lists(text, max_size=4), st.lists(st.integers(0, 10), max_size=4)),
    "RL_009": st.tuples(st.text("abc ", max_size=8), st.text("abc ", max_size=12)),
    "RL_010": st.tuples(st.lists(st.tuples(st.sampled_from(["x", "y", "z"]), st.integers(-10, 10)), max_size=8)),
}

_cfg = {"limits": {"max": 5}, "scale": 2}
_same_tags = ["a", "b"]
# Deterministic edge cases, always run.
EDGES = {
    "LTS_001": [([], ["x.com"]), (["a@ok.io", "b@X.COM", "bad", "a@ok.io"], ["x.com"]), (["a@b@c.com"], ["c.com"]), (["no_at"], [])],
    "LTS_002": [([],), ([3, 1, 3, 2, 1],), ([[1], [1]],), ([1, 1.0, True],), (Gen(["a", "b", "a"]),), ([NAN, NAN],)],
    "LTS_003": [("",), ("The end of a day",), ("a an the of to",), ("  A,  the! ",)],
    "LTS_004": [({}, []), ({}, None), ({"A": []}, None), ({"A": ["x"]}, None), (None, []),
                ({"A": ["CS1"]}, "CS101"), ({"A": [["u"]]}, [["u"]]), ({"A": [["u"]]}, ["a"]),
                ({"A": ["x", "x"]}, ["y", "y"]), ({"A": ["x"]}, Gen(["x"])),
                ({"A": ["y", "x"]}, Gen(["x", "y"])), ({"B": ["q"], "A": ["p"]}, []),
                ({"A": [1]}, [True]), ({"A": [NAN]}, [NAN])],
    "LTS_005": [([], []), ([{"ip": "1"}, {"ip": "2"}, {"ip": "3"}], ["3", "2"]), ([{}], []), ([{"ip": "1"}], "1")],
    "LTS_006": [({}, "a"), ({"a": ["b", "c", "b"], "b": ["a", "d"], "c": ["c"]}, "a"), ({"a": ["a"]}, "a")],
    "LTS_007": [([], []), (["a", "z", "a"], ["a"]), (Gen(["a", "b"]), ["b"]), (["a"], "ab"), ([[1]], [[1]])],
    "LTS_008": [([0] * 9,), ([1, 2, 3, 4, 5, 6, 7, 8, 9],), ([5, 0, 5],), ([10],), ([-1],), ([],)],
    "LTS_009": [(["a", "b", "a"], ["b"], ["c", "c", "a"]), (["a"], ["a"], ["a"]), (_same_tags, _same_tags, ["c"]), (["a"], "ab", ["c"])],
    "LTS_010": [("",), ("aaaa",), ("abcabcbb",), ("pwwkew",), ("dvdf",), ("éaé",)],
    "NL_001": [([], 0), ([], None), ([1], None), ([1, 2], None), ([0.1, 0.2], 0.1 + 0.2),
               ([0.1, 0.2], 0.3), ([0.3, 0.1], 0.4), ([INF, 1.0], INF), ([NAN, 1], NAN),
               ([1, None], 3), ([[1], [2]], [1, 2]), ([[1], [2]], 3), ("ab", "ab"), ((1, 2, 1), 2),
               (None, 1), (Gen([1, 2]), 3), ([10**30, -10**30], 0), ([True, 1], 2),
               ({0: 1, 1: 2}, 3), ([2, 2, 2], 4), ([2**53, 1], float(2**53))],
    "NL_002": [([], []), ([{"order_id": 1, "customer_id": 7}, {"order_id": 2, "customer_id": 9}],
                            [{"id": 7, "name": "Asha"}, {"id": 7, "name": "Dup"}]),
               ([{"order_id": 1, "customer_id": [1]}], [{"id": [1], "name": "Unhash"}])],
    "NL_003": [([],), ([("a", 1, 3), ("b", 3, 5), ("c", 2, 4)],), ([("a", 1, 2), ("a", 1, 2)],), (None,)],
    "NL_004": [([], []), ([[1, 2], [3, 4]], [[5, 6], [7, 8]]), ([[1, 2, 3]], [[1], [1], [1]]), ([[1, 2]], [[1, 2]])],
    "NL_005": [([],), ([(1, 1)],), ([(0, 0), (1, 0), (5, 0), (0, 5)],), ([(2, 2), (2, 2)],)],
    "NL_006": [([],), ([5, 2, 6, 1],), ([-1, -1],), ([1, 2, 3],)],
    "NL_007": [([], [1]), ([5], []), ([5, 0], [8, 2]), ([5], [2, 8]), ([5], [8, 8, 2])],
    "NL_008": [([],), ([-3, -1, -2],), ([2, -1, 3, -5, 1],), ([0],)],
    "NL_009": [([], ["a"]), (["ca", "", "x"], ["cat", "dog", "car"]), (["a", "a"], ["ab", "ac"])],
    "NL_010": [([],), (["tea", "eat", "tan", "ate", "Tea"],), (["a", "a"],)],
    "LI_001": [([],), (None,), (0,), (False,), ("",), ((),), ([0],), ([0, 0],), ([0.1, 0.2],),
               ([NAN, 1.0],), ([1.0, NAN],), ([1, "a"],), ([None],), (Gen([]),), (Gen([1, 2, 3]),),
               ((2, 4),), ({1, 2},), ({3: 0},), ([-0.0, 0.0],), ([10**400, 1.5],)],
    "LI_002": [([], {}, "EUR", 0.1), ([10, 0], {"EUR": 2}, "EUR", 0.5), ([10], {}, "EUR", 0.1), (Gen([1, 2]), {"EUR": 1.1}, "EUR", 0.2)],
    "LI_003": [([], ["a"]), ([" hi ", "x"], ["api", "auth"]), (["a"], []), (Gen([" x "]), ["a"])],
    "LI_004": [(10, 45, []), (10, 0, [0, 1]), (0, 90, [1.5]), (10, 30, Gen([0.5, 1.0]))],
    "LI_005": [([],), ([2, 2],), ([1, 5, 9, 9],), (Gen([1, 5, 9]),)],
    "LI_006": [([], "AB"), (["AB-1 and AB-22", "XY-3"], "AB"), (["a.b-4 aXb-5"], "a.b"), (["-1"], "")],
    "LI_007": [([], 0, 259), ([[]], 0, 259), ([[0, 128, 255]], 0, 0), ([[250, 5]], 20, 0), ([[1]], 0, 259)],
    "LI_008": [(100, 0.12, 10, 0), (100, 0.12, 10, 2), (100, 0, -10, 2), (100, 0.12, 10, -1)],
    "LI_009": [([], {}, Callback("record")), ([], None, Callback("record")),
               (None, _cfg, Callback("record")), ([1], {}, Callback("record")),
               ([11, 3, 12], _cfg, Callback("record")), ([11, 3], _cfg, None)]
              + [([11, 8, 12, 4], _cfg, Callback(mode)) for mode in Callback.MODES]
              + [(Gen([1, 11, 2]), _cfg, Callback("record"))],
    "LI_010": [([1, 0], []), ([1, 0], [[2, 0], [0, 3], [0, 0]]), ([0, 0], [[1, 1]]), ([0, 0], []), ([1, 0], Gen([[1, 0]]))],
    "RL_001": [([],), (None,), ("abca",), (("a", "a"),), (Gen(["a", "a"]),), ({"a"},),
               ({"a": 1},), ([["u"]],), ([1, 1.0, True],), ([NAN, NAN],), (["b", "a", "b"],), (5,)],
    "RL_002": [("",), ("aabb",), ("swiss",), ("a",)],
    "RL_003": [([], []), ([("pen", 3), ("pad", 1)], [("pen", 10), ("pad", 25), ("pen", 99)]), ([("no", 1)], []), ([([1], 2)], [([1], 10)])],
    "RL_004": [(["a"], []), (["a", "b"], [["a", "a"], []]), (["a"], Gen([["a"]])), ([[1]], [[[1]]])],
    "RL_005": [([],), (["y", "x", "x", "y"],), (["a", "b", "b"],), (["only"],)],
    "RL_006": [({}, []), ({"a": 1}, [("a", 2), ("b", -1), ("b", 4)])],
    "RL_007": [([],), ([70, 90, 70, 50],), ([10, 10],), (Gen([5, 10]),)],
    "RL_008": [([], [], []), ([("a", 5), ("z", 1), ("b", 1), ("a", 4)], ["a", "b", "a"], [2, 3, 100]), ([([1], 5)], [[1]], [2])],
    "RL_009": [("", ""), ("aa", "a"), ("ab a", "a ab"), ("a", "")],
    "RL_010": [([],), ([("x", 5), ("y", 2), ("x", -7)],), ([("a", 1)],)],
}
