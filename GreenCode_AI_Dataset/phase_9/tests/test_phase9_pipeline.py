import ast, json, sys, unittest, importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from family_specs_v9 import FAMILIES, build

class Phase9PilotTests(unittest.TestCase):
    def load_original(self,fid):
        f=FAMILIES[fid]; p=ROOT/'families'/f['category']/f'{fid}.py'; spec=importlib.util.spec_from_file_location(fid,p); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return getattr(m,f['name'])
    def test_four_unique_family_ids_and_signatures(self):
        self.assertEqual(set(FAMILIES),{'P9_LTS_001','P9_NL_001','P9_LI_001','P9_RL_001'})
        for fid,f in FAMILIES.items():
            fn=[x for x in ast.parse(f['source']).body if isinstance(x,ast.FunctionDef)]
            self.assertEqual(len(fn),1); self.assertEqual(fn[0].name,f['name'])
    def test_workloads_are_nonempty_and_repeatable(self):
        for fid,f in FAMILIES.items():
            self.assertEqual(len(f['workloads']),3)
            for n in f['workloads']:
                self.assertEqual(build(fid,n,__import__('random').Random(123)),build(fid,n,__import__('random').Random(123)))
    def test_original_contract_edges(self):
        lts=self.load_original('P9_LTS_001'); a={'slot':'x','n':1}; self.assertEqual(lts([a,a],['x']),[a,a]); self.assertIs(lts([a],['x'])[0],a)
        with self.assertRaises(KeyError): lts([{}],[])
        nl=self.load_original('P9_NL_001'); t={'route_key':'r'}; w={'route_key':'r'}; self.assertEqual(nl([t],[w,w]),[(t,w),(t,w)])
        li=self.load_original('P9_LI_001'); self.assertEqual(li(['A','A'],['day','night']),['Aday / night','Aday / night']); self.assertEqual(li([],['x']),[])
        rl=self.load_original('P9_RL_001'); self.assertEqual(rl([{'archive_code':'x'},{'archive_code':'z'}],{'x':'p'}),['p',None])
        with self.assertRaises(KeyError): rl([{}],{})
    def test_generation_ledger_has_terminal_attempts(self):
        ledger=ROOT/'candidate_attempt_ledger_v9.jsonl'
        if not ledger.exists(): self.skipTest('pilot not run')
        rows=[json.loads(x) for x in ledger.read_text().splitlines() if x.strip()]
        self.assertTrue(rows)
        self.assertTrue(all(r.get('attempt_id') and r.get('status') and r.get('family_id') for r in rows))
        self.assertEqual(len({r['attempt_id'] for r in rows}),len(rows))

if __name__=='__main__': unittest.main()
