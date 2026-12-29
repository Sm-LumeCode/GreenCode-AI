import importlib.util, json, sys
from pathlib import Path
from hypothesis import strategies as st
p=json.loads(Path(sys.argv[1]).read_text()); fid=p['fid']
sys.path.insert(0,str(Path(p['repo'])/'GreenCode_AI_Dataset'/'scripts'))
import verify_candidates as v
f=__import__('family_specs_v9').FAMILIES[fid]
v.EDGES[fid]=f['edges']
if fid=='P9_LTS_001':
    s=st.tuples(st.lists(st.dictionaries(st.sampled_from(['slot','job']),st.one_of(st.text(max_size=8),st.integers(-2,2)),min_size=1,max_size=2),max_size=8),st.lists(st.text(max_size=8),max_size=6))
elif fid=='P9_NL_001':
    s=st.tuples(st.lists(st.dictionaries(st.sampled_from(['route_key','t']),st.text(max_size=4),min_size=1,max_size=2),max_size=6),st.lists(st.dictionaries(st.sampled_from(['route_key','w']),st.text(max_size=4),min_size=1,max_size=2),max_size=6))
elif fid=='P9_LI_001':
    s=st.tuples(st.lists(st.text(max_size=8),max_size=8),st.lists(st.text(max_size=4),max_size=6))
else:
    s=st.tuples(st.lists(st.dictionaries(st.just('archive_code'),st.text(max_size=6),min_size=1,max_size=1),max_size=8),st.dictionaries(st.text(max_size=6),st.text(max_size=6),max_size=8))
v.STRATEGIES[fid]=s;v.SPECS[fid]={'contract':[],'random':lambda rng,fid=fid: __import__('family_specs_v9').build(fid,rng.randint(0,12),rng)}
r=v.worker(fid,p['source'],p['candidate'])
why=bool(r['deterministic_failures'] or r['property_failure'])
print(json.dumps({'status':'CORRECTNESS_FAILED' if why else 'CORRECTNESS_PASSED','deterministic_cases':r['deterministic_cases'],'deterministic_failures':r['deterministic_failures'],'review_only_differences':r['review_only_differences'],'property_result':r['property_result'],'failures':r['failures'],'property_failure':r['property_failure']}))
