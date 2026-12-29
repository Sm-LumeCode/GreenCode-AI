import csv,copy,importlib.util,json,random,sys,traceback
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base))
import specs_phase8
fields=['function_id','candidate_source','candidate_id','candidate_code_path','generation_status','correctness_status','cases_checked','failure_count','failure_details','random_seed','correctness_suite']
manifest=list(csv.DictReader((base/'candidates_manifest_v8.csv').open(encoding='utf8'))); results=[]

def load(path):
 spec=importlib.util.spec_from_file_location('phase8_dynamic',path); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 return getattr(mod,next(n.name for n in __import__('ast').parse(path.read_text(encoding='utf8')).body if isinstance(n,__import__('ast').FunctionDef)))
def observe(fn,args):
 a=copy.deepcopy(args)
 try:return ('return',fn(*a),a)
 except Exception as e:return ('raise',type(e).__name__,str(e),a)
for row in manifest:
 fid=row['function_id']; path=row['candidate_code_path']
 result=dict(function_id=fid,candidate_source=row['candidate_source'],candidate_id=row['candidate_id'],candidate_code_path=path,generation_status=row['generation_status'],correctness_status='',cases_checked=0,failure_count=0,failure_details='',random_seed=20261228,correctness_suite='Phase8 deterministic contract cases + 500 seeded small workload instances + all benchmark workload inputs')
 if row['generation_status']!='generated' or not path:
  result['correctness_status']='NOT_RUN_'+row['generation_status'].upper();results.append(result);continue
 cat={'LTS':'list_to_set','NL':'nested_loops','LI':'loop_invariant','RL':'repeated_lookup'}[fid.split('_')[0]]
 origpath=base/'original_functions'/cat/('function_'+fid[-3:]+'.py'); candpath=base/path
 try:
  original,candidate=load(origpath),load(candpath)
  tests=list(specs_phase8.cases(fid)); rng=random.Random(20261228)
  for _ in range(500):
   size=rng.randint(1,24); tests.append(specs_phase8.build(fid,size,random.Random(rng.randrange(1<<30))))
  for size,_ in specs_phase8.SPECS[fid]['workloads']:
   tests.append(specs_phase8.build(fid,size,random.Random(20261228+size)))
  failures=[]
  for i,args in enumerate(tests):
   a,b=observe(original,args),observe(candidate,args); result['cases_checked']+=1
   if a!=b:
    result['failure_count']+=1
    if len(failures)<10: failures.append({'case':i,'input':repr(args)[:400],'original':repr(a)[:600],'candidate':repr(b)[:600]})
  result['correctness_status']='CORRECTNESS_PASSED' if not result['failure_count'] else 'CORRECTNESS_FAILED'
  result['failure_details']=json.dumps(failures,ensure_ascii=False)
 except Exception as e: result['correctness_status']='EXECUTION_FAILED';result['failure_count']=1;result['failure_details']=f'{type(e).__name__}: {e}'
 results.append(result)
with (base/'correctness_results_v8.csv').open('w',newline='',encoding='utf8') as f:
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(results)
with (base/'rejected_candidates_v8.jsonl').open('w',encoding='utf8') as f:
 for r in results:
  if r['correctness_status'] in ('CORRECTNESS_FAILED','EXECUTION_FAILED'): f.write(json.dumps(r,ensure_ascii=False)+'\n')
print('candidate rows',len(results),'generated',sum(r['generation_status']=='generated' for r in results),'correct',sum(r['correctness_status']=='CORRECTNESS_PASSED' for r in results),'incorrect',sum(r['correctness_status']=='CORRECTNESS_FAILED' for r in results),'execution failures',sum(r['correctness_status']=='EXECUTION_FAILED' for r in results))
