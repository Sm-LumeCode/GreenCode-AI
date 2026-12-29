import hashlib,json,platform,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT.parent/'scripts'))
import run_benchmarks as b
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
context={'python_version':platform.python_version(),'operating_system':platform.platform(),'cpu_information':b.cpu_information(),'canonical_benchmark_script_sha256':sha(ROOT.parent/'scripts'/'run_benchmarks.py'),'canonical_common_script_sha256':sha(ROOT.parent/'scripts'/'common.py'),'canonical_worker_protocol':b.CONFIG,'family_id':'P9_LTS_001','candidate_sha256':'2750a9b95f17d43a4c4f050f8aa79ccdb8d39081c6211285f85c530f9a16b061','workloads':[{'index':0,'n':12,'request_slot_cardinality':1,'approved_slot_count':1},{'index':1,'n':120,'request_slot_cardinality':15,'approved_slot_count':10},{'index':2,'n':1200,'request_slot_cardinality':150,'approved_slot_count':100}], 'energy_status':'unavailable_not_used'}
(ROOT/'results'/'benchmark_context_v9.json').write_text(json.dumps(context,indent=2),encoding='utf-8')
print(json.dumps(context,indent=2))
