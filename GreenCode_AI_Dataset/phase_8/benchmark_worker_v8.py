import json,sys
from pathlib import Path
base=Path(__file__).resolve().parent
repo=base.parents[1]
sys.path.insert(0,str(repo/'GreenCode_AI_Dataset'/'scripts'))
sys.path.insert(0,str(base))
import run_benchmarks as rb
import specs_phase8
job=json.loads(sys.argv[1]); fid=job['function_id']; rb.SPECS[fid]=specs_phase8.SPECS[fid]
obs=rb.worker(job)
summary=rb.analyse(obs,job['input_seed'])
print(json.dumps({'observations':obs,'summary':summary}))
