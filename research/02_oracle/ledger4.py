"""One exclusive billing bucket per physical provider attempt."""
from pilot4 import *
from audit4 import validate
import math
import csv

STAGES=('instructions','source','parameters','adapt_code','execute','recover','inspect','repeat')
AUX=('other','uncertain','transport')
BUCKETS=(*STAGES,'mixed',*AUX)
AGENT0=HERE.parent/'00_management/attempt_ledger.py'


def attempts(path):
    return sorted(p.parent for p in (path/'attempts').glob('*/record.json'))


def human(cost):
    """Charge a shared preparation once by work ID; never convert missing time to zero."""
    groups={}
    for oid,row in cost.items():
        for field in ('prepare_s','adapt_s','review_s'):
            v=row[field]
            check(v is None or (type(v) in (float,int) and math.isfinite(v) and v>=0 and row['notes']),'manual evidence')
            unit=row.get('work_ids',{}).get(field) or oid+':'+field
            k=(field,unit)
            check(k not in groups or groups[k]==v,'shared work conflict')
            groups[k]=v
    return {k:sum(vs) if None not in vs else None for k in ('prepare_s','adapt_s','review_s')
            for vs in [[v for (f,_),v in groups.items() if f==k]]}


def allocation(events,phases):
    check(len(phases)==len(events),'unlabeled round')
    bins={name:[] for name in BUCKETS}
    rounds=[]
    for i,(e,p) in enumerate(zip(events,phases),1):
        tags=p['stages']
        check(p['attempt']==e['attempt']==i and p['note'].strip(),'stage index/evidence')
        check(tags and len(tags)==len(set(tags)) and set(tags)<=set(STAGES+AUX),'stage labels')
        check(len(tags)==1 or set(tags)<=set(STAGES),'ambiguous mixture')
        check(('transport' in tags)==('message' not in e),'transport attribution')
        bucket='mixed' if len(tags)>1 else tags[0]
        bins[bucket].append(e)
        rounds.append(dict(attempt=i,request_id=e.get('request_id'),bucket=bucket,
            stages=tags,note=p['note'],api_s=e['api_s'],**measure([e])['total']))
    summary={k:dict(**measure(v)['total'],api_s=sum(e['api_s'] for e in v)) for k,v in bins.items()}
    return rounds,summary


def agent0(rows):
    data=''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows)
    out=subprocess.run([sys.executable,'-B',AGENT0],input=data,text=True,capture_output=True)
    check(out.returncode==0,out.stderr)
    return data,json.loads(out.stdout)


def reviewed(root,folder):
    m=read(folder/'record.json')
    e=read(folder/'events.json')
    a=read(folder/'audit.json')
    link=read(folder/'link.json')
    v=read(root/'blind'/(link['code']+'.verdict.json'))
    check(a['events_sha']==link['events_sha']==sha((folder/'events.json').read_bytes()),'hash')
    check(a['code']==v['code']==link['code'] and a['reviewer'] and v['reviewer']
          and a['reviewer']!=v['reviewer'] and v['notes'] and a['pr_evidence'],'independent review')
    check(all(type(x)==bool for x in (v['verified'],a['verified_execution'])),'review missing')
    check(all(a[k] is not None for k in ('external_search','script_used','fallback','classification')),'usage audit')
    c=read(P/(m['id']+'.json'))
    cfg=read(P/'formal.json')
    judge=read(root/(m['id']+'.judge.json'))
    check(m['initial']==messages(c,m['arm'],cfg) and m['task_id']==c['task_id'] and
          m['state']==judge['state'] and m['network']=='bridge' and m['guard'] is False,'drift')
    refs=v['evidence']
    check(all(type(i)==int and 1<=i<=len(e) and type(j)==int and 0<=j<len(e[i-1]['tools']) for i,j in refs),'index')
    tools=[e[i-1]['tools'][j] for i,j in refs]
    answer=(e[-1].get('message') or {}).get('content') if e else None
    match=validate(judge['target'],answer,tools)
    success=None if m['status']=='infra' else (m['status']=='submitted' and match and v['verified'] and a['verified_execution'])
    rounds,stages=allocation(e,a['phases'])
    total=measure(e)['total']
    check(total==m['total'],'cost drift')
    row=dict(experiment=root.name,task=c['task_id'],arm=m['arm'],attempt=m['attempt'],
        parent=m['parent'],reason=m['reason'],pr=a['pr'],network=m['network'],guard=m['guard'],
        config_hash=m['config_hash'],evidence=str(folder/'audit.json'),success=success,
        tokens=total['tokens'],api=total['attempts'],seconds=m['elapsed_s'])
    details=dict(**row,code=link['code'],responses=total['responses'],rounds=rounds,stages=stages,
        unallocated_s=m['elapsed_s']-total['seconds'],setup_s=m['prep_s'],match=match,
        script_used=a['script_used'],fallback=a['fallback'],classification=a['classification'],
        external_search=a['external_search'])
    return row,details


def aggregate(rows,details):
    final={(r['task'],r['arm']):r for r in rows}
    pairs=[]
    stages=[]
    for mode,pool in [('original',[r for r in rows if r['reason']=='original']),
                      ('reruns',[r for r in rows if r['reason']!='original']),
                      ('cumulative',rows),('last_prespecified',list(final.values()))]:
        for arm in 'ABCD':
            group=[details[r['attempt']]['stages'] for r in pool if r['arm']==arm]
            for b in BUCKETS:
                fields={}
                for key in ('attempts','responses','tokens','input_tokens','output_tokens','cached','seconds','api_s','tool_s'):
                    values=[g[b][key] for g in group]
                    fields[key]=None if None in values else sum(values)
                stages.append(dict(scope=mode,arm=arm,bucket=b,n=len(group),**fields))
        if mode in ('original','last_prespecified'):
            for task in sorted({r['task'] for r in pool}):
                g={r['arm']:r for r in pool if r['task']==task}
                for x,y in ('BA','CB','DC','DB','DA'):
                    if x not in g or y not in g:
                        continue
                    ok=g[x]['success'] and g[y]['success']
                    pairs.append(dict(scope=mode,task=task,contrast=x+'-'+y,both_complete=bool(ok),
                        **{k:g[x][k]-g[y][k] if ok and None not in (g[x][k],g[y][k]) else None
                           for k in ('api','tokens','seconds')}))
    return pairs,stages


def export(root,dest):
    jobs=verify()
    release=read(root/'release.json')
    check(release['lock']==sha((P/'lock.json').read_bytes()),'release lock')
    rows=[]
    details={}
    for folder in attempts(root):
        r,d=reviewed(root,folder)
        rows.append(r)
        details[r['attempt']]=d
    check(rows,'no real events')
    data,summary=agent0(rows)
    keys={(j['task_id'],j['arm']) for j in jobs}
    observed={(r['task'],r['arm']) for r in rows}
    check(observed<=keys,'wrong jobs')
    summary['missing_jobs']=sorted(keys-observed)
    summary['manual_once']=human(release['cost'])
    summary['manual_records']=release['cost']
    summary['pairs'],stages=aggregate(rows,details)
    dest.mkdir(parents=True)
    (dest/'attempts.jsonl').write_text(data)
    save(dest/'summary.json',summary)
    save(dest/'details.json',details)
    with (dest/'stages.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(stages[0]))
        w.writeheader()
        w.writerows(stages)
    return rows


if __name__=='__main__':
    export(Path(sys.argv[1]),Path(sys.argv[2]))
