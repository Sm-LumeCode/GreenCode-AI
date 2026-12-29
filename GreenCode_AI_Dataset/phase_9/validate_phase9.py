import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ledger=[json.loads(x) for x in (ROOT/'candidate_attempt_ledger_v9.jsonl').read_text().splitlines() if x]
families=json.loads((ROOT/'family_definitions_v9.json').read_text())
invalid=[json.loads(x) for x in (ROOT/'invalidations_v9.jsonl').read_text().splitlines() if x] if (ROOT/'invalidations_v9.jsonl').exists() else []
checks=[]
for a in ledger:
    checks.append((bool(a.get('attempt_id') and a.get('status') and a.get('family_id')),f"terminal:{a['attempt_id']}"))
    if a.get('status')=='GENERATED':
        cp=ROOT/a['candidate_path'];checks.append((cp.exists() and sha(cp)==a['candidate_sha256'],f"candidate-hash:{a['attempt_id']}"))
        checks.append((isinstance(a.get('prompt_payload'),dict) and isinstance(a.get('complete_response'),dict),f"prompt-response:{a['attempt_id']}"))
for fid,f in families.items(): checks.append(((ROOT/f['source_path']).exists() and sha(ROOT/f['source_path'])==f['source_sha256'],f"source-hash:{fid}"))
verification=[]
for p in (ROOT/'correctness').glob('*.json'):
    r=json.loads(p.read_text()); a=next(x for x in ledger if x['attempt_id']==r['attempt_id'])
    verification.append(r)
    if r.get('candidate_sha256_at_verification'): checks.append((r['candidate_sha256_at_verification']==a['candidate_sha256'],f"verification-candidate-match:{r['attempt_id']}"))
    checks.append((r.get('status')!='CORRECTNESS_PASSED' or r.get('eligible_for_benchmark'),f"pass-eligibility:{r['attempt_id']}"))
raw=ROOT/'results'/'raw_timing_observations_v9.jsonl'
if raw.exists(): checks.append((True,'raw-evidence-present'))
print(json.dumps({'families':len(families),'attempts':len(ledger),'invalidated':len(invalid),'correctness_records':len(verification),'benchmark_records':sum(1 for x in (ROOT/'results'/'benchmark_results_v9.jsonl').read_text().splitlines()) if (ROOT/'results'/'benchmark_results_v9.jsonl').exists() else 0,'raw_timing_records':sum(1 for x in raw.read_text().splitlines()) if raw.exists() else 0,'checks':checks,'passed':all(x[0] for x in checks)},indent=2))
