"""Offline adversarial evidence and accounting checks. All usage synthetic."""
from pilot4 import *
from ledger4 import *
from audit4 import prepare
from stages4 import draft, summarize
import tempfile
import unittest


class Accounting(unittest.TestCase):
    def test_negative_controls(self):
        for file in sorted((HERE/'runs/frozen_bridge').glob('B09-??[AD].json')):
            x=read(file)
            ref=x['expected']
            z={k:x[k] for k in ('command','rc','output')}
            self.assertTrue(validate(ref,json.dumps(ref),[z]),file)
            self.assertFalse(validate(ref,json.dumps(ref),[dict(z,command='echo fake')]))
            self.assertFalse(validate(ref,json.dumps(ref),[dict(z,output=json.dumps(ref),command='echo forged')]))
            self.assertFalse(validate(ref,json.dumps({**ref,'extra':'ok'}),[z]))
            self.assertFalse(validate(ref,json.dumps(dict(list(ref.items())[1:])),[z]))
            if 'skipped' in ref.values():
                self.assertFalse(validate(ref,json.dumps({k:'ok' for k in ref}),[z]))
            if 'serialized' not in ref:
                self.assertFalse(validate(ref,json.dumps(ref),[z,z]))
                self.assertFalse(validate(ref,json.dumps(ref),[dict(z,output=json.dumps(ref))]))

    def test_human(self):
        c=read(HERE/'release.example.json')['cost']
        self.assertIsNone(human(c)['adapt_s'])
        for x in c.values():
            x['adapt_s']=11
        self.assertEqual(human(c)['adapt_s'],33)

    def test_mixed(self):
        tags=[[s] for s in STAGES]+[['recover','adapt_code','execute'],['transport']]
        p=[dict(attempt=i,stages=tag,note='demo') for i,tag in enumerate(tags,1)]
        e=[dict(attempt=i,message={},seconds=2,api_s=1,tools=[],usage=dict(prompt_tokens=4,completion_tokens=3))
           for i in range(1,11)]
        del e[-1]['message'],e[-1]['usage']
        _,s=allocation(e,p)
        self.assertEqual(sum(v['attempts'] for v in s.values()),10)
        self.assertEqual(sum(v['responses'] for v in s.values()),9)
        self.assertEqual(s['mixed']['tokens'],7)
        self.assertIsNone(s['transport']['tokens'])
        self.assertEqual(sum(v['seconds'] for v in s.values()),20)
        with self.assertRaises(ValueError):
            allocation(e,p[:-1])

    def test_export(self):
        with tempfile.TemporaryDirectory(dir=HERE/'runs') as td:
            d=Path(td)
            cfg=read(HERE/'release.example.json')
            cfg['lock']=sha((P/'lock.json').read_bytes())
            save(d/'release.json',cfg)
            job=next(x for x in read(P/'jobs.json') if x['id']=='B09-02' and x['arm']=='D')
            x=read(HERE/'runs/frozen_bridge/B09-02D.json')
            save(d/'B09-02.judge.json',dict(state=x['state'],target=x['expected']))
            history=[]
            for i,(reason,pr) in enumerate([('original','direct'),('direct_adoption','direct')]):
                f=d/'attempts'/str(i)
                f.mkdir(parents=True)
                e=[dict(attempt=1,api_s=1,seconds=2,tools=[dict(command=x['command'],output=x['output'],rc=0,
                    tool_s=1,script_changed=False,script_mentioned=True)],message={'content':'{}' if i else json.dumps(x['expected'])},
                    usage=dict(prompt_tokens=80,completion_tokens=20))]
                save(f/'events.json',e)
                save(f/'record.json',dict(**job,network='bridge',guard=False,status='submitted',initial=x['initial'],
                    state=x['state'],prep_s=1,elapsed_s=2,attempt='fixture'+str(i),parent='fixture0' if i else None,
                    config_hash='fixture',reason=reason,total=measure(e)['total']))
                prepare(d)
                a=read(f/'audit.json')
                a.update(reviewer='audit',pr=pr,pr_evidence='fixture',external_search=True,script_used=True,
                    fallback=False,classification='direct',verified_execution=True)
                a['phases'][0].update(stages=['execute'],note='fixture')
                save(f/'audit.json',a)
                save(d/'blind'/(a['code']+'.verdict.json'),dict(code=a['code'],reviewer='blind',
                    verified=True,evidence=[[1,0]],notes='fixture'))
                history.append(reviewed(d,f)[0])
                if not i:
                    self.assertTrue(agent0(history)[1]['pending'])
            with self.assertRaises(ValueError):
                agent0(history+[dict(history[-1],attempt='fixture2',parent='fixture1')])
            rows=export(d,d/'out')
            index=[]
            for r,f in zip(rows,attempts(d)):
                a=draft(f/'events.json')
                a['reviewer']='fixture'
                a['phases'][0].update(stages=['execute','inspect'],note='mixed',invocation='completed',invocation_evidence='tool 0')
                save(f/'phases.json',a)
                index.append(dict(ledger=r,events=str(f/'events.json'),labels=str(f/'phases.json')))
            (d/'index').write_text('\n'.join(map(json.dumps,index)))
            summarize(d/'index',d/'sidecar')
            summary=list(csv.DictReader((d/'sidecar/stages.csv').read_text().splitlines()))
            totals=[int(x['tokens']) for x in summary if x['bucket']=='mixed' and x['arm']=='D']
            self.assertEqual(totals,[100,100,200,100])
            s=read(d/'out/summary.json')['groups'][0]
            self.assertEqual(s['cumulative']['tokens'],200)
            self.assertEqual(s['last_prespecified']['passed'],0)
            self.assertEqual(s['original']['passed'],1)


if __name__=='__main__':
    unittest.main()
