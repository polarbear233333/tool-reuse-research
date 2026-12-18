"""Read-only sidecar for the coordinator's event files. No execution or dispatch."""
from ledger4 import *
import argparse


def fingerprint(p):
    return sha(p.read_bytes())


def draft(path):
    events=read(path)
    rows=[]
    for e in events:
        refs=[]
        for i,t in enumerate(e['tools']):
            refs.append(dict(index=i,rc=t.get('rc'),script_changed=t.get('script_changed'),
                script_mentioned=t.get('script_mentioned'),net_bytes=t.get('network_bytes_delta'),
                search=t.get('search_signal'),pr=t.get('pr_signal')))
        rows.append(dict(attempt=e['attempt'],request_id=e.get('request_id'),
            stages=['transport'] if 'message' not in e else [],note='',tools=refs,
            invocation='unknown',invocation_evidence=''))
    return dict(events_sha=fingerprint(path),reviewer='',phases=rows)


def account(path,labels):
    events=read(path)
    check(labels['events_sha']==fingerprint(path) and labels['reviewer'].strip(),'unreviewed or changed')
    rounds,bins=allocation(events,labels['phases'])
    for e,label,row in zip(events,labels['phases'],rounds):
        check(e.get('request_id')==label['request_id'],'request mismatch')
        status=label['invocation']
        check(status in ('none','unknown','started','completed','failed'),'invocation')
        if status not in ('none','unknown'):
            check(label['invocation_evidence'].strip() and e['tools'],'no invocation proof')
        row.update(invocation=status,invocation_evidence=label['invocation_evidence'],
                   failed_tool=e.get('timeout_command') or e.get('failed_command'))
    total=measure(events)['total']
    check(math.isclose(sum(x['seconds'] for x in bins.values()),total['seconds']),'billing')
    return dict(rounds=rounds,stages=bins,total=total,events_sha=fingerprint(path))


def preparation():
    src=AGENT0.parent/'cost_record.json'
    data=read(src)
    costs=data['cost']
    check(set(costs)=={j['id'] for j in read(P/'jobs.json')},'missing preparation')
    for oid,r in costs.items():
        check(fingerprint(P/(oid+'.D.py')).startswith(r['D_sha_prefix']),'wrong D')
        check(r['auto_build_s']==read(P/(oid+'.cost.json'))['auto_build_s'],'build cost drift')
    totals=human(costs)
    check(None not in totals.values() or data['unknown_no_amortization'] is True,'missing labor rule')
    return dict(source_sha=fingerprint(src),once=totals,record=data,
        adaptation_units=len({r['work_ids']['adapt_s'] for r in costs.values()}))


def summarize(index,dest):
    """Each index row links an Agent 0 physical attempt to event and annotation files."""
    raw=[json.loads(l) for l in index.read_text().splitlines() if l.strip()]
    check(raw,'empty index')
    rows=[]
    details={}
    seen=set()
    for source in raw:
        r=source['ledger']
        rows.append(r)
        path=(index.parent/source['events']).resolve()
        check(path not in seen,'reused event path')
        seen.add(path)
        data=account(path,read(index.parent/source['labels']))
        t=data['total']
        check(r['api']==t['attempts'] and r['tokens']==t['tokens'],'ledger mismatch')
        extra=None if r['seconds'] is None else r['seconds']-t['seconds']
        check(extra is None or extra>=-1e-5,'elapsed mismatch')
        data.update(unallocated_s=extra,review_sha=fingerprint(index.parent/source['labels']))
        details[r['attempt']]=data
    _,verified=agent0(rows)
    pairs,stages=aggregate(rows,details)
    dest.mkdir(parents=True)
    save(dest/'preparation.json',preparation())
    save(dest/'rounds.json',details)
    save(dest/'comparisons.json',dict(pairs=pairs,pending=verified['pending']))
    with (dest/'stages.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(stages[0]))
        w.writeheader()
        w.writerows(stages)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['draft','one','summary'])
    parser.add_argument('source',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--labels',type=Path)
    a=parser.parse_args()
    check(not a.out.exists() and a.out.resolve().is_relative_to(HERE),'choose new output in 02_oracle')
    if a.mode=='summary':
        summarize(a.source,a.out)
    else:
        save(a.out,draft(a.source) if a.mode=='draft' else account(a.source,read(a.labels)))
