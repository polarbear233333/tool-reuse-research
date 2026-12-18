"""Replay completed tool results only. Separate retrospective burden from the trigger."""
import csv,json,re,hashlib,collections
from pathlib import Path
M=Path(__file__).resolve().parent
root=M.parents[1]
read=lambda p:json.loads(p.read_bytes())
groups={f'b{i}':sorted((root/'script_reuse_restart_20261118/runs').glob(f'iter3-b{i}-tracking60-none-*')) for i in ('05','06','07','08','09')}
groups['offline']=sorted((root/'scheme3_offline_rerun_20261207/variants/SHARED/runs').glob('*none-*'))
groups['bridge']=sorted((root/'deliverables/short_pattern_20261214/scheme3_online_uncapped/runtime/runs').glob('*baseline*'))
def rounds(ms):
    turn=0
    calls={}
    for i,m in enumerate(ms):
        x=m.get('extra',{})
        if x.get('response'):
            turn+=1
            calls={a['tool_call_id']:a['command'] for a in x.get('actions',[])}
        if m['role']=='tool' and m.get('tool_call_id') in calls:
            yield turn,i,calls[m['tool_call_id']],m['content']
def features(c,out):
    err=re.search(r'(?:ModuleNotFoundError: No module named [\'"]([\w.]+)|ImproperlyConfigured: ([^\n]{1,55})|Apps aren.t loaded yet|ImportError: ([^\n]{1,55})|[\w.-]+: command not found)',out)
    if err and re.search(r'Traceback|command not found',out) and re.search(r'\b(?:python3?|pytest|pip3?)\b',c):
        yield 'setup',err.group(0)
    test=re.search(r'(?:^|&&\s*|\n|;\s*)(?:python3? (?:-m )?)?((?:[\w./-]*/)?(?:pytest|runtests\.py|unittest)\s+[^\n|;&>]+)',c)
    if test:
        yield 'test',' '.join(test[1].split())
    if re.search(r'\bpython3?\s+(?:-?\s*<<|-c\b)',c):
        if re.search(r'https?://|urllib|requests\.|github|zipfile|tarfile|\.whl|subprocess|\.write_text\(|read_text\(|open\(',c):return
        imports=sorted(set(re.findall(r'(?:^|[;\n\'"])\s*(?:from|import)\s+([\w.]+)',c)))
        if imports:
            ops=re.findall(r'(?<![\w.])([A-Za-z_]\w*(?:\.\w+)*)\(',c)
            ops=[op for op in ops if op not in 'print range len str type list dict set tuple sorted repr isinstance getattr hasattr enumerate zip vars dir help id bool int float'.split() and len(op)>1]
            if not ops:return
            key=','.join(imports[:4])+'|'+ops[0]
            if re.search(r'\b(?:class |def |settings.configure\(|django.setup\(|CREATE TABLE|mock.patch)',c):
                yield 'construct',key
            if re.search(r'print\(|assert |except ',c):
                yield 'repro',key
def replay(ms):
    hist={}
    fired=set()
    for t,i,c,out in rounds(ms):
        if re.search(r'\b(?:sed -i|apply_patch|git apply|git checkout|git restore)|\.write_text\(|open\([^)\n]+[\'"]w|>\s*[\w./-]+\.py\b',c):
            hist={k:v for k,v in hist.items() if k[0]!='test'}
        for k in features(c,out):
            cat,key=k
            prev=hist.get(k)
            if prev and 0<t-prev[0]<= (2 if cat=='setup' else 5) and k not in fired:
                fired.add(k)
                yield cat,key,prev[0],t,i
            hist[k]=(t,i)
def scan():
    rows=[];den=[]
    for g,paths in groups.items():
        for p in paths:
            x=read(p/'snapshot.json')
            tr=p/'trajectory.json'
            ms=read(tr)['messages']
            cfg=(p/'agent.yaml').read_text()
            assert ms[2]['extra']['response']['model']=='deepseek-flash'
            assert x['arm']=='none' and x['library_entry_count']==0 and not x.get('available_behavior_patterns')
            assert (x.get('model')=='openai/deepseek-flash' or 'deepseek-flash' in cfg) and not re.search(r'reuse (search|describe|run|copy|source)\b',cfg)
            assert not any(re.search(r'\breuse (search|describe|run|copy|source)\b',c) for _,_,c,_ in rounds(ms))
            task=x['task_id']
            den.append((g,task))
            events=list(replay(ms))
            if not events:continue
            costs=[m['extra']['response']['usage']['total_tokens'] for m in ms if m.get('extra',{}).get('response')]
            obs=list(rounds(ms))
            for cat,key,start,t,i in events:
                assert (cat,key,start,t,i) in list(replay(ms[:i+1]))
                later=sorted({u for u,j,c,out in obs if t<u<=t+6 and (cat,key) in features(c,out)})
                rows.append(dict(group=g,task=task,category=cat,key=key,first=start,trigger=t,msg0=i,
                    later6=' '.join(map(str,later)),matched_rounds=len(later),matched_tokens=sum(costs[u-1] for u in later),
                    run=p.name,sha256=hashlib.sha256(tr.read_bytes()).hexdigest()))
    print(collections.Counter(g for g,_ in den),len(set(t for _,t in den)))
    for g in ['b','offline','bridge']:
        for cat in ['setup','construct','repro','test']:
            q=[r for r in rows if r['group'].startswith(g) and r['category']==cat]
            print(g,cat,len(q),len(set(x['run'] for x in q)),len(set(x['task'] for x in q)),sum(bool(x['matched_rounds']) for x in q))
    with (M/'native_candidates.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if __name__=='__main__':scan()

