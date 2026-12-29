"""Isolated Phase 9 adapter for canonical GreenCode generation, verification, and timing."""
from __future__ import annotations
import ast, csv, hashlib, json, os, shutil, subprocess, sys, time, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent
SCRIPTS = DATA / "scripts"
REPO = DATA.parent
sys.path.insert(0, str(HERE))
from family_specs_v9 import FAMILIES, build

LEDGER = HERE / "candidate_attempt_ledger_v9.jsonl"
ATTEMPTS = HERE / "attempts"
ATTEMPTS.mkdir(exist_ok=True)
def digest(data): return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()
def append(path, row):
    with open(path, "a", encoding="utf-8") as h: h.write(json.dumps(row, ensure_ascii=False, sort_keys=True)+"\n")
def write_json(path, value): path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
def ast_signature(src):
    tree=ast.parse(src); fs=[x for x in tree.body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef))]
    return fs[0] if len(fs)==1 else None
def sig_text(fn): return ast.unparse(ast.arguments(posonlyargs=fn.args.posonlyargs,args=fn.args.args,vararg=fn.args.vararg,kwonlyargs=fn.args.kwonlyargs,kw_defaults=fn.args.kw_defaults,kwarg=fn.args.kwarg,defaults=fn.args.defaults))

def init_families():
    for fid, f in FAMILIES.items():
        folder=HERE/"families"/f["category"]; folder.mkdir(parents=True,exist_ok=True)
        (folder/f"{fid}.py").write_text(f["source"],encoding="utf-8")
        f["source_path"]=(folder/f"{fid}.py").relative_to(HERE).as_posix()
        f["source_sha256"]=digest((folder/f"{fid}.py").read_bytes())
        f["contract_sha256"]=digest(f["contract"])
        f["workload_plan"]=[{"size":n,"description":f"Predeclared synthetic domain workload, n={n}; fixed seed; no outcome-dependent sizing."} for n in f["workloads"]]
    write_json(HERE/"family_definitions_v9.json",{k:{a:b for a,b in f.items() if a!="build"} for k,f in FAMILIES.items()})

def generate_one(fid):
    f=FAMILIES[fid]; aid=str(uuid.uuid4()); root=ATTEMPTS/aid; (root/"metadata").mkdir(parents=True); (root/"original_functions").mkdir()
    original=HERE/f["source_path"]; shutil.copyfile(original,root/"original_functions"/f"{fid}.py")
    row={"function_id":fid,"category":f["category"],"filename":f"original_functions/{fid}.py","optimization_pattern":f["pattern"]}
    with open(root/"metadata"/"functions_metadata.csv","w",newline="",encoding="utf-8") as h:
        w=csv.DictWriter(h,fieldnames=row);w.writeheader();w.writerow(row)
    attempt={"attempt_id":aid,"family_id":fid,"original_source_sha256":f["source_sha256"],"contract_version":f["contract_version"],"contract_sha256":f["contract_sha256"],"pattern_id":f["pattern"],"prompt_version":"canonical-GenerateRequest-v1 (complete request stored)","generator_source_sha256":digest((SCRIPTS/"generate_candidates.py").read_bytes()),"provider_source_sha256":digest((REPO/"services/ai-ml/generation/providers/demo.py").read_bytes()),"retrieved_example_ids":[],"provider":"canonical DemoProvider","model":None,"request_id":f"collect-{fid}-{aid}","response_id":None,"retry_history":[],"preflight":f["preflight"],"attempt_root":root.relative_to(HERE).as_posix()}
    applicable=fid=="P9_LTS_001"
    if not applicable:
        attempt.update(status="REJECTED_PATTERN_MISMATCH",generation_status="rejected_before_provider",failure_reason=f["preflight"],prompt_payload=None,complete_response=None,candidate_sha256=None)
        write_json(ATTEMPTS/aid/"attempt.json",attempt);append(LEDGER,attempt);return attempt
    # Invoke canonical orchestration with its in-memory root and metadata isolated to this attempt.
    sys.path.insert(0,str(SCRIPTS)); import common
    import generate_candidates as gc
    common.ROOT=root; gc.ROOT=root; gc.metadata=lambda:{fid:row}; gc.PATTERNS=[f["pattern"]]; gc.CATEGORY_PATTERN={f["category"]:f["pattern"]}
    from app.schemas.models import GenerateRequest
    from generation.providers.demo import DemoProvider
    captured=[]; original_call=DemoProvider.generate_sync
    def capture(self,request):
        response=original_call(self,request)
        captured.append({"request":request.model_dump(mode="json"),"response":response.model_dump(mode="json")})
        return response
    DemoProvider.generate_sync=capture
    try: rows=gc.run(REPO,[fid],root/"out",include_llm=False,resume=False)
    finally: DemoProvider.generate_sync=original_call
    payload=captured[0] if captured else None
    matches=[r for r in rows if r.get("candidate_code_path")]
    candidate_path=root/matches[0]["candidate_code_path"] if matches else None
    attempt.update(provider="demo",model="deterministic-template",prompt_payload=payload["request"] if payload else None,complete_response=payload["response"] if payload else None,
                   generation_status=matches[0]["generation_status"] if matches else rows[-1]["generation_status"],status="GENERATED" if matches else "NO_CHANGE",failure_reason="" if matches else rows[-1].get("detail","no candidate"),candidate_path=candidate_path.relative_to(HERE).as_posix() if candidate_path else None,candidate_sha256=digest(candidate_path.read_bytes()) if candidate_path else None)
    write_json(ATTEMPTS/aid/"attempt.json",attempt);append(LEDGER,attempt);return attempt

def verify_candidate(attempt):
    if attempt.get("status")!="GENERATED": return None
    fid=attempt["family_id"]; f=FAMILIES[fid]; orig=HERE/"families"/f["category"]/f"{fid}.py"; cand=HERE/attempt["candidate_path"]
    oh,ch=digest(orig.read_bytes()),digest(cand.read_bytes()); fn=ast_signature(cand.read_text(encoding="utf-8")); of=ast_signature(orig.read_text(encoding="utf-8"))
    result={"attempt_id":attempt["attempt_id"],"family_id":fid,"source_sha256_at_verification":oh,"candidate_sha256_at_verification":ch,"expected_name":f["name"],"signature_match":bool(fn and of and fn.name==f["name"] and ast.dump(fn.args)==ast.dump(of.args)),"status":"NOT_RUN"}
    if not result["signature_match"]: result.update(status="REJECTED_SIGNATURE",reason="exact top-level function name/arguments mismatch")
    else:
        script=HERE/"_verify_child.py"; write_json(HERE/"_verify_spec.json",{"fid":fid,"edges":f["edges"],"source":str(orig),"candidate":str(cand),"repo":str(REPO)})
        try:
            p=subprocess.run([sys.executable,"-B",str(script),str(HERE/"_verify_spec.json")],capture_output=True,text=True,timeout=180,cwd=HERE)
            result.update(json.loads(p.stdout) if p.returncode==0 else {"status":"EXECUTION_FAILED","reason":p.stderr[-1200:]})
        except subprocess.TimeoutExpired: result.update(status="EXECUTION_FAILED",reason="canonical verifier subprocess timeout")
    result["static_validator"]=canonical_static(orig,cand)
    result["eligible_for_benchmark"]=result["status"]=="CORRECTNESS_PASSED" and oh==attempt["original_source_sha256"] and ch==attempt["candidate_sha256"]
    path=HERE/"correctness"/f"{attempt['attempt_id']}.json";path.parent.mkdir(exist_ok=True);write_json(path,result);return result

def canonical_static(orig,cand):
    sys.path.insert(0,str(REPO))
    try:
        from services.analysis.schemas import PatchCandidate
        from services.analysis.verification import verify_candidate_patch
        r=verify_candidate_patch(PatchCandidate(original_source=orig.read_text(),optimized_snippet=cand.read_text(),file_path="function.py",start_line=1,end_line=len(orig.read_text().splitlines()),candidate_id="p9",opportunity_id="p9"))
        return "passed" if r.verification_passed else "failed"
    except Exception as e:return f"error: {type(e).__name__}: {e}"

def benchmark_candidate(attempt, verification):
    if not verification or not verification.get("eligible_for_benchmark"): return []
    fid=attempt["family_id"]; f=FAMILIES[fid]; orig=HERE/"families"/f["category"]/f"{fid}.py"; cand=HERE/attempt["candidate_path"]
    if digest(orig.read_bytes())!=verification["source_sha256_at_verification"] or digest(cand.read_bytes())!=verification["candidate_sha256_at_verification"]: raise RuntimeError("verified hashes changed; benchmark blocked")
    sys.path.insert(0,str(SCRIPTS)); import run_benchmarks as bench
    results=[]; rawfile=HERE/"results"/"raw_timing_observations_v9.jsonl"; rawfile.parent.mkdir(exist_ok=True)
    for wi,size in enumerate(f["workloads"]):
        workload_seed=914000+wi
        class Spec:
            pass
        bench.SPECS[fid]={"workloads":[(n,f"predeclared n={n}") for n in f["workloads"]],"build":lambda n,rng,fid=fid:build(fid,n,rng)}
        runs=[]
        # One prespecified remeasurement is retained if either reliability condition fails.
        for runno in range(2):
            job={"function_id":fid,"workload":wi,"input_seed":workload_seed+runno,"original":str(orig),"candidate":str(cand)}
            child_input=HERE/'_benchmark_job.json'; write_json(child_input,{"scripts":str(SCRIPTS),"sizes":f['workloads'],"job":job})
            try:
                proc=subprocess.run([sys.executable,"-B",str(HERE/'_benchmark_child.py'),str(child_input)],capture_output=True,text=True,timeout=bench.CONFIG['timeout_s'],cwd=HERE)
                if proc.returncode: raise RuntimeError(proc.stderr[-1000:])
                observations=json.loads(proc.stdout)
            except Exception as e:
                fail={"experiment_id":f"{fid}-{attempt['attempt_id']}-w{wi}-r{runno}","family_id":fid,"attempt_id":attempt['attempt_id'],"workload_index":wi,"run_index":runno,"status":"EXECUTION_FAILED","failure_reason":f"{type(e).__name__}: {e}"}
                append(HERE/'results'/'benchmark_execution_failures_v9.jsonl',fail);runs.append(fail);break
            summary=bench.analyse(observations,workload_seed+runno)
            min_ms=min(o['elapsed_ns']/1e6 for o in observations if o['phase']=='measured')
            max_rel=max(summary[k+'_iqr_ms']/summary[k+'_median_runtime_ms'] for k in ('original','candidate'))
            reliable=min_ms>=5.0 and max_rel<=.30
            expid=f"{fid}-{attempt['attempt_id']}-w{wi}-r{runno}"
            for o in observations: append(rawfile,{"experiment_id":expid,"family_id":fid,"attempt_id":attempt['attempt_id'],"workload_index":wi,"workload_seed":workload_seed,"timing_seed":workload_seed+runno,"bootstrap_seed":workload_seed+runno,"run_index":runno,**o})
            row={"experiment_id":expid,"family_id":fid,"attempt_id":attempt['attempt_id'],"workload_index":wi,"input_size":size,"workload_description":f"predeclared deterministic workload size n={size}","candidate_sha256":verification['candidate_sha256_at_verification'],"original_sha256":verification['source_sha256_at_verification'],"measured_repetitions":bench.CONFIG['repetitions'],"warmup_count":bench.CONFIG['warmup'],"timing_seed":workload_seed+runno,"bootstrap_seed":workload_seed+runno,"min_measured_batch_ms":min_ms,"max_relative_iqr":max_rel,"reliability_pass":reliable,"run_index":runno,**summary}
            row['outcome']=summary['benchmark_status'] if reliable and summary['benchmark_status'] in ('IMPROVED','REGRESSED') else 'UNCERTAIN'
            row['outcome_reason']='reliable canonical interval decision' if reliable else ('minimum measured batch < 5 ms' if min_ms<5 else 'relative IQR > 0.30')
            runs.append(row)
            if reliable: break
        results.extend(runs)
    out=HERE/'results'/'benchmark_results_v9.jsonl'
    for r in results: append(out,r)
    return results

if __name__=="__main__":
    init_families()
    if LEDGER.exists():
        for line in LEDGER.read_text(encoding='utf-8').splitlines():
            old=json.loads(line)
            if old.get('family_id') in FAMILIES and old.get('original_source_sha256')!=FAMILIES[old['family_id']]['source_sha256']:
                inv=HERE/'invalidations_v9.jsonl'
                seen={json.loads(x)['attempt_id'] for x in inv.read_text().splitlines()} if inv.exists() else set()
                if old['attempt_id'] not in seen: append(inv,{"attempt_id":old['attempt_id'],"family_id":old['family_id'],"status":"INVALIDATED_SOURCE_HASH_MISMATCH","reason":"Initial adapter hashed the in-memory text rather than the Windows on-disk bytes; preserved as an immutable failed attempt and excluded from verification/benchmark evidence."})
    for fid in FAMILIES:
        a=generate_one(fid); print(fid,a["status"],a["generation_status"])
        v=verify_candidate(a)
        if v and v.get('eligible_for_benchmark'): benchmark_candidate(a,v)
