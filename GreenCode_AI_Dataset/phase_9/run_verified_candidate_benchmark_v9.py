"""Preflight and invoke canonical Phase 9 benchmarking for one verified candidate."""
import hashlib,json
from pathlib import Path
from phase9_runner import HERE,FAMILIES,benchmark_candidate

sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ledger=[json.loads(x) for x in (HERE/'candidate_attempt_ledger_v9.jsonl').read_text(encoding='utf-8').splitlines() if x]
invalid={json.loads(x)['attempt_id'] for x in (HERE/'invalidations_v9.jsonl').read_text(encoding='utf-8').splitlines() if x}
verified=[json.loads(x) for x in (HERE/'verification_environment_results_v9_rerun.jsonl').read_text(encoding='utf-8').splitlines() if x]
eligible=[]; reasons=[]
for a in ledger:
    if a.get('status')!='GENERATED' or a['attempt_id'] in invalid: continue
    f=FAMILIES[a['family_id']]; source=HERE/'families'/f['category']/f"{a['family_id']}.py"; candidate=HERE/a['candidate_path']
    v=next((x for x in verified if x['attempt_id']==a['attempt_id']),None)
    checks={
      'source_hash_matches_attempt':sha(source)==a['original_source_sha256'],
      'contract_hash_matches_attempt':hashlib.sha256(f['contract'].encode()).hexdigest()==a['contract_sha256'],
      'candidate_hash_matches_attempt':sha(candidate)==a['candidate_sha256'],
      'correctness_passed':bool(v and v.get('status')=='CORRECTNESS_PASSED'),
      'verification_candidate_hash_matches':bool(v and v.get('candidate_sha256')==sha(candidate)),
      'verification_source_hash_matches':bool(v and v.get('source_sha256')==sha(source)),
      'verification_contract_hash_matches':bool(v and v.get('contract_sha256')==a['contract_sha256']),
      'attempt_not_invalidated':a['attempt_id'] not in invalid,
    }
    if all(checks.values()): eligible.append((a,v,checks))
    else: reasons.append({'attempt_id':a['attempt_id'],'checks':checks})
if not eligible: raise SystemExit(json.dumps({'status':'STOPPED_PRECHECK','reasons':reasons},indent=2))
identity={(x[0]['family_id'],x[0]['candidate_sha256']) for x in eligible}
if len(identity)!=1: raise SystemExit('STOPPED: eligible attempts do not resolve to exactly one family/candidate byte identity')
if (HERE/'results'/'benchmark_results_v9.jsonl').exists() and (HERE/'results'/'benchmark_results_v9.jsonl').stat().st_size: raise SystemExit('STOPPED: benchmark results already exist; refusing to overwrite')
if (HERE/'results'/'raw_timing_observations_v9.jsonl').exists() and (HERE/'results'/'raw_timing_observations_v9.jsonl').stat().st_size: raise SystemExit('STOPPED: raw timings already exist; refusing to overwrite')
a,v,checks=eligible[0]
pre={'status':'PASSED','family_id':a['family_id'],'selected_attempt_id':a['attempt_id'],'duplicate_attempt_ids_collapsed':[x[0]['attempt_id'] for x in eligible], 'candidate_sha256':a['candidate_sha256'],'source_sha256':a['original_source_sha256'],'contract_sha256':a['contract_sha256'],'checks':checks,'duplicate_attempts_counted_as_one_candidate':True}
(HERE/'prebenchmark_validation_v9.json').write_text(json.dumps(pre,indent=2),encoding='utf-8')
results=benchmark_candidate(a,{'eligible_for_benchmark':True,'candidate_sha256_at_verification':v['candidate_sha256'],'source_sha256_at_verification':v['source_sha256']})
print(json.dumps({'prebenchmark':pre,'results':results},indent=2))
