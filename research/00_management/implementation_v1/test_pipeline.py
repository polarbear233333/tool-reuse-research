import unittest,tempfile,json
from pipeline import *
from run import mock,judge,reference
from peer import module,two,trigger
class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.c=load(HERE/'fixtures.json')[1]
    def events(self,s):
        return [json.loads(x) for x in (s.path/'events.jsonl').read_text().splitlines()]
    def test_no_trigger(self):
        for idx,c in enumerate(load(HERE/'fixtures.json')):
            payload=[]
            for a in 'AF':
                s=Session(c,a,self.root/(a+str(idx)),router=lambda v,t:dict(id=None,reason='absent'))
                s.run(mock,lambda cmd:dump(dict(facts=reference(c))),judge(c))
                payload.append([x['payload'] for x in self.events(s) if x['kind']=='request'])
            self.assertEqual(payload[0],payload[1])
            self.assertEqual(payload[0][0]['tools'],[CFG['tool']])
    def test_actual_negative(self):
        c=load(HERE/'fixtures.json')[0]
        s=Session(c,'F',self.root/'s')
        self.assertIsNone(s.selected)
        self.assertEqual(s.history,base_messages(c['goal'],c['visible_inputs']))
    def test_oracle_and_compact(self):
        ds=[Session(self.c,k,self.root/k) for k in 'DE']
        self.assertEqual(ds[0].history,ds[1].history)
        f,z=[json.loads(s.tool('reuse-v1 run mock',None)) for s in ds]
        self.assertEqual(f['facts'],z['facts'])
        self.assertNotIn('steps',z)
        page=ds[1].tool('reuse-v1 evidence '+z['evidence_id'],None)
        self.assertIn('steps',page)
        self.assertNotIn('"steps":',dump(ds[1].history))
        self.assertFalse(json.loads(ds[1].tool('reuse-v1 evidence bad',None))['ok'])
    def test_runtime_scope(self):
        def r(prefix,cat):
            self.assertEqual(set(prefix),{'goal','messages','inputs'})
            return dict(id='mock' if any(x['role']=='tool' for x in prefix['messages']) else None,reason='visible')
        s=Session(self.c,'F',self.root/'f',router=r)
        self.assertIsNone(s.selected)
        s.history.append(dict(role='tool',content='ordinary'))
        s.trigger()
        self.assertEqual(s.selected,'mock')
    def test_switches(self):
        for ver in ['original','revised']:
            for flag in [True,False]:
                s=Session(self.c,'F',self.root/(ver+str(flag)),version=ver,options={'trigger':flag},
                          router=lambda v,c:dict(id='mock',reason='unit'))
                self.assertEqual(bool(s.selected),flag)
                if flag:self.assertEqual('scope' in json.loads(s.tool('reuse-v1 run mock',None)),ver=='revised')
    def test_error_and_fallback(self):
        s=Session(self.c,'E',self.root/'s')
        self.assertFalse(json.loads(s.tool('reuse-v1 run wrong',None))['ok'])
        self.assertEqual(s.tool('native',lambda cmd:'ok'),'ok')
        self.assertEqual((s.failed,s.fallback),(1,1))
        with self.assertRaises(FileExistsError):Session(self.c,'A',s.path)
    def test_partial(self):
        c=load(HERE/'fixtures.json')[2]
        s=Session(c,'E',self.root/'e')
        r=json.loads(s.tool('reuse-v1 run checks',None))
        self.assertFalse(r['ok']);self.assertTrue(r['errors'])
        self.assertEqual(r['facts'][-1],['2','observed'])
    def test_failed_request(self):
        s=Session(self.c,'A',self.root/'a')
        def fail(_):raise TimeoutError('offline test')
        z=s.run(fail,None,judge(self.c))
        self.assertIsNone(z['total']);self.assertEqual(z['error'],'TimeoutError')
        self.assertEqual(self.events(s)[-1]['status'],'failed')
    def test_captured_accounting(self):
        s=Session(self.c,'A',self.root/'a')
        def recorded(p):
            return dict(**mock(p),usage=dict(input=120,cached=64,output=11),id=str(len(p['messages'])))
        z=s.run(recorded,lambda c:dump(dict(facts=reference(self.c))),judge(self.c),simulation=False)
        self.assertEqual((z['total'],z['uncached'],z['fact'],z['post_fact'],z['accepted']),(262,112,1,1,2))
    def test_hidden_judge(self):
        j=module('offline_judge',two/'evidence_interface/judge.py')
        ref=dict(facts={'observed':42},state='v1')
        record=dict(**ref,observed=True,process_ok=True,complete=True)
        self.assertTrue(j.judge(dump(ref['facts']),record,ref)['strict_pass'])
        for field,val in [('state','old'),('complete',False),('process_ok',False),('observed',False)]:
            self.assertFalse(j.judge(dump(ref['facts']),dict(record,**{field:val}),ref)['strict_pass'])
if __name__=='__main__':unittest.main(verbosity=2)
