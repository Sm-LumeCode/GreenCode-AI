import json,random,sys
from pathlib import Path
p=json.loads(Path(sys.argv[1]).read_text());sys.path.insert(0,p['scripts']);sys.path.insert(0,str(Path(__file__).parent))
import run_benchmarks as b
from family_specs_v9 import build
fid=p['job']['function_id'];sizes=p['sizes']
b.SPECS[fid]={'workloads':[(n,f'n={n}') for n in sizes], 'build':lambda n,rng:build(fid,n,rng)}
print(json.dumps(b.worker(p['job'])))
