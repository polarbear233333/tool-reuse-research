"""Shadow-only detector: no provider, task ID, hidden output or answer."""
from native_scan import *
def signals(stream):
    last={};seen=set()
    for t,i,c,out in stream:
        if re.search(r'\.write_text\(|sed -i|git (checkout|apply|restore)|apply_patch|>\s*[\w./-]+\.py\b',c):
            last.clear()
        if not any(k in ('construct','repro') for k,_ in features(c,out)):continue
        rc=re.match(r'<returncode>(-?\d+)</returncode>',out)
        if not rc:continue
        failed=int(rc[1])!=0 and 'Traceback' in out
        # Common code, not merely the same package. No automatic execution.
        calls=set(re.findall(r'\b([A-Za-z_]\w*(?:\.\w+)+)\(',c))
        lines={l.strip() for l in c.splitlines() if len(l.strip())>=28 and '=' in l and not l.strip().startswith(('#','from ','import '))}
        for op in sorted(calls):
            if op in last:
                u,j,prev,prior=last[op]
                common=lines & prev
                if 0<t-u<=3 and (failed and prior or common) and op not in seen:
                    seen.add(op)
                    yield t,i,op,u,j,'two_errors' if failed and prior else 'same_assignment'
            last[op]=t,i,lines,failed
if __name__=='__main__':
    rows=[]
    for g,ps in groups.items():
        for p in ps:
            ms=read(p/'trajectory.json')['messages']
            events=list(signals(rounds(ms)))
            for t,i,op,u,j,why in events:
                assert (t,i,op,u,j,why) in list(signals(rounds(ms[:i+1])))
                later=sorted({v for v,_,c,_ in rounds(ms) if t<v<=t+6 and op+'(' in c})
                rows.append(dict(group=g,task=read(p/'snapshot.json')['task_id'],first=u,first_msg0=j,trigger=t,msg0=i,operation=op,reason=why,later6=' '.join(map(str,later)),run=p.name))
    with (M/'probe_signals.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    for j,r in enumerate(rows):print(j,*list(r.values())[:-1])

