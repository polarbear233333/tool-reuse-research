"""Local default; real mode needs an explicitly reviewed provider and ledger."""
from pilot4 import *
import importlib


def formal(dest,review,provider):
    jobs=verify()
    cfg=read(P/'formal.json')
    lock=sha((P/'lock.json').read_bytes())
    check(review['lock']==lock and review['approved'] is True and review['reviewer'],'missing release')
    check(all(review[k] is True for k in ['no_leak','network','provider_audit','blind_rubric','tools','resources']), 'review')
    for oid in {j['id'] for j in jobs}:
        for k in ['prepare_s','adapt_s','review_s']:
            check(review['cost'][oid][k]>=0,'manual ledger')
    dest.mkdir(parents=True)
    save(dest/'release.json',review)
    model=importlib.import_module(provider)
    check(sha(Path(model.__file__).read_bytes())==review['provider_sha'],'provider drift')
    for oid in dict.fromkeys(j['id'] for j in jobs):
        c=read(P/(oid+'.json'))
        with clone(c,'bridge') as (cid,state):
            target,_,_=reference(cid,c)
        save(dest/(oid+'.judge.json'),dict(state=state,target=target))
        for a in c['order']:
            t=time.monotonic()
            with clone(c,'bridge') as (cid,s):
                check(state==s,'unequal start')
                prep=time.monotonic()-t
                log=dest/(oid+a+'.events.json')
                result=trial(cid,c,a,cfg,model.request,log)
                save(dest/(oid+a+'.json'),dict(**result,state=s,prep_s=prep,network='bridge',
                    run_id='local4-'+oid+'-'+a,arm=a,task_id=c['task_id'],lock=lock))
                if result['status']=='infra':
                    raise RuntimeError('preserve attempt, infrastructure review')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['check','smoke','formal'])
    ap.add_argument('--name')
    ap.add_argument('--release',type=Path)
    ap.add_argument('--provider')
    args=ap.parse_args()
    if args.mode=='check':
        print(len(verify()),sha((P/'lock.json').read_bytes()))
    else:
        check(args.name and re.fullmatch('[a-zA-Z0-9_-]+',args.name),'new run name')
        dest=HERE/'runs'/args.name
        if args.mode=='smoke':
            smoke(dest)
        else:
            check(args.release and args.provider,'signed-off release and provider required')
            formal(dest,read(args.release),args.provider)
