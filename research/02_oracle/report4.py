"""Blind evidence review required even when returned JSON matches."""
from pilot4 import *


def report(d):
    engineering=not (d/'release.json').exists()
    rows=[]
    for job in verify():
        oid,a=job['id'],job['arm']
        c=read(P/(oid+'.json'))
        x=read(d/(oid+a+'.json'))
        cfg=read(P/'formal.json')
        check(x['initial']==messages(c,a,cfg) and x['arm']==a,'message drift')
        check(x['state']==read(d/(oid+'A.json'))['state'],'state drift')
        if engineering:
            check(x['network']=='none' and x['mode']=='engineering','mixed')
            print(oid,a,len(x['expected']),x['equal'],sha(x['state'].encode())[:12])
            check(x['equal'] or a=='C','reference mismatch')
            continue
        check(x['network']=='bridge' and x['lock']==sha((P/'lock.json').read_bytes()),'protocol')
        events=read(d/(oid+a+'.events.json'))
        target=read(d/(oid+'.judge.json'))['target']
        try:
            answer=json.loads(events[-1]['message']['content'])
            hit=(sorted(answer)==target if isinstance(target,list) and isinstance(answer,list) else answer==target)
        except (TypeError,ValueError,KeyError):
            hit=False
        review=read(d/(oid+a+'.audit.json'))
        check(review['events_sha']==sha((d/(oid+a+'.events.json')).read_bytes()),'audit mismatch')
        indices=review['adapt_attempts']
        check(set(indices)<=set(range(1,len(events)+1)),'attempt index')
        costs=measure([e for e in events if e['attempt'] in indices])['total']
        rows.append(dict(id=oid,arm=a,complete=hit and review['verified_execution'] is True and
            x['status']=='submitted',script_used=review['script_used'],search=review['external_search'],
            pr=review['pr_use'],fallback=review['fallback'],adaptation=costs,
            elapsed_s=x['elapsed_s'],**measure(events)))
    if not engineering:
        pairs=[]
        for oid in sorted({x['id'] for x in rows}):
            arms={x['arm']:x for x in rows if x['id']==oid}
            for b,a in ('BA','CB','DC','DB','DA'):
                x,y=arms[b],arms[a]
                if not (x['complete'] and y['complete']):
                    continue
                delta={k:x['total'][k]-y['total'][k] if None not in (x['total'][k],y['total'][k]) else None
                       for k in ['tokens','attempts','responses']}
                pairs.append(dict(id=oid,pair=b+'-'+a,elapsed_s=x['elapsed_s']-y['elapsed_s'],**delta))
        save(d/'analysis.json',dict(rows=rows,pairs=pairs,manual=read(d/'release.json')['cost']))

if __name__=='__main__':
    report(Path(sys.argv[1]))
