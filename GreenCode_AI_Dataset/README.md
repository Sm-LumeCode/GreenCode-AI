# GreenCode AI Benchmark Dataset (initial, synthetic)

## Purpose
40 original, unoptimized Python functions for developing and evaluating GreenCode AI's optimizations.

## Optimization categories
- **list_to_set**: membership tests on lists that could use a set.
- **nested_loops**: nested iteration that could be replaced or restructured. Some cases offer only constant-factor changes.
- **loop_invariant**: work repeated inside a loop that could be moved out.
- **repeated_lookup**: repeated counting, searching or recomputation that could be cached.

Categories describe the intended primary pattern. Some functions could reasonably carry a second label.

## Functions

### list_to_set

| ID | Function | Purpose |
|---|---|---|
| LTS_001 | `filter_blocked_emails` | Drop email addresses whose domain is blocked |
| LTS_002 | `dedupe_preserve_order` | Remove repeated items while keeping first-seen order |
| LTS_003 | `remove_stopwords` | Remove a handful of stop words from a sentence |
| LTS_004 | `missing_prerequisites` | Report missing prerequisites for each course |
| LTS_005 | `first_flagged_login` | Find the first login event coming from a flagged IP address |
| LTS_006 | `reachable_rooms` | Breadth-first traversal of connected rooms |
| LTS_007 | `partition_scans` | Split scanned product codes into known and unknown |
| LTS_008 | `is_valid_sudoku_row` | Check that a Sudoku row has no repeated digit |
| LTS_009 | `update_tags` | Edit a tag list in place: remove some tags and add new ones |
| LTS_010 | `longest_unique_run` | Length of the longest substring without repeated characters |

### nested_loops

| ID | Function | Purpose |
|---|---|---|
| NL_001 | `pairs_with_sum` | Find every index pair whose values add to a target |
| NL_002 | `join_orders` | Attach customer names to orders |
| NL_003 | `overlapping_bookings` | Detect overlapping room bookings |
| NL_004 | `matrix_multiply` | Multiply two dense matrices |
| NL_005 | `farthest_pair` | Find the two most distant points |
| NL_006 | `count_smaller_to_right` | Count smaller values to the right of each element |
| NL_007 | `nearest_warehouses` | Assign each store to its nearest warehouse on a line |
| NL_008 | `best_profit_streak` | Largest sum of any contiguous run of daily profits |
| NL_009 | `autocomplete` | Autocomplete several prefixes against a vocabulary |
| NL_010 | `anagram_pairs` | List pairs of words that are anagrams |

### loop_invariant

| ID | Function | Purpose |
|---|---|---|
| LI_001 | `normalize_scores` | Scale scores relative to the highest score |
| LI_002 | `convert_prices` | Convert prices to another currency and add tax |
| LI_003 | `format_log_lines` | Prefix log messages with a service path |
| LI_004 | `projectile_positions` | Sample the path of a projectile |
| LI_005 | `above_average` | Keep sensor readings above the mean |
| LI_006 | `extract_ticket_numbers` | Extract ticket numbers that follow a project prefix |
| LI_007 | `adjust_image` | Adjust brightness and contrast of a grayscale image |
| LI_008 | `savings_projection` | Project a savings balance month by month |
| LI_009 | `accept_readings` | Accept sensor values under a configured limit and report rejects |
| LI_010 | `cosine_similarities` | Cosine similarity of one query vector against many documents |

### repeated_lookup

| ID | Function | Purpose |
|---|---|---|
| RL_001 | `word_frequencies` | Count how often each word occurs |
| RL_002 | `first_unique_char` | Find the first non-repeating character |
| RL_003 | `cart_total` | Total a shopping cart against a price catalog |
| RL_004 | `attendance_rates` | Compute each student's attendance rate |
| RL_005 | `election_winner` | Pick the winner of a vote |
| RL_006 | `apply_score_events` | Apply score events to a leaderboard |
| RL_007 | `competition_ranks` | Assign competition ranks to scores |
| RL_008 | `stock_shortfalls` | Find stock shortfalls using parallel name and quantity lists |
| RL_009 | `can_build_note` | Check whether a note can be cut from magazine letters |
| RL_010 | `running_balances` | Running balance per account after each transaction |

## Folder organization
- `original_functions/<category>/function_001.py` ... `function_010.py`: one function per file. Numbers restart in each category, so use `function_id` or the full path as the key.
- `metadata/functions_metadata.csv`: one row per function.
- `tests/test_original_functions.py`: behaviour and structure tests.
- `dataset_summary.csv`: counts.

## Running the tests
Python 3.8 or later is expected; standard library only. From this folder:

    python -m unittest discover -s tests -v

## Using the dataset later
1. Create optimized variants in a separate folder. Keep the originals unchanged.
2. Require each variant to pass the same cases, including errors, ordering, mutation and callbacks. Add randomized differential tests: passing fixed examples does not prove equivalence.
3. Benchmark both versions on several input sizes and distributions (including tiny, early-exit and worst-case), with repeated runs, fresh copies of mutable inputs, and recorded Python version and hardware.
4. Label each (function, variant, input profile) from measurements. Record "no improvement" and "slower" outcomes too.
5. For ML, split train and test by `function_id` so one function never appears in both.

## Known hazards for optimizers
- Hoisting can add exceptions on empty input (LI_001, LI_002, LI_005, LI_007).
- LI_009 is safe to hoist only if the callback does not modify `config`.
- LTS_009 mutates its argument and may receive the same list twice.
- LTS_002 accepts unhashable items today; a set would break that.

## Limitations
- These are generated examples, not functions mined from real projects.
- No benchmarks or energy measurements have been run. Speed-up comments in `complexity_notes` are untested hypotheses.
- No ML model has been trained and no optimized versions are included.
- 40 functions is a starting set, too small for a model expected to generalize.
- The same author wrote the functions, labels and tests, so an independent review is advisable.
