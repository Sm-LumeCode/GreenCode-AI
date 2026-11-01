"""
Synthetic Dataset Generator for GreenCode AI (PY-MEM-001).

Generates parameterized PY-MEM-001 code snippets across:
- n in {3, 5, 10, 30, 100, 300, 1000, 10000}
- L in {1, 2, 5, 20, 100, 1000, 10000}
- hit rate in {0.0, 0.5, 1.0}
- element types: int, str, tuple, mixed, user_class
- container sources: literal, parameter, global, attribute, comprehension
- loop forms: for, while, comprehension, generator
- loop bodies: 0-5 statements
- unsafe variants: mutators (append, pop), unhashable (list, dict), str/dict/set, alias_mutation

Tracks family_id to prevent train/test data leakage.
Generates at least 1,200 rows.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd


N_VALUES = [3, 5, 10, 30, 100, 300, 1000, 10000]
L_VALUES = [1, 2, 5, 20, 100, 1000, 10000]
HIT_RATES = [0.0, 0.5, 1.0]
ELEMENT_TYPES = ["int", "str", "tuple", "mixed", "user_class"]
CONTAINER_SOURCES = ["literal", "parameter", "global", "attribute", "comprehension"]
LOOP_FORMS = ["for", "while", "comprehension", "generator"]
BODY_STMTS = [0, 1, 2, 3, 4, 5]


def _build_element_literal(elem_type: str, n: int) -> str:
    """Build a Python literal string of n elements of given type."""
    if elem_type == "int":
        return repr(list(range(n)))
    elif elem_type == "str":
        return repr([f"item_{i}" for i in range(n)])
    elif elem_type == "tuple":
        return repr([(i, f"tag_{i}") for i in range(n)])
    elif elem_type == "mixed":
        return repr([i if i % 2 == 0 else f"k_{i}" for i in range(n)])
    elif elem_type == "user_class":
        # Custom object instantiation
        return f"[Record(i, f'val_{{i}}') for i in range({n})]"
    return repr(list(range(n)))


def _build_body_filler(num_stmts: int, indent: str = "        ") -> str:
    """Generate 0-5 realistic non-mutating statements inside loop body."""
    statements = [
        f"{indent}temp_step = q",
        f"{indent}counter = counter + 1 if 'counter' in locals() else 1",
        f"{indent}dummy_calc = 1 + 1",
        f"{indent}is_active = True",
        f"{indent}seen_count = len(result) if 'result' in locals() else 0",
    ]
    return "\n".join(statements[:num_stmts]) + ("\n" if num_stmts > 0 else "")


class SyntheticSnippetBuilder:
    """Builds original and candidate patched code for a parameter combination."""

    @staticmethod
    def build_for_param(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        user_class_def = (
            "class Record:\n"
            "    def __init__(self, key, val):\n"
            "        self.key = key\n"
            "        self.val = val\n"
            "    def __eq__(self, other):\n"
            "        return isinstance(other, Record) and self.key == other.key\n"
            "    def __hash__(self):\n"
            "        return hash(self.key)\n\n"
            if elem_type == "user_class" else ""
        )
        filler = _build_body_filler(body_stmts, "        ")
        
        orig = (
            f"{user_class_def}"
            "def run_test(queries, container=None):\n"
            "    result = []\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in container:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        patched = (
            f"{user_class_def}"
            "def run_test(queries, container=None):\n"
            "    result = []\n"
            "    container_set = set(container)\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in container_set:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        target = "for q in queries:\n" f"{filler}" "        if q in container:\n            result.append(q)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_for_literal(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        lit = _build_element_literal(elem_type, n)
        filler = _build_body_filler(body_stmts, "        ")
        orig = (
            "def run_test(queries, container=None):\n"
            f"    fixed_items = {lit}\n"
            "    result = []\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in fixed_items:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            f"    fixed_items = {lit}\n"
            "    result = []\n"
            "    fixed_items_set = set(fixed_items)\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in fixed_items_set:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        target = "for q in queries:\n" f"{filler}" "        if q in fixed_items:\n            result.append(q)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_for_global(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        lit = _build_element_literal(elem_type, n)
        filler = _build_body_filler(body_stmts, "        ")
        orig = (
            f"GLOBAL_CONTAINER = {lit}\n\n"
            "def run_test(queries, container=None):\n"
            "    result = []\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in GLOBAL_CONTAINER:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        patched = (
            f"GLOBAL_CONTAINER = {lit}\n\n"
            "def run_test(queries, container=None):\n"
            "    result = []\n"
            "    GLOBAL_CONTAINER_set = set(GLOBAL_CONTAINER)\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in GLOBAL_CONTAINER_set:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        target = "for q in queries:\n" f"{filler}" "        if q in GLOBAL_CONTAINER:\n            result.append(q)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_for_attribute(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        filler = _build_body_filler(body_stmts, "        ")
        orig = (
            "class DataHolder:\n"
            "    def __init__(self, data):\n"
            "        self.data = data\n\n"
            "def run_test(queries, container=None):\n"
            "    holder = DataHolder(container)\n"
            "    result = []\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in holder.data:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        patched = (
            "class DataHolder:\n"
            "    def __init__(self, data):\n"
            "        self.data = data\n\n"
            "def run_test(queries, container=None):\n"
            "    holder = DataHolder(container)\n"
            "    result = []\n"
            "    holder_data_set = set(holder.data)\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in holder_data_set:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        target = "for q in queries:\n" f"{filler}" "        if q in holder.data:\n            result.append(q)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_for_comprehension_src(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        filler = _build_body_filler(body_stmts, "        ")
        orig = (
            "def run_test(queries, container=None):\n"
            "    items = [x for x in container]\n"
            "    result = []\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in items:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    items = [x for x in container]\n"
            "    result = []\n"
            "    items_set = set(items)\n"
            "    for q in queries:\n"
            f"{filler}"
            "        if q in items_set:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        target = "for q in queries:\n" f"{filler}" "        if q in items:\n            result.append(q)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_while_loop(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        filler = _build_body_filler(body_stmts, "        ")
        orig = (
            "def run_test(queries, container=None):\n"
            "    result = []\n"
            "    i = 0\n"
            "    limit = len(queries)\n"
            "    while i < limit:\n"
            "        q = queries[i]\n"
            f"{filler}"
            "        if q in container:\n"
            "            result.append(q)\n"
            "        i += 1\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    result = []\n"
            "    i = 0\n"
            "    limit = len(queries)\n"
            "    container_set = set(container)\n"
            "    while i < limit:\n"
            "        q = queries[i]\n"
            f"{filler}"
            "        if q in container_set:\n"
            "            result.append(q)\n"
            "        i += 1\n"
            "    return result\n"
        )
        target = "while i < limit:\n        q = queries[i]\n" f"{filler}" "        if q in container:\n            result.append(q)\n        i += 1"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_list_comp(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        orig = (
            "def run_test(queries, container=None):\n"
            "    return [q for q in queries if q in container]\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    container_set = set(container)\n"
            "    return [q for q in queries if q in container_set]\n"
        )
        target = "[q for q in queries if q in container]"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_generator_exp(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        orig = (
            "def run_test(queries, container=None):\n"
            "    return list(q for q in queries if q in container)\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    container_set = set(container)\n"
            "    return list(q for q in queries if q in container_set)\n"
        )
        target = "(q for q in queries if q in container)"
        return {"original": orig, "patched": patched, "target": target}

    # ==================== UNSAFE VARIANTS ====================

    @staticmethod
    def build_unsafe_mutator_append(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        """Mutates container on match: hoisting set() causes differential test failure."""
        orig = (
            "def run_test(queries, container=None):\n"
            "    items = list(container)\n"
            "    result = []\n"
            "    for q in queries:\n"
            "        if q in items:\n"
            "            result.append(q)\n"
            "            items.append(q + 1 if isinstance(q, int) else 'new')\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    items = list(container)\n"
            "    result = []\n"
            "    items_set = set(items)\n"
            "    for q in queries:\n"
            "        if q in items_set:\n"
            "            result.append(q)\n"
            "            items.append(q + 1 if isinstance(q, int) else 'new')\n"
            "    return result\n"
        )
        target = "for q in queries:\n        if q in items:\n            result.append(q)\n            items.append(q + 1 if isinstance(q, int) else 'new')"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_unsafe_mutator_pop(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        """Pops element from container on match: hoisting set() causes differential test failure."""
        orig = (
            "def run_test(queries, container=None):\n"
            "    items = list(container)\n"
            "    result = []\n"
            "    for q in queries:\n"
            "        if q in items:\n"
            "            result.append(q)\n"
            "            if items:\n"
            "                items.pop()\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    items = list(container)\n"
            "    result = []\n"
            "    items_set = set(items)\n"
            "    for q in queries:\n"
            "        if q in items_set:\n"
            "            result.append(q)\n"
            "            if items:\n"
            "                items.pop()\n"
            "    return result\n"
        )
        target = "for q in queries:\n        if q in items:\n            result.append(q)\n            if items:\n                items.pop()"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_unsafe_unhashable_list(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        """Elements are unhashable lists: set(container) raises TypeError in patched code."""
        orig = (
            "def run_test(queries, container=None):\n"
            "    # Container contains nested unhashable lists\n"
            "    items = [[x, x + 1] for x in range(len(container))]\n"
            "    result = []\n"
            "    for q in queries:\n"
            "        query_elem = [q, q + 1] if isinstance(q, int) else [0, 1]\n"
            "        if query_elem in items:\n"
            "            result.append(query_elem)\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    items = [[x, x + 1] for x in range(len(container))]\n"
            "    result = []\n"
            "    items_set = set(items)\n"
            "    for q in queries:\n"
            "        query_elem = [q, q + 1] if isinstance(q, int) else [0, 1]\n"
            "        if query_elem in items_set:\n"
            "            result.append(query_elem)\n"
            "    return result\n"
        )
        target = "for q in queries:\n        query_elem = [q, q + 1] if isinstance(q, int) else [0, 1]\n        if query_elem in items:\n            result.append(query_elem)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_unsafe_unhashable_dict(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        """Elements are unhashable dicts: set(container) raises TypeError in patched code."""
        orig = (
            "def run_test(queries, container=None):\n"
            "    items = [{'id': x} for x in range(len(container))]\n"
            "    result = []\n"
            "    for q in queries:\n"
            "        query_elem = {'id': q} if isinstance(q, int) else {'id': 0}\n"
            "        if query_elem in items:\n"
            "            result.append(query_elem)\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    items = [{'id': x} for x in range(len(container))]\n"
            "    result = []\n"
            "    items_set = set(items)\n"
            "    for q in queries:\n"
            "        query_elem = {'id': q} if isinstance(q, int) else {'id': 0}\n"
            "        if query_elem in items_set:\n"
            "            result.append(query_elem)\n"
            "    return result\n"
        )
        target = "for q in queries:\n        query_elem = {'id': q} if isinstance(q, int) else {'id': 0}\n        if query_elem in items:\n            result.append(query_elem)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_unsafe_string_container(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        """Container is a string: substring search 'ab' in 'abcdef' is True, but 'ab' in set('abcdef') is False."""
        orig = (
            "def run_test(queries, container=None):\n"
            "    text = 'abcdefghijklmnopqrstuvwxyz0123456789'\n"
            "    result = []\n"
            "    for q in queries:\n"
            "        q_str = str(q)\n"
            "        if q_str in text:\n"
            "            result.append(q_str)\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    text = 'abcdefghijklmnopqrstuvwxyz0123456789'\n"
            "    result = []\n"
            "    text_set = set(text)\n"
            "    for q in queries:\n"
            "        q_str = str(q)\n"
            "        if q_str in text_set:\n"
            "            result.append(q_str)\n"
            "    return result\n"
        )
        target = "for q in queries:\n        q_str = str(q)\n        if q_str in text:\n            result.append(q_str)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_unsafe_dict_container(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        """Container is already a dict: O(1) membership already holds."""
        orig = (
            "def run_test(queries, container=None):\n"
            "    mapping = {x: True for x in range(len(container))}\n"
            "    result = []\n"
            "    for q in queries:\n"
            "        if q in mapping:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    mapping = {x: True for x in range(len(container))}\n"
            "    result = []\n"
            "    mapping_set = set(mapping)\n"
            "    for q in queries:\n"
            "        if q in mapping_set:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        target = "for q in queries:\n        if q in mapping:\n            result.append(q)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_unsafe_set_container(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        """Container is already a set: set(set) conversion is redundant."""
        orig = (
            "def run_test(queries, container=None):\n"
            "    data_set = set(range(len(container)))\n"
            "    result = []\n"
            "    for q in queries:\n"
            "        if q in data_set:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    data_set = set(range(len(container)))\n"
            "    result = []\n"
            "    data_set_set = set(data_set)\n"
            "    for q in queries:\n"
            "        if q in data_set_set:\n"
            "            result.append(q)\n"
            "    return result\n"
        )
        target = "for q in queries:\n        if q in data_set:\n            result.append(q)"
        return {"original": orig, "patched": patched, "target": target}

    @staticmethod
    def build_unsafe_alias_mutator(n: int, L: int, hit_rate: float, elem_type: str, body_stmts: int) -> dict[str, str]:
        """Container mutated through alias."""
        orig = (
            "def run_test(queries, container=None):\n"
            "    items = list(container)\n"
            "    alias = items\n"
            "    result = []\n"
            "    for q in queries:\n"
            "        if q in items:\n"
            "            result.append(q)\n"
            "            alias.append(q + 1 if isinstance(q, int) else 'alias_extra')\n"
            "    return result\n"
        )
        patched = (
            "def run_test(queries, container=None):\n"
            "    items = list(container)\n"
            "    alias = items\n"
            "    result = []\n"
            "    items_set = set(items)\n"
            "    for q in queries:\n"
            "        if q in items_set:\n"
            "            result.append(q)\n"
            "            alias.append(q + 1 if isinstance(q, int) else 'alias_extra')\n"
            "    return result\n"
        )
        target = "for q in queries:\n        if q in items:\n            result.append(q)\n            alias.append(q + 1 if isinstance(q, int) else 'alias_extra')"
        return {"original": orig, "patched": patched, "target": target}


# Family specifications: 16 safe families + 8 unsafe families = 24 families total
FAMILIES: list[dict[str, Any]] = [
    # Safe families
    {"id": "fam_for_param_int", "builder": SyntheticSnippetBuilder.build_for_param, "loop_form": "for", "source": "parameter", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_param_str", "builder": SyntheticSnippetBuilder.build_for_param, "loop_form": "for", "source": "parameter", "elem_type": "str", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_param_tuple", "builder": SyntheticSnippetBuilder.build_for_param, "loop_form": "for", "source": "parameter", "elem_type": "tuple", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_param_mixed", "builder": SyntheticSnippetBuilder.build_for_param, "loop_form": "for", "source": "parameter", "elem_type": "mixed", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_param_user_class", "builder": SyntheticSnippetBuilder.build_for_param, "loop_form": "for", "source": "parameter", "elem_type": "user_class", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_literal_int", "builder": SyntheticSnippetBuilder.build_for_literal, "loop_form": "for", "source": "literal", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_literal_str", "builder": SyntheticSnippetBuilder.build_for_literal, "loop_form": "for", "source": "literal", "elem_type": "str", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_global", "builder": SyntheticSnippetBuilder.build_for_global, "loop_form": "for", "source": "global", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_attribute", "builder": SyntheticSnippetBuilder.build_for_attribute, "loop_form": "for", "source": "attribute", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_for_comprehension_src", "builder": SyntheticSnippetBuilder.build_for_comprehension_src, "loop_form": "for", "source": "comprehension", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_while_loop_int", "builder": SyntheticSnippetBuilder.build_while_loop, "loop_form": "while", "source": "parameter", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_while_loop_str", "builder": SyntheticSnippetBuilder.build_while_loop, "loop_form": "while", "source": "parameter", "elem_type": "str", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_list_comp_int", "builder": SyntheticSnippetBuilder.build_list_comp, "loop_form": "comprehension", "source": "parameter", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_list_comp_str", "builder": SyntheticSnippetBuilder.build_list_comp, "loop_form": "comprehension", "source": "parameter", "elem_type": "str", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_generator_exp_int", "builder": SyntheticSnippetBuilder.build_generator_exp, "loop_form": "generator", "source": "parameter", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},
    {"id": "fam_body_multi_stmt", "builder": SyntheticSnippetBuilder.build_for_param, "loop_form": "for", "source": "parameter", "elem_type": "int", "is_safe": True, "unsafe_reason": "none"},

    # Unsafe families
    {"id": "fam_unsafe_mutator_append", "builder": SyntheticSnippetBuilder.build_unsafe_mutator_append, "loop_form": "for", "source": "parameter", "elem_type": "int", "is_safe": False, "unsafe_reason": "mutates_container_append"},
    {"id": "fam_unsafe_mutator_pop", "builder": SyntheticSnippetBuilder.build_unsafe_mutator_pop, "loop_form": "for", "source": "parameter", "elem_type": "int", "is_safe": False, "unsafe_reason": "mutates_container_pop"},
    {"id": "fam_unsafe_unhashable_list", "builder": SyntheticSnippetBuilder.build_unsafe_unhashable_list, "loop_form": "for", "source": "parameter", "elem_type": "mixed", "is_safe": False, "unsafe_reason": "unhashable_elements_list"},
    {"id": "fam_unsafe_unhashable_dict", "builder": SyntheticSnippetBuilder.build_unsafe_unhashable_dict, "loop_form": "for", "source": "parameter", "elem_type": "mixed", "is_safe": False, "unsafe_reason": "unhashable_elements_dict"},
    {"id": "fam_unsafe_string_container", "builder": SyntheticSnippetBuilder.build_unsafe_string_container, "loop_form": "for", "source": "parameter", "elem_type": "str", "is_safe": False, "unsafe_reason": "string_container_membership"},
    {"id": "fam_unsafe_dict_container", "builder": SyntheticSnippetBuilder.build_unsafe_dict_container, "loop_form": "for", "source": "parameter", "elem_type": "int", "is_safe": False, "unsafe_reason": "dict_container_already_o1"},
    {"id": "fam_unsafe_set_container", "builder": SyntheticSnippetBuilder.build_unsafe_set_container, "loop_form": "for", "source": "parameter", "elem_type": "int", "is_safe": False, "unsafe_reason": "set_container_already_o1"},
    {"id": "fam_unsafe_alias_mutator", "builder": SyntheticSnippetBuilder.build_unsafe_alias_mutator, "loop_form": "for", "source": "parameter", "elem_type": "int", "is_safe": False, "unsafe_reason": "alias_indirect_mutation"},
]


def generate_synthetic_dataset(min_rows: int = 1200) -> pd.DataFrame:
    """
    Generate at least min_rows synthetic snippets systematically sampling across
    all required parameter dimensions.
    """
    rows: list[dict[str, Any]] = []
    snippet_counter = 1

    # We distribute rows across all 24 families
    # To reach >= 1200 rows, each family needs ~55 parameter combinations (24 * 55 = 1320 rows)
    rows_per_family = max(55, (min_rows // len(FAMILIES)) + 1)

    for fam in FAMILIES:
        fam_id = fam["id"]
        builder_fn = fam["builder"]
        loop_form = fam["loop_form"]
        source = fam["source"]
        elem_type = fam["elem_type"]
        is_safe = fam["is_safe"]
        unsafe_reason = fam["unsafe_reason"]

        combos_generated = 0
        for n_idx, n in enumerate(N_VALUES):
            for L_idx, L in enumerate(L_VALUES):
                if combos_generated >= rows_per_family:
                    break

                hit_rate = HIT_RATES[(n_idx + L_idx) % len(HIT_RATES)]
                body_stmts = BODY_STMTS[(n_idx + L_idx) % len(BODY_STMTS)]

                built = builder_fn(
                    n=n,
                    L=L,
                    hit_rate=hit_rate,
                    elem_type=elem_type,
                    body_stmts=body_stmts,
                )

                snippet_id = f"syn_{snippet_counter:04d}"
                test_spec = {
                    "n": n,
                    "L": L,
                    "hit_rate": hit_rate,
                    "element_type": elem_type,
                    "is_safe": is_safe,
                    "unsafe_reason": unsafe_reason,
                }

                rows.append({
                    "snippet_id": snippet_id,
                    "family_id": fam_id,
                    "pattern": "PY-MEM-001",
                    "n": n,
                    "L": L,
                    "hit_rate": hit_rate,
                    "element_type": elem_type,
                    "container_source": source,
                    "loop_form": loop_form,
                    "loop_body_stmts": body_stmts,
                    "is_safe_variant": is_safe,
                    "unsafe_reason": unsafe_reason,
                    "original_code": built["original"],
                    "patched_code": built["patched"],
                    "target_code": built["target"],
                    "test_input_spec": json.dumps(test_spec),
                })

                snippet_counter += 1
                combos_generated += 1

    df = pd.DataFrame(rows)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic PY-MEM-001 dataset")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).parent / "synthetic_dataset.csv",
        help="Target output CSV file",
    )
    parser.add_argument(
        "--min-rows",
        type=int,
        default=1200,
        help="Minimum number of rows (default 1200)",
    )
    args = parser.parse_args()

    print(f"Generating synthetic PY-MEM-001 dataset (min {args.min_rows} rows)...")
    df = generate_synthetic_dataset(min_rows=args.min_rows)
    df.to_csv(args.output, index=False)
    print(f"Successfully generated {len(df)} rows across {df['family_id'].nunique()} families.")
    print(f"Saved to: {args.output}")


if __name__ == "__main__":
    main()

