"""Collect candidates. Calls the repository's DemoProvider (and optionally GroqProvider) unmodified."""
import asyncio
import shutil
import sys
import time
import hashlib
import json
from uuid import uuid4

from common import ROOT, metadata, read_csv, write_csv

PATTERN_REGISTRY = {}
PATTERNS = ()
# Kept as an empty compatibility symbol for older isolated adapters. Routing
# never consults category defaults.
CATEGORY_PATTERN = {}
FIELDS = ["function_id", "attempted_generator", "candidate_source", "candidate_id", "generation_status",
          "transformation", "candidate_code_path", "detail", "attempt_id", "pattern_version",
          "contract_version", "prompt_version", "candidate_sha256", "retrieved_example_ids", "refusal_reason"]


def run(repo, ids, out, include_llm=False, resume=False):
    sys.path[:0] = [f"{repo}/services/ai-ml", repo]
    global PATTERNS, PATTERN_REGISTRY
    from generation.pattern_registry import PATTERNS as REGISTRY, resolve
    PATTERN_REGISTRY = REGISTRY
    if not PATTERNS:
        PATTERNS = tuple(REGISTRY)
    from app.config import Settings
    from app.schemas.models import GenerateRequest
    from generation.providers.demo import DemoProvider

    manifest_path = out / "candidates_manifest.csv"
    rows = read_csv(manifest_path) if (resume and manifest_path.exists()) else []
    done_pairs = {(r["function_id"], r["attempted_generator"]) for r in rows}

    llm_provider = None
    if include_llm:
        try:
            from generation.providers.groq import GroqProvider
            settings = Settings()
            if settings.get_groq_api_key().strip():
                llm_provider = GroqProvider(settings)
        except Exception:
            llm_provider = None

    meta = metadata()
    for fid in ids:
        item = meta[fid]
        original = (ROOT / item["filename"]).read_text(encoding="utf-8")
        stem = item["filename"].split("/")[-1][:-3]
        folder = ROOT / "generated_candidates" / item["category"]
        folder.mkdir(parents=True, exist_ok=True)

        # 1. Demo routes selected only after registry AST and contract preflight.
        if (fid, "greencode_demo") not in done_pairs:
            found = 0
            for pattern in PATTERNS:
                spec = PATTERN_REGISTRY[pattern]
                compatibility = resolve(pattern, original, "demo", contract_version=spec.contract_version,
                                        category=item.get("category"))
                if not compatibility.applicable:
                    continue
                try:
                    response = DemoProvider().generate_sync(GenerateRequest(
                        opportunity_id=f"collect-{fid}", original_code=original, pattern=pattern,
                        pattern_version=compatibility.pattern_version, contract_version=compatibility.contract_version,
                        category=item.get("category"), provider="demo"))
                    code = response.optimized_code
                    if code.strip() and code.strip() != original.strip():
                        target = folder / f"{stem}__greencode_demo__{pattern}.py"
                        target.write_text(code, encoding="utf-8")
                        found += 1
                        status = "generated"
                        path = target.relative_to(ROOT).as_posix()
                    else:
                        status = "refused" if response.status == "refused" else "no_change"
                        path = ""
                    rows.append(dict(function_id=fid, attempted_generator="greencode_demo",
                                     candidate_source="greencode_demo", generation_status=status,
                                     candidate_id=response.candidate_id, transformation=pattern,
                                     candidate_code_path=path, detail=response.explanation,
                                     attempt_id=str(uuid4()), pattern_version=response.pattern_version or compatibility.pattern_version,
                                     contract_version=response.contract_version or compatibility.contract_version,
                                     prompt_version=response.prompt_version or compatibility.prompt_version,
                                     candidate_sha256=response.candidate_sha256 or hashlib.sha256(code.encode("utf-8")).hexdigest(),
                                     retrieved_example_ids=json.dumps(response.retrieved_example_ids),
                                     refusal_reason=compatibility.reason.value if compatibility.reason else ""))
                except Exception as error:
                    rows.append(dict(function_id=fid, attempted_generator="greencode_demo",
                                     candidate_source="greencode_demo", generation_status="error",
                                     candidate_id=f"demo-{pattern}", transformation=pattern, candidate_code_path="",
                                     detail=f"{type(error).__name__}: {error}", attempt_id=str(uuid4()),
                                     pattern_version=compatibility.pattern_version, contract_version=compatibility.contract_version,
                                     prompt_version=compatibility.prompt_version, candidate_sha256="",
                                     retrieved_example_ids=json.dumps(compatibility.example_ids), refusal_reason=""))
            if not found and not any(r.get("function_id") == fid and r.get("attempted_generator") == "greencode_demo" for r in rows):
                rows.append(dict(function_id=fid, attempted_generator="greencode_demo",
                                 candidate_source="no_candidate", generation_status="no_candidate",
                                 candidate_id="none",
                                 transformation="", candidate_code_path="", detail="No registry pattern passed task-level AST preflight.",
                                 attempt_id=str(uuid4()), pattern_version="", contract_version="", prompt_version="",
                                 candidate_sha256="", retrieved_example_ids="[]", refusal_reason="NOT_APPLICABLE"))

        # 2. greencode_llm (optional live GroqProvider)
        if include_llm and (fid, "greencode_llm") not in done_pairs:
            matches = [pid for pid in PATTERNS if resolve(pid, original, "groq",
                       contract_version=PATTERN_REGISTRY[pid].contract_version,
                       category=item.get("category")).applicable]
            llm_pat = matches[0] if len(matches) == 1 else ""
            if not llm_pat:
                rows.append(dict(function_id=fid, attempted_generator="greencode_llm", candidate_source="greencode_llm",
                                 generation_status="refused", candidate_id="groq-route-refused", transformation="",
                                 candidate_code_path="", detail="No unique Groq-compatible registry route passed AST preflight.",
                                 attempt_id=str(uuid4()), pattern_version="", contract_version="", prompt_version="",
                                 candidate_sha256="", retrieved_example_ids="[]", refusal_reason="NOT_APPLICABLE"))
                write_csv(manifest_path, rows, FIELDS)
                continue
            if llm_provider is None:
                rows.append(dict(function_id=fid, attempted_generator="greencode_llm",
                                 candidate_source="greencode_llm", generation_status="unavailable",
                                 candidate_id="groq-unavailable", transformation=llm_pat,
                                 candidate_code_path="", detail="GroqProvider not configured", attempt_id=str(uuid4()),
                                 pattern_version=PATTERN_REGISTRY[llm_pat].version,
                                 contract_version=PATTERN_REGISTRY[llm_pat].contract_version,
                                 prompt_version=PATTERN_REGISTRY[llm_pat].prompt_version, candidate_sha256="",
                                 retrieved_example_ids="[]", refusal_reason="PROVIDER_UNAVAILABLE"))
            else:
                try:
                    lines = original.splitlines()
                    req = GenerateRequest(
                        opportunity_id=f"collect-llm-{fid}",
                        original_code=original,
                        pattern=llm_pat,
                        provider="groq",
                        category=item["category"].upper(),
                        pattern_version=PATTERN_REGISTRY[llm_pat].version,
                        contract_version=PATTERN_REGISTRY[llm_pat].contract_version,
                        target_start_line=1,
                        target_end_line=max(1, len(lines)),
                    )
                    resp = asyncio.run(llm_provider.generate(req))
                    code = (resp.optimized_code or "").strip()
                    if resp.refusal or resp.status == "refused":
                        rows.append(dict(function_id=fid, attempted_generator="greencode_llm",
                                         candidate_source="greencode_llm", generation_status="refused",
                                         candidate_id=f"llm-{llm_pat}", transformation=llm_pat,
                                         candidate_code_path="", detail=str(resp.refusal or resp.explanation)[:300],
                                         attempt_id=str(uuid4()), pattern_version=resp.pattern_version or PATTERN_REGISTRY[llm_pat].version,
                                         contract_version=resp.contract_version or PATTERN_REGISTRY[llm_pat].contract_version,
                                         prompt_version=resp.prompt_version or PATTERN_REGISTRY[llm_pat].prompt_version,
                                         candidate_sha256=resp.candidate_sha256 or hashlib.sha256(b"").hexdigest(),
                                         retrieved_example_ids=json.dumps(resp.retrieved_example_ids), refusal_reason="PROVIDER_REFUSAL"))
                    elif code and code != original.strip():
                        target = folder / f"{stem}__greencode_llm__{llm_pat}.py"
                        target.write_text(resp.optimized_code, encoding="utf-8")
                        rows.append(dict(function_id=fid, attempted_generator="greencode_llm",
                                         candidate_source="greencode_llm", generation_status="generated",
                                         candidate_id=f"llm-{llm_pat}", transformation=llm_pat,
                                         candidate_code_path=target.relative_to(ROOT).as_posix(), detail="", attempt_id=str(uuid4()),
                                         pattern_version=resp.pattern_version or PATTERN_REGISTRY[llm_pat].version,
                                         contract_version=resp.contract_version or PATTERN_REGISTRY[llm_pat].contract_version,
                                         prompt_version=resp.prompt_version or PATTERN_REGISTRY[llm_pat].prompt_version,
                                         candidate_sha256=hashlib.sha256(resp.optimized_code.encode("utf-8")).hexdigest(),
                                         retrieved_example_ids=json.dumps(resp.retrieved_example_ids), refusal_reason=""))
                    else:
                        rows.append(dict(function_id=fid, attempted_generator="greencode_llm",
                                         candidate_source="greencode_llm", generation_status="no_change",
                                         candidate_id=f"llm-{llm_pat}", transformation=llm_pat,
                                         candidate_code_path="", detail="LLM returned empty or unchanged code", attempt_id=str(uuid4()),
                                         pattern_version=PATTERN_REGISTRY[llm_pat].version,
                                         contract_version=PATTERN_REGISTRY[llm_pat].contract_version,
                                         prompt_version=PATTERN_REGISTRY[llm_pat].prompt_version,
                                         candidate_sha256=hashlib.sha256(resp.optimized_code.encode("utf-8")).hexdigest(),
                                         retrieved_example_ids=json.dumps(resp.retrieved_example_ids), refusal_reason=""))
                    time.sleep(0.4)
                except Exception as error:
                    rows.append(dict(function_id=fid, attempted_generator="greencode_llm",
                                     candidate_source="greencode_llm", generation_status="error",
                                     candidate_id=f"llm-{llm_pat}", transformation=llm_pat,
                                     candidate_code_path="", detail=f"{type(error).__name__}: {error}"[:300]))

        # 3. handwritten_reference
        if (fid, "handwritten") not in done_pairs:
            for version, suffix in (("v1", ""), ("v2", "_v2")):
                reference = ROOT / "reference_candidates" / item["category"] / f"{stem}{suffix}.py"
                if not reference.exists():
                    continue
                target = folder / f"{stem}__handwritten_reference{suffix}.py"
                shutil.copyfile(reference, target)
                rows.append(dict(function_id=fid, attempted_generator="handwritten",
                                 candidate_source="handwritten_reference", candidate_id=version,
                                 generation_status="written_by_hand",
                                 transformation=item["optimization_pattern"],
                                 candidate_code_path=target.relative_to(ROOT).as_posix(), detail=""))

        write_csv(manifest_path, rows, FIELDS)
    return rows
