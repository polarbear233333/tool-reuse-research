"""Offline: exercise actual dispatch and PR accounting without a model or container."""
import dispatch4 as d
from unittest.mock import patch
from tempfile import TemporaryDirectory

def fake_trial(cid,c,a,cfg,request,log):
    e=[dict(attempt=1,api_s=1,seconds=2,tools=[],message={'content':'{}'},
            usage=dict(prompt_tokens=8,completion_tokens=2))]
    d.save(log,e)
    return dict(status='submitted',initial=d.messages(c,a,cfg),elapsed_s=2,total=d.measure(e)['total'])

@d.contextmanager
def clone(c,network):
    assert network=='bridge'
    yield 'fake','same'

def audit(root):
    for f in d.attempts(root):
        a=d.read(f/'audit.json')
        if a['reviewer']: continue
        a.update(reviewer='test1',pr='direct',pr_evidence='fixture',external_search=True,
                 script_used=False,fallback=False,classification='native',verified_execution=False)
        a['phases'][0].update(stages=['other'],note='fixture')
        d.save(f/'audit.json',a)
        d.save(root/'blind'/(a['code']+'.verdict.json'),dict(code=a['code'],reviewer='test2',
                verified=False,evidence=[],notes='fixture'))

with TemporaryDirectory() as tmp:
    root=d.Path(tmp)/'trial'
    r=d.read(d.M/'release.candidate.json')
    try: d.release(r,d.verify())
    except ValueError as e: assert str(e)=='missing release'
    else: raise AssertionError('unsigned')
    with patch.multiple(d,clone=clone,trial=fake_trial,reference=lambda *a:({'foo':'ok'},'cmd','out'),
                        release=lambda *a:'fixture'):
        d.formal(root,r)
        audit(root)
        rid='local4-B09-01-D'
        d.formal(root,r,rid)
        audit(root)
        try: d.formal(root,r,rid)
        except ValueError as e: assert str(e)=='invalid retry'
        else: raise AssertionError('repeated retry')
        rows=d.export(root,root/'out')
        assert len(rows)==17 and sum(x['tokens'] for x in rows)==170
        assert len(d.read(root/'out/summary.json')['pending'])==15
        print('PASS: unsigned blocked, 16 originals, failed direct adoption rerun once, 170 synthetic tokens')

