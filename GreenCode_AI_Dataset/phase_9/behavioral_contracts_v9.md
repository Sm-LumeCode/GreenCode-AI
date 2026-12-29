# Phase 9 pilot contracts

These contracts and source files were frozen before generation. SHA-256 values are in `family_definitions_v9.json`. All workload sizes are planned input sizes, not independent families.

| Family | Category | Contract | Candidate route assessment |
|---|---|---|---|
| P9_LTS_001 | list_to_set | `select_maintenance_slots` returns the original request dictionaries in original order, including duplicates, iff their exact string `slot` occurs in `approved_slots`. Missing `slot` raises `KeyError`; inputs remain unchanged. Slot keys are hashable strings. | `PY-MEM-001` has a membership rewrite whose contract preconditions are documented. Canonical Demo route invoked. |
| P9_NL_001 | nested_loops | `pair_route_windows` emits every matching `(trip, window)` pair in trip-major then window order. Duplicates and references are preserved. Missing `route_key` raises `KeyError`. | Canonical `PY-INDEX-001` is first-record ID lookup and would drop all-pairs multiplicity; blocked before provider request. |
| P9_LI_001 | loop_invariant | `render_station_receipts` joins tariff strings with `" / "` separately for each station and appends the suffix. Preserve Python type errors, order, duplicates and empty-input behavior. | Existing invariant prompt mandates a specific surcharge/orders arithmetic rewrite; blocked before provider request. |
| P9_RL_001 | repeated_lookup | `resolve_archive_profiles` emits one value per record in order: table value for exact `archive_code`, otherwise `None`. Duplicate records remain; missing key raises `KeyError`. | Existing category-count prompt is a product aggregation task and would change the result shape; blocked before provider request. |

Each family has three deterministic workload sizes in the family definition file. Builders are seeded and intended for controlled benchmarking only; they do not imply field workload prevalence. The uniqueness assessment reviewed the Phase 8 final task inventory and its 120-family prior inventory; the four domain tasks are distinct from prior telemetry/deployment/access/license filtering, pair-distance/grid/join tasks, surcharge/timezone/URL tasks, and routing/locale/quota/template/MIME lookups. This is a source-level semantic review, not a formal proof of non-equivalence.
