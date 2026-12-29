"""Independent audit of Phase 9 canonical benchmark raw records and summaries."""
import hashlib,json,math,random,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parent
raw=[json.loads(x) for x in (ROOT/'results'/'raw_timing_observations_v9.jsonl').read_text(encoding='utf-8').splitlines() if x]
results=[json.loads(x) for x in (ROOT/'results'/'benchmark_results_v9.jsonl').read_text(encoding='utf-8').splitlines() if x]
pre=json.loads((ROOT/'prebenchmark_validation_v9.json').read_text(encoding='utf-8'))
attempt=next(json.loads(x) for x in (ROOT/'candidate_attempt_ledger_v9.jsonl').read_text(encoding='utf-8').splitlines() if json.loads(x)['attempt_id']==pre['selected_attempt_id'])
source=ROOT/'families'/'list_to_set'/f"{pre['family_id']}.py";candidate=ROOT/attempt['candidate_path']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
groups={}
for o in raw:groups.setdefault(o['experiment_id'],[]).append(o)
checks=[];audit=[]
for row in results:
    obs=groups.get(row['experiment_id'],[]);measured=[o for o in obs if o['phase']=='measured'];warm=[o for o in obs if o['phase']=='warmup']
    checks.append((len(obs)==46,'raw_record_count_'+row['experiment_id']))
    checks.append((len(measured)==40 and len(warm)==6,'warmup_and_measured_count_'+row['experiment_id']))
    pairs={}
    for o in measured:pairs.setdefault(o['pair'],{})[o['implementation']]=o
    checks.append((len(pairs)==20 and all(set(p)=={'original','candidate'} for p in pairs.values()),'paired_integrity_'+row['experiment_id']))
    checks.append((sum(p['original']['order']==0 for p in pairs.values())==10 and sum(p['candidate']['order']==0 for p in pairs.values())==10,'balanced_order_'+row['experiment_id']))
    checks.append((all(p['original']['batch_calls']==p['candidate']['batch_calls'] for p in pairs.values()),'matched_batch_calls_'+row['experiment_id']))
    ratios=[pairs[i]['original']['elapsed_ns']/pairs[i]['candidate']['elapsed_ns'] for i in sorted(pairs)]
    median_ratio=statistics.median(ratios)
    rng=random.Random(row['bootstrap_seed']);draws=sorted(statistics.median(rng.choices(ratios,k=len(ratios))) for _ in range(10000))
    lo=draws[250];hi=draws[9749]
    per={name:[pairs[i][name]['elapsed_ns']/pairs[i][name]['batch_calls']/1e6 for i in sorted(pairs)] for name in ('original','candidate')}
    med={name:statistics.median(vals) for name,vals in per.items()}
    iqr={name:statistics.quantiles(vals,n=4,method='inclusive')[2]-statistics.quantiles(vals,n=4,method='inclusive')[0] for name,vals in per.items()}
    min_batch=min(o['elapsed_ns']/1e6 for o in measured)
    max_rel=max(iqr[n]/med[n] for n in med)
    close=lambda a,b: math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-15)
    for field,value in [('median_paired_speedup',median_ratio),('confidence_interval_lower',lo),('confidence_interval_upper',hi),('original_median_runtime_ms',med['original']),('candidate_median_runtime_ms',med['candidate']),('original_iqr_ms',iqr['original']),('candidate_iqr_ms',iqr['candidate']),('speedup',med['original']/med['candidate']),('runtime_improvement_pct',(med['original']-med['candidate'])/med['original']*100)]:checks.append((close(row[field],value),field+'_reproduced_'+row['experiment_id']))
    checks.append((close(row['min_measured_batch_ms'],min_batch) and close(row['max_relative_iqr'],max_rel),'reliability_values_'+row['experiment_id']))
    reliability=min_batch>=5 and max_rel<=.30
    checks.append((row['reliability_pass']==reliability,'reliability_gate_'+row['experiment_id']))
    expected='IMPROVED' if lo>1.05 else ('REGRESSED' if hi<.95 else 'UNCERTAIN') if reliability else 'UNCERTAIN'
    checks.append((row['outcome']==expected and row['benchmark_status']==('INCONCLUSIVE' if not reliability or expected=='UNCERTAIN' else expected),'outcome_'+row['experiment_id']))
    audit.append({'experiment_id':row['experiment_id'],'raw_records':len(obs),'warmup_pairs':len(warm)//2,'measured_pairs':len(pairs),'median_paired_speedup_recomputed':median_ratio,'ci95_recomputed':[lo,hi],'min_measured_batch_ms_recomputed':min_batch,'max_relative_iqr_recomputed':max_rel,'reliability_pass':reliability,'outcome':expected})
checks.extend([(sha(candidate)==pre['candidate_sha256'],'candidate_hash_current'),(sha(source)==pre['source_sha256'],'source_hash_current'),(attempt['candidate_sha256']==pre['candidate_sha256'],'attempt_candidate_hash'),(len({(r['family_id'],r['candidate_sha256']) for r in results})==1,'one_candidate_identity')])
report={'experiment_count':len(results),'raw_record_count':len(raw),'checks_passed':sum(ok for ok,_ in checks),'checks_failed':[name for ok,name in checks if not ok],'experiments':audit,'overall_pass':all(ok for ok,_ in checks)}
(ROOT/'results'/'benchmark_validation_v9.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
