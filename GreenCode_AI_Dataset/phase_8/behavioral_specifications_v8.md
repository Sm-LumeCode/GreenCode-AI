# Phase 8 behavioral specifications

These contracts and task definitions were frozen before final candidate verification and benchmark analysis. Each family is independent; multiple candidate sources and workload sizes remain observations within that family.

## LTS_031 - Filter telemetry records by enabled (site, sensor) pairs

**Category:** `list_to_set`  
**Original:** `original_functions/list_to_set/function_031.py`  
**Candidate pattern:** `PY-MEM-001`

Telemetry records are returned in input order, including duplicate records. Keep a record only when its exact (site, sensor) pair occurs in enabled_pairs. Empty inputs return an empty list. Inputs are not mutated.

## LTS_032 - Filter deployment names by exact approved environment names

**Category:** `list_to_set`  
**Original:** `original_functions/list_to_set/function_032.py`  
**Candidate pattern:** `PY-MEM-001`

Keep deployment strings whose exact value is in approved. Preserve order and duplicates, do not normalize case, and do not mutate either input.

## LTS_033 - Keep access requests matching allowed (principal, resource, action) triples

**Category:** `list_to_set`  
**Original:** `original_functions/list_to_set/function_033.py`  
**Candidate pattern:** `PY-MEM-001`

Keep request dictionaries in input order when the exact triple is present in allowed. Duplicate requests remain duplicated. Missing keys raise KeyError as ordinary indexing does.

## LTS_034 - Filter package manifests against a list of blocked license identifiers

**Category:** `list_to_set`  
**Original:** `original_functions/list_to_set/function_034.py`  
**Candidate pattern:** `PY-MEM-001`

Keep manifest rows whose license string is not in blocked. Preserve order and repeated rows. A missing license key raises KeyError.

## LTS_035 - Count distinct alert signatures per sensor group in first-seen group order

**Category:** `list_to_set`  
**Original:** `original_functions/list_to_set/function_035.py`  
**Candidate pattern:** `PY-DUPLICATE-SET-001`

Return a dict whose keys follow first-seen sensor order and whose values count distinct (region, day) pairs per sensor. Duplicate alerts do not increase counts. Inputs are unchanged.

## NL_031 - Find token pairs with Levenshtein distance at most one

**Category:** `nested_loops`  
**Original:** `original_functions/nested_loops/function_031.py`  
**Candidate pattern:** `PY-INDEX-001`

For each i<j, append (i,j) if the two strings are equal or one single insertion, deletion, or substitution apart. Preserve lexicographic pair order.

## NL_032 - Sum orthogonal neighbors for each cell in a rectangular grid

**Category:** `nested_loops`  
**Original:** `original_functions/nested_loops/function_032.py`  
**Candidate pattern:** `PY-INDEX-001`

Return a new grid where each cell is the sum of existing up, down, left, and right neighbors. Diagonals do not count. Empty grid returns empty.

## NL_033 - Match sensor calibration records to the first same-device version

**Category:** `nested_loops`  
**Original:** `original_functions/nested_loops/function_033.py`  
**Candidate pattern:** `PY-INDEX-001`

For each observation, return the first calibration index with equal device and version. Missing matches are None. Duplicate calibrations resolve to the first.

## NL_034 - Find repeated binary patterns across byte records

**Category:** `nested_loops`  
**Original:** `original_functions/nested_loops/function_034.py`  
**Candidate pattern:** `PY-INDEX-001`

Return each pair of distinct record indices whose byte strings share at least one common length-three contiguous byte sequence. Preserve i<j lexicographic order.

## NL_035 - Find ordered pairs of deployment waves with conflicting service sets

**Category:** `nested_loops`  
**Original:** `original_functions/nested_loops/function_035.py`  
**Candidate pattern:** `PY-INDEX-001`

Return wave index pairs i<j when their service-name lists share at least one exact name. Keep lexicographic order and do not collapse duplicate wave records.

## LI_031 - Normalize Unicode strings using one fixed normalization form

**Category:** `loop_invariant`  
**Original:** `original_functions/loop_invariant/function_031.py`  
**Candidate pattern:** `PY-INVARIANT-HOIST-001`

Return each input string normalized using the supplied form. Preserve order and duplicates. An unsupported form raises the standard library exception.

## LI_032 - Convert timestamp strings using one fixed timezone offset

**Category:** `loop_invariant`  
**Original:** `original_functions/loop_invariant/function_032.py`  
**Candidate pattern:** `PY-INVARIANT-HOIST-001`

Parse each ISO timestamp and return its UTC-normalized ISO string after applying the same fixed offset in minutes. Invalid timestamps raise ValueError.

## LI_033 - HTML-escape each text fragment with a fixed quote policy

**Category:** `loop_invariant`  
**Original:** `original_functions/loop_invariant/function_033.py`  
**Candidate pattern:** `PY-INVARIANT-HOIST-001`

Return html.escape(value, quote=quote) for each string, preserving order and duplicates.

## LI_034 - Decode each URL path using one fixed decoding policy

**Category:** `loop_invariant`  
**Original:** `original_functions/loop_invariant/function_034.py`  
**Candidate pattern:** `PY-INVARIANT-HOIST-001`

Return urllib.parse.unquote(value, errors=errors) for each string; preserve order. Invalid error-handler names propagate the standard exception.

## LI_035 - Parse records with one reusable JSON decoder configuration

**Category:** `loop_invariant`  
**Original:** `original_functions/loop_invariant/function_035.py`  
**Candidate pattern:** `PY-INVARIANT-HOIST-001`

Decode each JSON text and return parsed values in input order. JSONDecodeError is propagated. The parse_float hook uses Decimal.

## RL_031 - Select the longest matching IP route prefix for each address

**Category:** `repeated_lookup`  
**Original:** `original_functions/repeated_lookup/function_031.py`  
**Candidate pattern:** `PY-INDEX-001`

For each address, return the payload of the matching network with the greatest prefix length, or None when no network matches. Ties use first route order.

## RL_032 - Resolve message templates through ordered locale fallback chains

**Category:** `repeated_lookup`  
**Original:** `original_functions/repeated_lookup/function_032.py`  
**Candidate pattern:** `PY-INDEX-001`

For each requested locale, follow its fallback list and return the first available template, else None. Preserve requested locale order.

## RL_033 - Find duplicate idempotency keys in a request stream

**Category:** `repeated_lookup`  
**Original:** `original_functions/repeated_lookup/function_033.py`  
**Candidate pattern:** `PY-INDEX-001`

Return later request indices whose idempotency key occurred earlier. Preserve input order; None keys are ignored.

## RL_034 - Choose the most specific access-control rule for each operation

**Category:** `repeated_lookup`  
**Original:** `original_functions/repeated_lookup/function_034.py`  
**Candidate pattern:** `PY-INDEX-001`

For each (principal, action), return the decision from the matching rule with greatest specificity score; equal scores use first rule. Return None when no rule applies.

## RL_035 - Resolve MIME type by the longest matching filename suffix

**Category:** `repeated_lookup`  
**Original:** `original_functions/repeated_lookup/function_035.py`  
**Candidate pattern:** `PY-INDEX-001`

For each filename, return the value for its longest case-sensitive suffix from mappings, or the default. Equal suffix lengths use first mapping order.

## Workloads

Deterministic builders and seeds are in `specs_phase8.py`. Workload sizes are 12/120/1,200 for list-to-set and loop-invariant families and 12/80/400 for nested-loop and repeated-lookup families. Builders preserve domain-specific argument shapes and descriptions are included in each benchmark row. Workload variants are not independent families.

## Correctness and benchmark protocol

The independent differential suite compares outputs, exception type and message, and post-call argument state on deterministic cases, 500 seeded small workload instances, and every planned benchmark input. Correctness failures and execution failures receive no performance label.

Performance uses the user-approved two-sided 95% paired percentile bootstrap over 20 matched speedup ratios with 10,000 resamples and the 1.05/0.95 decision band. The existing maximum relative-IQR rule of 0.30 and minimum observed batch duration of 5 ms apply. Unreliable measurements are `UNCERTAIN`. Energy is unavailable and is not used as a label.
