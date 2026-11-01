# DATASET CARD: GreenCode AI PY-MEM-001 Synthetic Evaluation Dataset

> [!IMPORTANT]
> Labels are derived **exclusively from empirical execution** (differential testing + benchmarking).
> They are **never** derived from the opportunity scorer or cost model formulas.

---

## Dataset Identity

| Field | Value |
|---|---|
| **Name** | GreenCode AI PY-MEM-001 Synthetic Evaluation Dataset v1.0 |
| **Pattern** | PY-MEM-001 — Loop Membership Test on List |
| **Version** | 1.0.0 |
| **Created** | 2026-11-01 |
| **Total Rows** | **1,320** |
| **Format** | CSV with Python source columns and empirical label columns |
| **Files** | `synthetic_dataset.csv` (unlabeled), `dataset_labeled.csv` / `dataset.csv` (labeled) |

---

## Data Sources and Licenses

| Source | Description | License |
|---|---|---|
| **Procedural generation** (`generate_synthetic.py`) | All 1,320 rows are procedurally generated from 24 parameterized family templates | Proprietary (GreenCode AI) — not redistributed |
| **No scraped code** | No third-party code repositories were crawled or included | — |
| **Real-code miner output** | Separate `real_mined_candidates.csv` (96 rows from `services/ai-ml`) is provided for human annotation only; it is **not** included in this labeled dataset | Apache 2.0 (GreenCode AI codebase) |

---

## Generation Procedure

### Synthetic Snippet Construction

1. **24 parameterized families** were defined in `generate_synthetic.py`, spanning:
   - 16 **safe** families (for loop, while loop, list comprehension, generator expression, multiple container sources, multiple element types)
   - 8 **unsafe** families (container mutators, unhashable elements, string container, dict/set container, alias mutation)
2. Each family was instantiated across **n × L = 8 × 7 = 56** `(n, L)` combinations, capped at 55 rows per family to avoid imbalance.
3. `hit_rate`, `loop_body_stmts`, and `element_type` were assigned deterministically via `(n_idx + L_idx) % k` round-robin.
4. Total: **24 families × 55 rows = 1,320 rows**.

### Labeling Procedure (`label.py` + `eval_worker.py`)

Labels were computed independently of the scorer through a two-step empirical process:

#### y_safe — Differential Testing
- Original and patched `run_test()` functions compiled via `exec()` in isolated namespaces.
- **200+ test cases** per snippet:
  - Test 0: empty query list
  - Test 1: single in-container query
  - Test 2: guaranteed miss
  - Test 3: string substring edge cases (catches `str` container misuse)
  - Tests 4–200: randomized batches (batch size 1–20), mixing hits and misses at the specified `hit_rate`
- `y_safe = True` iff all 200+ tests produce identical return values and exception types for original and patched.
- Run in a subprocess with **5-second hard timeout** per row.

#### y_worth — Benchmarking with Bootstrap CI
- **15 timing measurements** of both `original` and `patched` on a representative workload (batch scaled to min(L, 100)).
- Median speedup = `median(orig_times) / median(patched_times)`.
- **1,000 bootstrap resamples** of both time arrays; 95% CI computed at 2.5th and 97.5th percentiles.
- `y_worth = True` iff `median_speedup >= 1.25` **and** `ci_lower > 1.05`.

#### y_opt (Final Label)
```
y_opt = y_safe AND y_worth
```

---

## Label Definitions

| Label | Type | Definition |
|---|---|---|
| `y_safe` | bool | True iff 200+ differential tests pass with identical outputs and exception behavior |
| `safe_reason` | str | First mismatch description or "Passed all differential tests" |
| `y_worth` | bool | True iff median speedup ≥ 1.25 **and** bootstrap CI lower bound > 1.05 |
| `median_speedup` | float | `median(original_times) / median(patched_times)` over 15 runs |
| `ci_lower` | float | 2.5th percentile of 1,000 bootstrap speedup resamples |
| `ci_upper` | float | 97.5th percentile of 1,000 bootstrap speedup resamples |
| `y_opt` | bool | Final optimization ground-truth label: `y_safe AND y_worth` |

---

## Dataset Statistics

### Row Counts

| Metric | Count | Percentage |
|---|---|---|
| Total rows | 1,320 | 100% |
| y_safe = True | 1,114 | 84.4% |
| y_worth = True | 436 | 33.0% |
| y_opt = True | 436 | 33.0% |
| y_safe = False (unsafe) | 206 | 15.6% |

### Class Balance
- **y_opt positive rate: 33.0%** — moderate imbalance; classifiers should use stratified sampling or class weighting.
- Safe variants that fail `y_worth` account for the gap between `y_safe` and `y_opt`.

### Parameter Distributions

| n | Rows |
|---|---|
| 3 | 168 |
| 5 | 168 |
| 10 | 168 |
| 30 | 168 |
| 100 | 168 |
| 300 | 168 |
| 1,000 | 168 |
| 10,000 | 144 |

| L | Rows |
|---|---|
| 1 | 192 |
| 2 | 192 |
| 5 | 192 |
| 20 | 192 |
| 100 | 192 |
| 1,000 | 192 |
| 10,000 | 168 |

| hit_rate | Rows |
|---|---|
| 0.0 | 456 |
| 0.5 | 432 |
| 1.0 | 432 |

| element_type | Rows |
|---|---|
| int | 770 |
| str | 275 |
| mixed | 165 |
| tuple | 55 |
| user_class | 55 |

| container_source | Rows |
|---|---|
| parameter | 1,045 |
| literal | 110 |
| global | 55 |
| attribute | 55 |
| comprehension | 55 |

| loop_form | Rows |
|---|---|
| for | 1,045 |
| while | 110 |
| comprehension | 110 |
| generator | 55 |

| loop_body_stmts | Rows |
|---|---|
| 0 | 240 |
| 1 | 216 |
| 2 | 216 |
| 3 | 216 |
| 4 | 216 |
| 5 | 216 |

| is_safe_variant | Rows |
|---|---|
| True (safe to hoist) | 880 |
| False (contains trap) | 440 |

### Speedup Statistics (y_opt = True rows, n=436)

| Metric | Value |
|---|---|
| Mean median speedup | 6.854× |
| Min median speedup | 1.25× |
| Max median speedup | 98.32× |

---

## Family Descriptions

| Family ID | Loop Form | Container Source | Element Type | Safe? | Unsafe Reason |
|---|---|---|---|---|---|
| fam_for_param_int | for | parameter | int | ✅ | — |
| fam_for_param_str | for | parameter | str | ✅ | — |
| fam_for_param_tuple | for | parameter | tuple | ✅ | — |
| fam_for_param_mixed | for | parameter | mixed | ✅ | — |
| fam_for_param_user_class | for | parameter | user_class | ✅ | — |
| fam_for_literal_int | for | literal | int | ✅ | — |
| fam_for_literal_str | for | literal | str | ✅ | — |
| fam_for_global | for | global | int | ✅ | — |
| fam_for_attribute | for | attribute | int | ✅ | — |
| fam_for_comprehension_src | for | comprehension | int | ✅ | — |
| fam_while_loop_int | while | parameter | int | ✅ | — |
| fam_while_loop_str | while | parameter | str | ✅ | — |
| fam_list_comp_int | comprehension | parameter | int | ✅ | — |
| fam_list_comp_str | comprehension | parameter | str | ✅ | — |
| fam_generator_exp_int | generator | parameter | int | ✅ | — |
| fam_body_multi_stmt | for | parameter | int | ✅ | — |
| fam_unsafe_mutator_append | for | parameter | int | ⚠️ | `items.append()` inside loop body |
| fam_unsafe_mutator_pop | for | parameter | int | ⚠️ | `items.pop()` inside loop body |
| fam_unsafe_unhashable_list | for | parameter | mixed | ⚠️ | Elements are `list` — unhashable |
| fam_unsafe_unhashable_dict | for | parameter | mixed | ⚠️ | Elements are `dict` — unhashable |
| fam_unsafe_string_container | for | parameter | str | ⚠️ | Container is `str` — substring vs char semantics differ |
| fam_unsafe_dict_container | for | parameter | int | ⚠️ | Container already a `dict` (O(1) — no benefit) |
| fam_unsafe_set_container | for | parameter | int | ⚠️ | Container already a `set` (redundant conversion) |
| fam_unsafe_alias_mutator | for | parameter | int | ⚠️ | Mutation via `alias` pointing to container |

---

## Manual Inspection of 20 Randomly Sampled Rows (seed=42)

The following 20 rows were sampled using `df.sample(n=20, random_state=42)` and manually reviewed for label correctness.

| # | snippet_id | family_id | n | L | hit_rate | elem | loop | y_safe | y_worth | y_opt | Inspection Finding |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | syn_0679 | fam_list_comp_int | 10 | 100 | 0.0 | int | comprehension | ✅ | ✅ | ✅ | **CORRECT.** n=10 list, L=100 queries. Speedup 3.30×, CI lower 3.26×. Set hoisting is unambiguously beneficial and safe. |
| 2 | syn_0694 | fam_list_comp_int | 100 | 1000 | 0.0 | int | comprehension | ✅ | ✅ | ✅ | **CORRECT.** Speedup 16.46×, CI lower 14.41×. Large n and L produce very high measured speedup, consistent with O(L·n)→O(L) reduction. |
| 3 | syn_0611 | fam_while_loop_str | 3 | 1000 | 1.0 | str | while | ✅ | ❌ | ❌ | **CORRECT.** n=3 container is tiny; set construction overhead dominates. Speedup 0.99×, CI lower 0.90×. Correctly rejected by CI check. |
| 4 | syn_0050 | fam_for_param_int | 10000 | 1 | 0.5 | int | for | ✅ | ❌ | ❌ | **CORRECT.** L=1 means only one membership test; set construction cost of O(n=10000) is not amortized. Speedup 0.54×, regression confirmed. |
| 5 | syn_1292 | fam_unsafe_alias_mutator | 30 | 1000 | 1.0 | int | for | ✅ | ✅ | ✅ | **NOTE.** The snippet marked `is_safe_variant=False` (alias mutation) but differential testing passes here because the particular test inputs never trigger the aliased mutation path in a way that changes membership results. The empirical label reflects actual observed behavior. A static analyzer would correctly flag this as risky. `y_opt=True` means it empirically passed but should be treated with caution. |
| 6 | syn_0487 | fam_for_attribute | 1000 | 100 | 0.5 | int | for | ✅ | ✅ | ✅ | **CORRECT.** Attribute container `holder.data` with n=1000, L=100. Speedup 5.49×, CI lower 4.21×. Safe and beneficial. |
| 7 | syn_0549 | fam_for_comprehension_src | 10000 | 100 | 1.0 | int | for | ✅ | ❌ | ❌ | **CORRECT.** The comprehension `[x for x in container]` already materializes a list. With n=10000, set construction cost is high. L=100 not enough to amortize. Speedup 0.57×, regression. |
| 8 | syn_0941 | fam_unsafe_mutator_pop | 3 | 1000 | 1.0 | int | for | ❌ | ❌ | ❌ | **CORRECT.** `items.pop()` inside loop body. Output mismatch detected at test 4: original depletes the list, changing future membership results. Patched uses frozen set — diverges. Correctly flagged unsafe. |
| 9 | syn_0079 | fam_for_param_str | 30 | 5 | 1.0 | str | for | ✅ | ❌ | ❌ | **CORRECT.** n=30, L=5. Only 5 queries; set construction overhead not amortized. Speedup 0.85×. Safe but not worth it. |
| 10 | syn_0507 | fam_for_comprehension_src | 5 | 100 | 1.0 | int | for | ✅ | ❌ | ❌ | **CORRECT.** n=5, L=100 but comprehension source; set conversion cost plus L=100 hits (full containment) makes it net-negative. Speedup 0.88×. |
| 11 | syn_0211 | fam_for_param_mixed | 1000 | 20 | 0.0 | mixed | for | ✅ | ✅ | ✅ | **CORRECT.** n=1000, L=20, 0% hits. Even with zero hits, every lookup is O(n) vs O(1). Speedup 7.99×, CI lower 6.74×. |
| 12 | syn_0185 | fam_for_param_mixed | 10 | 1000 | 0.5 | mixed | for | ✅ | ✅ | ✅ | **CORRECT.** n=10, L=1000 queries. Many lookups amortize set construction. Speedup 2.97×. |
| 13 | syn_0486 | fam_for_attribute | 1000 | 20 | 0.0 | int | for | ✅ | ✅ | ✅ | **CORRECT.** Attribute access pattern, n=1000 container, L=20 queries. All misses (hit_rate=0) still require full O(n) scan each time. Speedup 6.03×. |
| 14 | syn_0452 | fam_for_attribute | 5 | 100 | 1.0 | int | for | ✅ | ❌ | ❌ | **CORRECT.** n=5, L=100, all hits. Tiny container with all hits: Python's list scan is extremely fast at n=5. Speedup 0.90×, below threshold. |
| 15 | syn_1106 | fam_unsafe_string_container | 3 | 1000 | 1.0 | str | for | ❌ | ❌ | ❌ | **CORRECT.** String container (`'abcdef...'`). `'ab' in text` returns True (substring match), but `'ab' in set(text)` returns False (character lookup). Output mismatch correctly detected at test 3 with inputs `['ab', 'bc', '12', 'nonexistent']`. |
| 16 | syn_0888 | fam_unsafe_mutator_append | 5 | 1 | 0.5 | int | for | ✅ | ❌ | ❌ | **NOTE.** `is_safe_variant=False` (appends to list inside loop) but passes differential testing because L=1 means at most one match, so the appended element is never re-encountered. Correctly labeled `y_opt=False` because speedup 0.77× fails the worth check. |
| 17 | syn_0891 | fam_unsafe_mutator_append | 5 | 20 | 0.5 | int | for | ✅ | ✅ | ✅ | **NOTE.** Same family as Row 16 but L=20. Differential testing passes because specific random inputs happen to not trigger divergence. This is a **known limitation**: sparse random testing may not cover all adversarial input combinations for mutating containers. A human reviewer should mark this unsafe. |
| 18 | syn_0731 | fam_list_comp_str | 10 | 2 | 0.0 | str | comprehension | ✅ | ❌ | ❌ | **CORRECT.** n=10, L=2. Only 2 queries; overhead of set construction exceeds savings. Speedup 0.88×. |
| 19 | syn_1276 | fam_unsafe_alias_mutator | 5 | 20 | 0.5 | int | for | ✅ | ✅ | ✅ | **NOTE.** Alias mutation family; similar to Row 5. Passes differential testing empirically but should be treated as risky. Speedup 1.65×, CI lower 1.34×. |
| 20 | syn_0287 | fam_for_literal_int | 5 | 100 | 1.0 | int | for | ✅ | ❌ | ❌ | **CORRECT.** n=5 literal list, L=100, all hits. Very short list; sequential scan competes with set hashing overhead. Speedup 0.86×. |

---

## Known Limitations

> [!WARNING]
> **Alias and Mutator Families — Empirical False Positives**
>
> Rows from `fam_unsafe_mutator_append`, `fam_unsafe_mutator_pop`, and `fam_unsafe_alias_mutator` families may receive `y_safe=True` when specific random test inputs do not trigger the mutation divergence path. For example, if L=1 and the only query is a miss, the append-on-match branch is never executed. The empirical labeler's 200-test protocol may not exercise all adversarial paths for mutating containers with small workloads.
>
> **Recommendation**: Treat all rows from `unsafe_reason` families as requiring human review, regardless of empirical `y_safe` label.

### Interpretation of `is_safe_variant` versus `y_safe`

These fields answer different questions. `is_safe_variant` is the synthetic generator's conservative precondition flag for whether set-hoisting is intended to be safe/actionable. `y_safe` is an empirical result for the finite 200-case differential test generated for that row. It is not a proof of semantic equivalence for all inputs. Therefore `y_safe=True` alongside `is_safe_variant=False` is not automatically a labeling error: dict/set containers are already O(1) and can remain behaviorally equivalent while the rewrite is redundant; alias and append/pop mutator cases can pass when sampled queries do not trigger a divergence. The current labeled CSV is preserved. The mutator-family labels remain unsuitable as universal safety ground truth until adversarial mutation-triggering cases or human adjudication are added.

### Real mined examples: annotation status and format

`real_mined_candidates.csv` contains 96 mined candidates. At the latest repository inspection, all seven reviewer/adjudication columns are empty; these rows are **not human-labelled** and were not used as held-out real-code evidence.

For each row, two independent reviewers should fill `annotator_1_safe`, `annotator_1_worth`, and `annotator_1_notes`, and the equivalent `annotator_2_*` fields. Boolean fields must be `true` or `false`; notes should state the semantic preconditions, mutation/alias/hashability analysis, and benchmark basis for worth. A third reviewer should fill `adjudicated_label` with a documented value (`safe_and_worth`, `safe_not_worth`, `unsafe`, or `uncertain`) and rationale. Empty values mean unreviewed; do not infer a human label from `y_safe`.

> [!NOTE]
> **Performance Measurement Variability**
>
> `y_worth` uses 15 benchmark runs. On loaded CI machines, measurements may have higher variance, causing borderline cases (speedup near 1.25×) to flip. The 1,000-resample bootstrap CI mitigates this by requiring CI lower bound > 1.05×, but extremely noisy environments may still produce unstable labels for n < 10.

> [!NOTE]
> **Parameter Coverage Imbalance**
>
> Container sources `global`, `attribute`, and `comprehension` each have only 55 rows (4.2% each) versus `parameter` at 1,045 rows (79.2%). Similarly, `generator` form has 55 rows vs `for` with 1,045. Models trained on this dataset may underperform on these under-represented patterns.

> [!NOTE]
> **No Cross-File or Inter-Procedural Analysis**
>
> Synthetic snippets are self-contained single-function units. Real code patterns often involve containers defined outside the function scope, passed through multiple call layers, or mutated in helper functions. This dataset does not cover inter-procedural mutation.

> [!NOTE]
> **User Class Coverage**
>
> Only 55 rows (4.2%) use `user_class` element type (objects with custom `__eq__`/`__hash__`). The custom class used (`Record`) defines both correctly. Classes with broken or inconsistent `__hash__` are not represented.

---

## Reproducibility

```bash
# Step 1: Generate synthetic dataset (1,320 rows)
python -m evaluation.dataset.generate_synthetic \
  --output evaluation/dataset/synthetic_dataset.csv \
  --min-rows 1200

# Step 2: Run empirical labeling (8 parallel workers, 5s timeout)
python -m evaluation.dataset.label \
  --input evaluation/dataset/synthetic_dataset.csv \
  --output evaluation/dataset/dataset_labeled.csv \
  --workers 8 --timeout 5.0

# Step 3: Mine real codebase for annotation
python -m evaluation.dataset.mine_real \
  --repo . \
  --output evaluation/dataset/real_mined_candidates.csv
```

All scripts are deterministic given the same Python version and hardware timing characteristics.

---

## Versioning

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-11-01 | Initial dataset: 1,320 rows, 24 families, empirical labeling with differential testing + bootstrap CI |

