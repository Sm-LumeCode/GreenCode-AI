import csv,datetime,hashlib,json,platform,subprocess,sys
from pathlib import Path
base=Path(__file__).resolve().parent; repo=base.parents[1]
correct=list(csv.DictReader((base/'correctness_results_v8.csv').open(encoding='utf8')))
manifest=list(csv.DictReader((base/'candidates_manifest_v8.csv').open(encoding='utf8')))
checks={(r['function_id'],r['candidate_source'],r['candidate_id']):r for r in correct}
rows=[]; raw=[]; failed=[]; seed0=20261228
collector=repo/'GreenCode_AI_Dataset'/'scripts'/'run_benchmarks.py'
collector_sha=hashlib.sha256(collector.read_bytes()).hexdigest()
driver_sha=hashlib.sha256((base/'benchmark_worker_v8.py').read_bytes()).hexdigest()
environment={'Python_version':platform.python_version(),'operating_system':platform.platform(),'CPU_information':platform.processor() or platform.machine(),'collector_sha256':collector_sha,'phase8_worker_sha256':driver_sha,'interval_method':'paired_ratio_median_percentile_bootstrap','bootstrap_resamples':10000,'confidence_level':0.95,'improved_above':1.05,'regressed_below':0.95,'max_relative_iqr':0.30,'minimum_measured_batch_ms':5.0}
for c in correct:
 if c['correctness_status']!='CORRECTNESS_PASSED': continue
 fid=c['function_id']; category={'LTS':'list_to_set','NL':'nested_loops','LI':'loop_invariant','RL':'repeated_lookup'}[fid.split('_')[0]]
 orig=str((base/'original_functions'/category/('function_'+fid[-3:]+'.py')).resolve()); cand=str((base/c['candidate_code_path']).resolve())
 # Three workload observations stay grouped under this function family.
 from sys import path
 path.insert(0,str(base)); import specs_phase8
 for wi,(size,description) in enumerate(specs_phase8.SPECS[fid]['workloads']):
  exp=f'{fid}-{c["candidate_source"]}-{c["candidate_id"]}-w{wi}'; seed=seed0+wi
  job=dict(function_id=fid,workload=wi,input_seed=seed,original=orig,candidate=cand)
  try:
   done=subprocess.run([sys.executable,'-B',str(base/'benchmark_worker_v8.py'),json.dumps(job)],capture_output=True,text=True,timeout=360,cwd=str(base))
   if done.returncode: raise RuntimeError(done.stderr[-1200:])
   result=json.loads(done.stdout); observations=result['observations']; summary=result['summary']
   stamped=datetime.datetime.now(datetime.timezone.utc).isoformat()
   candidate_sha=hashlib.sha256(Path(cand).read_bytes()).hexdigest()
   for ob in observations: raw.append(dict(experiment_id=exp,function_id=fid,candidate_source=c['candidate_source'],candidate_id=c['candidate_id'],candidate_code_path=c['candidate_code_path'],original_code_path=str(Path(orig).relative_to(repo)),candidate_sha256=candidate_sha,workload_index=wi,workload_size=size,workload_description=description,seed=seed,timestamp_utc=stamped,**environment,**ob))
   rows.append(dict(experiment_id=exp,function_id=fid,independent_family_id=fid,category=category,candidate_source=c['candidate_source'],candidate_id=c['candidate_id'],transformation=next(x['transformation'] for x in manifest if x['function_id']==fid and x['candidate_source']==c['candidate_source']),correctness_status=c['correctness_status'],original_code_path=str(Path(orig).relative_to(repo)),candidate_code_path=c['candidate_code_path'],candidate_sha256=candidate_sha,input_size=size,workload_description=description,warmup_count=3,measured_repetitions=20,batch_calls=observations[0]['batch_calls'],random_seed=seed,experiment_timestamp=stamped,**environment,**summary))
  except Exception as e:
   failed.append(dict(experiment_id=exp,function_id=fid,candidate_source=c['candidate_source'],candidate_id=c['candidate_id'],workload_index=wi,status='EXECUTION_FAILED',detail=f'{type(e).__name__}: {e}'[:1000]))
(base/'results'/'raw_timing_observations_v8.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in raw),encoding='utf8')
(base/'results'/'benchmark_results_v8.csv').write_text('',encoding='utf8')
if rows:
 with (base/'results'/'benchmark_results_v8.csv').open('w',newline='',encoding='utf8') as f:
  fields=list(dict.fromkeys(k for r in rows for k in r));w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
with (base/'results'/'benchmark_execution_failures_v8.csv').open('w',newline='',encoding='utf8') as f:
 fields=['experiment_id','function_id','candidate_source','candidate_id','workload_index','status','detail'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(failed)
print('timed observations',len(rows),'execution failures',len(failed),'raw records',len(raw),'statuses',dict((s,sum(r['benchmark_status']==s for r in rows)) for s in sorted({r['benchmark_status'] for r in rows})))
