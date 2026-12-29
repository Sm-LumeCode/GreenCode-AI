"""Complete Phase 9 orchestration using only canonical benchmark worker/analyse."""
import json,random,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent; sys.path.insert(0,str(ROOT.parent/'scripts'))
import run_benchmarks as bench
pre=json.loads((ROOT/'prebenchmark_validation_v9.json').read_text(encoding='utf-8'))
if pre.get('status')!='PASSED' or not pre.get('duplicate_attempts_counted_as_one_candidate'): raise SystemExit('prebenchmark validation missing')
attempt_id=pre['selected_attempt_id']; fid=pre['family_id']; sizes=[12,120,1200]
orig=ROOT/'families'/'list_to_set'/f'{fid}.py'
candidate=None
for line in (ROOT/'candidate_attempt_ledger_v9.jsonl').read_text(encoding='utf-8').splitlines():
    a=json.loads(line)
    if a['attempt_id']==attempt_id: candidate=ROOT/a['candidate_path'];break
if candidate is None: raise SystemExit('selected candidate absent')
raw_path=ROOT/'results'/'raw_timing_observations_v9.jsonl'; result_path=ROOT/'results'/'benchmark_results_v9.jsonl'
raw=[json.loads(x) for x in raw_path.read_text(encoding='utf-8').splitlines() if x]
existing={x['experiment_id'] for x in raw}

def summary_for(experiment_id, wi, runno, observations):
    seed=914000+wi+runno
    measured=[o for o in observations if o['phase']=='measured']
    pairs={}
    for o in measured: pairs.setdefault(o['pair'],{})[o['implementation']]=o
    if len(pairs)!=20 or any(set(p)!= {'original','candidate'} for p in pairs.values()): raise RuntimeError('incomplete paired observations')
    if sum(p['original']['order']==0 for p in pairs.values())!=10: raise RuntimeError('unbalanced order')
    summary=bench.analyse(observations,seed)
    min_ms=min(o['elapsed_ns']/1e6 for o in measured)
    rel=max(summary[k+'_iqr_ms']/summary[k+'_median_runtime_ms'] for k in ('original','candidate'))
    reliable=min_ms>=5.0 and rel<=.30
    row={'experiment_id':experiment_id,'family_id':fid,'attempt_id':attempt_id,'workload_index':wi,'input_size':sizes[wi], 'workload_description':f'predeclared deterministic workload size n={sizes[wi]}', 'candidate_sha256':pre['candidate_sha256'],'original_sha256':pre['source_sha256'],'measured_repetitions':20,'warmup_count':3,'timing_seed':seed,'bootstrap_seed':seed,'min_measured_batch_ms':min_ms,'max_relative_iqr':rel,'reliability_pass':reliable,'run_index':runno,**summary}
    row['outcome']=summary['benchmark_status'] if reliable and summary['benchmark_status'] in ('IMPROVED','REGRESSED') else 'UNCERTAIN'
    row['outcome_reason']='reliable canonical interval decision' if reliable else ('minimum measured batch < 5 ms' if min_ms<5 else 'relative IQR > 0.30')
    return row

def run_canonical(wi,runno):
    seed=914000+wi+runno; exp=f'{fid}-{attempt_id}-w{wi}-r{runno}'
    job={'function_id':fid,'workload':wi,'input_seed':seed,'original':str(orig),'candidate':str(candidate)}
    payload={'scripts':str(ROOT.parent/'scripts'),'sizes':sizes,'job':job}
    input_path=ROOT/f'_benchmark_job_{wi}_{runno}.json';input_path.write_text(json.dumps(payload),encoding='utf-8')
    p=subprocess.run([sys.executable,'-B',str(ROOT/'_benchmark_child.py'),str(input_path)],capture_output=True,text=True,timeout=bench.CONFIG['timeout_s'],cwd=ROOT)
    if p.returncode: raise RuntimeError(p.stderr[-1500:])
    obs=json.loads(p.stdout); exp_rows=[]
    for o in obs:
        row={'experiment_id':exp,'family_id':fid,'attempt_id':attempt_id,'workload_index':wi,'workload_seed':914000+wi,'timing_seed':seed,'bootstrap_seed':seed,'run_index':runno,**o}
        exp_rows.append(row)
    with open(raw_path,'a',encoding='utf-8') as h:
        for row in exp_rows:h.write(json.dumps(row,sort_keys=True)+'\n')
    return exp,obs

results=[]
for wi in range(3):
    exp0=f'{fid}-{attempt_id}-w{wi}-r0'
    if exp0 in existing:
        obs=[{k:v for k,v in x.items() if k in {'phase','pair','implementation','order','batch_calls','elapsed_ns'}} for x in raw if x['experiment_id']==exp0]
        # The raw record must contain the full original canonical worker output.
    else: exp0,obs=run_canonical(wi,0)
    r=summary_for(exp0,wi,0,obs);results.append(r)
    if not r['reliability_pass']:
        exp1,obs1=run_canonical(wi,1);r1=summary_for(exp1,wi,1,obs1);results.append(r1)
        if r1['reliability_pass']:
            results[-1]['adjudicated_for_direction']=True
        else: results[-1]['adjudicated_for_direction']=False

if result_path.exists(): raise SystemExit('benchmark result ledger already exists; refusing overwrite')
with open(result_path,'w',encoding='utf-8') as h:
    for r in results:h.write(json.dumps(r,sort_keys=True)+'\n')
print(json.dumps({'results':results,'raw_records':sum(1 for _ in raw_path.open(encoding='utf-8'))},indent=2))
