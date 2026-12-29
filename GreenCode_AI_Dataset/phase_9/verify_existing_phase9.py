"""Verify only hash-valid, non-invalidated existing Phase 9 attempts."""
import ast, hashlib, json, subprocess, sys, uuid
from pathlib import Path
from family_specs_v9 import FAMILIES

ROOT=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ledger=[json.loads(x) for x in (ROOT/'candidate_attempt_ledger_v9.jsonl').read_text(encoding='utf-8').splitlines() if x]
invalid={json.loads(x)['attempt_id'] for x in (ROOT/'invalidations_v9.jsonl').read_text(encoding='utf-8').splitlines() if x}
out=ROOT/'verification_environment_results_v9_rerun.jsonl'
done={json.loads(x)['attempt_id'] for x in out.read_text(encoding='utf-8').splitlines() if x} if out.exists() else set()
checks=[]
for a in ledger:
    if a.get('status')!='GENERATED' or a['attempt_id'] in invalid or a['attempt_id'] in done: continue
    f=FAMILIES[a['family_id']]; source=ROOT/'families'/f['category']/f"{a['family_id']}.py"; contract_hash=hashlib.sha256(f['contract'].encode()).hexdigest();candidate=ROOT/a['candidate_path']
    if sha(source)!=a['original_source_sha256'] or contract_hash!=a['contract_sha256'] or sha(candidate)!=a['candidate_sha256']:
        row={'attempt_id':a['attempt_id'],'family_id':a['family_id'],'status':'BLOCKED_HASH_MISMATCH','source_sha256':sha(source),'contract_sha256':contract_hash,'candidate_sha256':sha(candidate)}
    else:
        fn=next((n for n in ast.parse(candidate.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef)),None)
        source_fn=next((n for n in ast.parse(source.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef)),None)
        signature_ok=bool(fn and source_fn and fn.name==f['name'] and ast.dump(fn.args)==ast.dump(source_fn.args))
        if not signature_ok:
            row={'attempt_id':a['attempt_id'],'family_id':a['family_id'],'status':'REJECTED_SIGNATURE','reason':'function name/arguments differ'}
        else:
            spec=ROOT/f'_verify_spec_{a["attempt_id"]}.json'
            spec.write_text(json.dumps({'fid':a['family_id'],'edges':f['edges'],'source':str(source),'candidate':str(candidate),'repo':str(ROOT.parents[1])}),encoding='utf-8')
            try:
                p=subprocess.run([sys.executable,'-B',str(ROOT/'_verify_child.py'),str(spec)],capture_output=True,text=True,timeout=180,cwd=ROOT)
                row=json.loads(p.stdout) if p.returncode==0 else {'status':'EXECUTION_FAILED','reason':p.stderr[-1600:]}
            except subprocess.TimeoutExpired: row={'status':'EXECUTION_FAILED','reason':'canonical worker exceeded 180 seconds'}
            static_source=ROOT.parents[1]/'services'/'analysis'
            sys.path.insert(0,str(ROOT.parents[1]))
            try:
                from services.analysis.schemas import PatchCandidate
                from services.analysis.verification import verify_candidate_patch
                result=verify_candidate_patch(PatchCandidate(original_source=source.read_text(encoding='utf-8'),optimized_snippet=candidate.read_text(encoding='utf-8'),file_path='function.py',start_line=1,end_line=len(source.read_text(encoding='utf-8').splitlines()),candidate_id=a['attempt_id'],opportunity_id=a['family_id']))
                static='passed' if result.verification_passed else 'failed'
            except Exception as e: static=f'error: {type(e).__name__}: {e}'
            row.update({'attempt_id':a['attempt_id'],'family_id':a['family_id'],'candidate_sha256':sha(candidate),'source_sha256':sha(source),'contract_sha256':contract_hash,'signature_match':signature_ok,'static_validator':static,'isolated_subprocess':True,'worker_timeout_seconds':180,'hypothesis_examples':1500,'seeded_random_cases':500})
    checks.append(row);out.parent.mkdir(exist_ok=True)
    with open(out,'a',encoding='utf-8') as h:h.write(json.dumps(row,ensure_ascii=False,sort_keys=True)+'\n')
print(json.dumps({'python':sys.version,'hypothesis_import':__import__('hypothesis').__version__,'attempts_checked':checks},indent=2))
