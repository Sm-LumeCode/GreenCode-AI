# Phase 9 v10 generation and verification report

**Scope:** One canonical Demo collector attempt per independent family. Generation completed once per family. Canonical correctness verification ran in bounded subprocesses using the unchanged `verify_candidates.py` worker and static validator through a family-aware adapter. No candidate was edited. No benchmark, speedup calculation, or model training was run.

## Pre-generation checks

All three checks passed before the collector was called:

- Each route existed in the central registry, was Demo-enabled, resolved `APPLICABLE` for its exact family AST, and matched contract `v10.0` and pattern version `1.0.0`.
- The v10 contract-section hash, family source text hash, family-spec file hash, and contract addenda file hash were recorded in `v10_pilot_001/pre_generation_checks.json`.
- The fresh `v10_pilot_001` directory did not exist, so there was no prior v10 candidate or attempt to resume or reuse.
- `CandidateResponse` declared `verification_status="pending_canonical_verification"`. Generated response snapshots retain that status.

The spec source text was copied into a new isolated workspace for each family. Its normalized text matched the frozen v10 family spec. Raw Windows file hashes are recorded separately because text writes use CRLF.

## Per-family results

| Family | Generation | Pattern / contract | Candidate ID | Candidate file SHA-256 | Canonical verification | Final benchmark eligibility |
|---|---|---|---|---|---|---|
| P9_NL_001 | Generated once via canonical collector and Demo | `PY-ORDERED-MULTI-MATCH-001` v1.0.0 / v10.0 | `503a4eeb-707a-4b4e-8a0b-afdf610cfcdb` | `d8875eae0107426151733dd08e01537bc0ad3bc5a643f1371fb5ce9e9c5f9644` | **Passed** | Eligible, pending approval to benchmark |
| P9_LI_001 | Generated once via canonical collector and Demo | `PY-LAZY-JOIN-HOIST-001` v1.0.0 / v10.0 | `3fcd0826-29f4-4eff-8838-7da366935064` | `049668c40fba1a5dbb0fdfb9ba7eb3e0f45b34f2d075aeede3a1d79603d7a478` | **Failed** | Not eligible |
| P9_RL_001 | Generated once via canonical collector and Demo | `PY-REPEATED-DICT-LOOKUP-001` v1.0.0 / v10.0 | `45c4b71e-3e9b-4277-8730-a9fe54d44878` | `2fb6cb45ea1a07fcfae4730368c988e97ddbb478344f0da93d752d9f50fda7dc` | **Passed** | Eligible, pending approval to benchmark |

All generated response snapshots report `pending_canonical_verification` before the separate canonical verification results below. Each family had one collector attempt and an empty retry history. No family was retried to obtain a passing outcome.

### P9_NL_001

- Source file SHA-256: `02b8700e714f8b0342818283cf189f7a970d44e8537f41fd1253d2a4be2c4eff`
- Canonical collector attempt ID: `780d5524-e77f-4851-97a1-7e2fc278fb1e`
- Frozen source text SHA-256: `55a0a717ae294f60a35b9868bb7bb8c1aa3390e7622f2fc4dbe478fc6d7ec031`
- Contract section SHA-256: `380b09dacf86b024969fb191f01d5eb7e35cceb259c4db07c78e6ac39d1b0e0b`
- Family-spec file SHA-256: `4827272573ccab430724b5c0f1d3cf922dd77290405f6124b0f0fd31c3d3d2c1`
- Candidate response text SHA-256 (the hash in the collector manifest): `b301a12ad0e23a6ff84469c617ced0c5e587adcfd1843f4dc77b22cf5b677f5d`
- Prompt version: `phase9-demo-v10.0`; retrieved example IDs: `[]`.
- Canonical checks: static validation passed; exact signature passed; **508 deterministic cases, 0 failures, 0 review-only differences**; Hypothesis reported no failure in up to **1,500 examples**; nested pair member identity check passed. The deterministic suite included empty inputs, missing keys, duplicates/order, unsupported key/container fallback, and post-call mutation observation.
- Result: **correctness passed**. This is one independent family and one candidate.

### P9_LI_001

- Source file SHA-256: `f2479748eaf48d73a635b7bed81683cb21ba4268a45c181ca415fb000d59b4eb`
- Canonical collector attempt ID: `972ece2c-edbc-44d9-a5ba-c04921185f3f`
- Frozen source text SHA-256: `2e173dde0b574e1728b27e6c0ff9d463d4bcd99e1afcb49d9f69c20ad9c220ce`
- Contract section SHA-256: `254c01fa7f869af35523b3e2292dd12c39bfe39d6af04955df72014dfcbf9d9a`
- Family-spec file SHA-256: `4827272573ccab430724b5c0f1d3cf922dd77290405f6124b0f0fd31c3d3d2c1`
- Candidate response text SHA-256 (the hash in the collector manifest): `dc5ef1dbf53d428e8b333a5bcdb1e64e29caeb5762709d0056582231940c824b`
- Prompt version: `phase9-demo-v10.0`; retrieved example IDs: `[]`.
- Canonical checks: static validation passed; exact signature passed; **506 deterministic cases, 1 failure, 0 review-only differences**; Hypothesis reported no failure in up to **1,500 examples**. The failure input was `([], object())`. Both implementations returned `[]`; the verifier then compared post-call representations of the separately deep-copied opaque objects and saw different memory addresses, classifying that as “different mutation, callback calls or output.”
- Result: **correctness failed under the unchanged canonical verifier**. This observation may be a verifier representation artifact, but it remains a failure. The candidate is not benchmark-eligible. The test or candidate was not altered to turn it into a pass.

### P9_RL_001

- Source file SHA-256: `cbeb99ed1afcdc4fbab96ca72ca088f233ff479990d118906c5f0d5566f4bccc`
- Canonical collector attempt ID: `04d31125-456f-4cb2-b188-b8a1c62238c1`
- Frozen source text SHA-256: `89fba29c0b225d0d73b92a7cc827ae8731c28bc8473c8b484de67f3390d2da0a`
- Contract section SHA-256: `b4f1b48a0493909e9f3a9097aca7bcb428edb0f4a54e84358cf007ba8e248808`
- Family-spec file SHA-256: `4827272573ccab430724b5c0f1d3cf922dd77290405f6124b0f0fd31c3d3d2c1`
- Candidate response text SHA-256 (the hash in the collector manifest): `e497042db2a4fc53aa1104168ea012593441b9430515fe588895bee050bb3dc9`
- Prompt version: `phase9-demo-v10.0`; retrieved example IDs: `[]`.
- Canonical checks: static validation passed; exact signature passed; **506 deterministic cases, 0 failures, 0 review-only differences**; Hypothesis reported no failure in up to **1,500 examples**. The suite covered absent versus present-`None`, duplicate keys/records, missing fields, non-string-key fallback, one-shot record fallback, and post-call mutation observation.
- Result: **correctness passed**. This is one independent family and one candidate.

## Verification method and evidence limits

- The adapter imported `GreenCode_AI_Dataset/scripts/verify_candidates.py` and called its unchanged `worker` and `static_check`; only family-specific edge cases, seeded random builders, and Hypothesis strategies were registered in memory for the three new family IDs. The verifier source was not edited.
- The same frozen candidate was checked twice: the first verifier output was inspected, and the second identical run was persisted to `verification_results_v10.jsonl`. No candidate was regenerated or changed. The LI deterministic failure reproduced on both runs.
- Each worker ran in a subprocess with a 120-second timeout. The existing worker configuration ran 500 seeded random cases plus the deterministic edges and up to 1,500 seeded Hypothesis examples. Signature comparison was exact. The canonical worker observed post-call argument state for mutation checks; the additional NL assertion checked the original trip/window object identities inside output pairs.
- No output from an unreliable or failed candidate was promoted to benchmark evidence. Benchmark eligibility is only a gate; no measurement was made.
- The collector’s response hash is over normalized candidate text. On Windows, the written candidate file has CRLF, so its raw file SHA-256 differs. Both values are retained, and normalized candidate text matches the collector-declared hash for all three candidates. Candidate files were not rewritten to normalize line endings.
- The temporary wrapper raised a post-generation hash comparison because it compared the normalized response hash with the raw CRLF file hash. This did not indicate a candidate-content mismatch. Collector manifests and candidate files established one generated candidate per family. The attempt records include a clearly marked response snapshot reconstructed from that manifest and unchanged candidate file; the original response object was not durably captured. This is a lineage limitation, not hidden evidence.

## Exact outputs created

- `GreenCode_AI_Dataset/phase_9/phase9_v10_generation_verification_report.md`
- `GreenCode_AI_Dataset/phase_9/v10_pilot_001/pre_generation_checks.json`
- `GreenCode_AI_Dataset/phase_9/v10_pilot_001/verification_adapter_v10.py`
- `GreenCode_AI_Dataset/phase_9/v10_pilot_001/verification_results_v10.jsonl`
- `GreenCode_AI_Dataset/phase_9/v10_pilot_001/attempt_ledger.jsonl`
- Three per-attempt records under `v10_pilot_001/attempts/`
- Three isolated source workspaces, each with `original_functions/<family>.py`, `functions_metadata.csv`, and the canonical collector’s `collection/candidates_manifest.csv`.
- Three candidate files under `v10_pilot_001/<family>/workspace/generated_candidates/<category>/`.

No Phase 9 v9 files or benchmark evidence, Phase 8 files, v3/v4 data, models, production code, UI, energy code, or canonical verifier files were modified. No benchmark was run. **Only P9_NL_001 and P9_RL_001 are eligible for a future approved benchmark; P9_LI_001 is not.**
