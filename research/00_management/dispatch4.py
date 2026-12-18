"""Frozen 16-cell pilot. No implicit provider, retry or redispatch."""
import sys
from pathlib import Path
M=Path(__file__).resolve().parent
sys.path.insert(0,str(M.parent/'02_oracle'))
from pilot4 import *
from audit4 import prepare
from ledger4 import export
from stages4 import preparation
import fcntl

def pins():
    return {p.name:sha(p.read_bytes()) for p in [Path(__file__),M/'attempt_ledger.py',M/'cost_record.json',
            *(HERE/n for n in ['audit4.py','ledger4.py','stages4.py','provider4.py','pilot4.py','oracle.py'])]}

def guarded(payload):
    try:
        return provider4.request(payload)
    except Exception as err:
        raise ConnectionError(type(err).__name__) from err

from ledger4 import human, attempts, reviewed, agent0
from urllib.parse import urlsplit
import os
import uuid
import provider4


def release(review,jobs):
    lock=sha((P/'lock.json').read_bytes())
    check(review['pins']==pins() and review['cost']==preparation()['record']['cost'],'release drift')
    check(review['endpoint']=='https://api.deepseek.com','endpoint mismatch')
    check(review['lock']==lock and review['approved'] is True and review['reviewer'],'missing release')
    check(all(review[k] is True for k in ['no_leak','network','provider_audit','blind_rubric','tools','resources']), 'review')
    check(set(review['cost'])=={j['id'] for j in jobs},'manual coverage')
    if None in human(review['cost']).values():
        check(review['unknown_no_amortization'] is True,'unknown human cost')
    check(sha(Path(provider4.__file__).read_bytes())==review['provider_sha'],'provider drift')
    endpoint=os.environ.get('ORACLE_API_BASE','')
    parts=urlsplit(endpoint)
    check(endpoint==review['endpoint'] and parts.hostname and parts.scheme=='https' and
          not (parts.username or parts.password or parts.query or parts.fragment),'endpoint')
    check(not any(os.environ.get(k) for k in os.environ if k.lower() in
                  ('http_proxy','https_proxy','all_proxy')),'model transport proxy')
    check(os.environ.get('ORACLE_API_KEY') and review['endpoint_evidence'],'missing transport review')
    return sha(json.dumps([lock,endpoint,review['provider_sha'],'bridge',False],sort_keys=True).encode())


def retry_reason(history):
    agent0(history)
    previous=history[-1]
    if previous['success'] is None:
        return 'infra'
    check(previous['pr']=='direct' and not any(x['reason']=='direct_adoption' for x in history),'invalid retry')
    return 'direct_adoption'


def formal(dest,review,retry=None,resume=False):
    jobs=verify()
    cfg=read(P/'formal.json')
    config_hash=release(review,jobs)
    parent=None
    reason='original'
    if dest.exists():
        check({p.parent for p in (dest/'attempts').glob('*/start.json')}==set(attempts(dest)),'incomplete physical attempt')
    if resume:
        check(not retry and read(dest/'release.json')==review,'resume drift')
        done=[read(f/'record.json') for f in attempts(dest)]
        check(all(x['config_hash']==config_hash for x in done),'resume config')
        jobs=[j for j in jobs if j['run_id'] not in {x['run_id'] for x in done}]
    elif retry:
        check(read(dest/'release.json')==review,'release drift')
        jobs=[j for j in jobs if j['run_id']==retry]
        check(len(jobs)==1,'job')
        history=[reviewed(dest,f)[0] for f in attempts(dest) if read(f/'record.json')['run_id']==retry]
        check(history and all(x['config_hash']==config_hash for x in history),'no matching parent')
        reason=retry_reason(history)
        parent=history[-1]['attempt']
    else:
        dest.mkdir(parents=True)
        save(dest/'release.json',review)
    for job in jobs:
        oid,a=job['id'],job['arm']
        c=read(P/(oid+'.json'))
        judge=dest/(oid+'.judge.json')
        if not judge.exists():
            with clone(c,'bridge') as (cid,state):
                target,cmd,out=reference(cid,c)
                save(judge,dict(state=state,target=target,command=cmd,output=out))
        t=time.monotonic()
        with clone(c,'bridge') as (cid,s):
            check(read(judge)['state']==s,'unequal start')
            prep=time.monotonic()-t
            uid=uuid.uuid4().hex
            folder=dest/'attempts'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'-'+uid)
            folder.mkdir(parents=True)
            meta=dict(**job,attempt=uid,state=s,prep_s=prep,network='bridge',guard=False,
                      reason=reason,parent=parent,config_hash=config_hash,endpoint=review['endpoint'])
            save(folder/'start.json',meta)
            result=trial(cid,c,a,cfg,guarded,folder/'events.json')
            save(folder/'record.json',dict(**meta,**result))
            prepare(dest)
            if result['status']=='infra':
                break



def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['check','formal','export'])
    ap.add_argument('--name')
    ap.add_argument('--release',type=Path,default=M/'release.json')
    ap.add_argument('--retry')
    ap.add_argument('--resume',action='store_true')
    ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    jobs=verify()
    if args.mode=='check':
        print(len(jobs),sha((P/'lock.json').read_bytes()),preparation()['once'])
        return
    check(args.name and re.fullmatch('[a-zA-Z0-9_-]+',args.name),'name')
    dest=M/'runs'/args.name
    with (M/'.oracle.lock').open('a') as mutex:
        fcntl.flock(mutex,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.mode=='formal':
            formal(dest,read(args.release),args.retry,args.resume)
        else:
            check(args.out and read(dest/'release.json')['pins']==pins(),'export drift')
            check({p.parent for p in (dest/'attempts').glob('*/start.json')}==set(attempts(dest)),'incomplete physical attempt')
            export(dest,args.out)
            s=read(args.out/'summary.json')
            print('missing:',s['missing_jobs'],'pending:',s['pending'])

if __name__=='__main__':
    main()
