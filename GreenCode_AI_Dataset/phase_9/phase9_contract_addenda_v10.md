# Phase 9 contract addenda v10

**Status:** Approved optimization profiles for isolated generation pilot work. These addenda are version `v10.0`; they do not change the frozen v9 contracts or v9 benchmark evidence. Canonical correctness verification remains mandatory for every generated candidate.

## P9_NL_001 — `pair_route_windows`, contract `v10.0`

- `trips` is consumed in input order. `windows` must be a stable list or tuple that can be iterated repeatedly without mutation during the call. Each reached trip and window is a mapping whose `route_key` value is an exact built-in `str`.
- Every equal route-key pair is returned in trip-major, then window-major order. Duplicate trips, duplicate windows, and duplicate matches remain present. Output tuple members are the original objects by identity. Inputs are not mutated.
- If `trips` is empty, return `[]` without inspecting a window's key. If `windows` is empty, return `[]` without inspecting a trip's key. When both sides contain an item, read the trip key before the corresponding window key; a missing key raises `KeyError` at that point. Exact strings make equality/hash behavior deterministic for the index.
- Non-string route keys and unsupported window containers are outside the v10 optimization profile and must be refused or handled only through a separately verified semantics-preserving fallback.

## P9_LI_001 — `render_station_receipts`, contract `v10.0`

- Optimized profile: `stations` is a stable list or tuple of exact strings; `tariff` is a stable list or tuple of exact strings. Neither is mutated during execution.
- Return one `station + " / ".join(tariff)` value per station, preserving station order and duplicates. The joined suffix is computed only when the first station is reached. Empty `stations` returns `[]` without evaluating the tariff join.
- Generators, one-shot iterators, and arbitrary custom iterables/operators are outside this optimization profile. A route must refuse unsupported inputs or use a separately verified fallback; it must not silently assume re-iterability.
- For permitted values, join/concatenation exceptions retain Python behavior. Since both supported containers contain strings, join succeeds; no eager evaluation is allowed for empty stations.

## P9_RL_001 — `resolve_archive_profiles`, contract `v10.0`

- Optimized profile: `profile_table` is a stable exact built-in `dict` with string keys, and no mapping mutation occurs during the call. Each reached record is a mapping with an exact-string `archive_code`; records are processed in input order.
- Append the mapped value when the key is present, including a mapped value of `None`; append `None` for an absent key. The implementation's internal cache must distinguish absent keys from present keys mapped to `None`.
- Preserve one output per record, duplicate records, and output order. Missing `archive_code` raises `KeyError` when that record is reached. Inputs are not mutated.
- Non-dict/custom mappings, non-string keys, and concurrent or reentrant mapping mutation are outside the optimized profile and must be refused or use a separately verified fallback.

## Verification and lineage

Contract version and SHA-256, source SHA-256, candidate SHA-256, pattern ID/version, prompt version, provider/model, selected example IDs, and canonical verifier result must be retained in candidate-attempt lineage. Provider output is untrusted until it passes the unchanged canonical verifier. Registry preflight is an applicability gate, not a correctness proof.
