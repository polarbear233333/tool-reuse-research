"""Only suggest isolation of already-written checks after premature exit. Never run input."""
from probe_trigger import *
import ast

def remaining(c,out):
    m=re.search(r"\bpython3? +-? *<<['\"]?(\w+)['\"]? *\n",c)
    lines=re.findall(r'File "<stdin>", line (\d+), in <module>',out)
    if not m or not lines:return []
    body=c[m.end():].split('\n'+m[1]+'\n')[0]
    if body.rstrip().endswith('\n'+m[1]):body=body.rstrip().rsplit('\n',1)[0]
    try:nodes=ast.parse(body).body
    except SyntaxError:return []
    line=int(lines[-1])
    broken=next((s for s in nodes if s.lineno<=line<=s.end_lineno),None)
    if not isinstance(broken,(ast.Assign,ast.Assert,ast.Expr)):return []
    # Syntactic dependency only: mutability, aliases and side effects require human review.
    blocked={x.id for x in ast.walk(broken) if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Store)}
    missing=re.findall(r"has no attribute '([^']+)'",out)
    checks=[]
    for s in nodes:
        if s.lineno<=line:continue
        if not isinstance(s,(ast.Assign,ast.Expr,ast.Assert)):break
        names=[x for x in ast.walk(s) if isinstance(x,ast.Name)]
        writes={x.id for x in names if isinstance(x.ctx,ast.Store)}
        if any(isinstance(a,ast.Attribute) and a.attr in missing for a in ast.walk(s)) or blocked.intersection(x.id for x in names if isinstance(x.ctx,ast.Load)):
            blocked.update(writes);continue
        blocked-=writes
        if isinstance(s,ast.Assert) or isinstance(s,ast.Expr) and isinstance(s.value,ast.Call) and isinstance(s.value.func,ast.Name) and s.value.func.id=='print' and names and len(names)>1:
            checks.append(s.lineno)
    return checks

def recommend(ms):
    hits=collections.defaultdict(list)
    for t,i,op,u,j,why in signals(rounds(ms)):
        if why=='two_errors':hits[i].append((op,u,j))
    for t,i,c,out in rounds(ms):
        if i in hits:
            checks=remaining(c,out)
            if len(checks)>=2:
                return t,i,checks,hits[i]
if __name__=='__main__':
    result=[]
    for g,ps in groups.items():
        for p in ps:
            ms=read(p/'trajectory.json')['messages']
            hit=None
            for end in dict.fromkeys(i for _,i,_,_,_,why in signals(rounds(ms)) if why=='two_errors'):
                hit=recommend(ms[:end+1])
                if hit:break
            if not hit:continue
            t,i,checks,ops=hit
            assert recommend(ms[:i+1])==hit and recommend(ms[:i]) is None
            costs=[m['extra']['response']['usage']['total_tokens'] for m in ms if m.get('extra',{}).get('response')]
            future=sorted({v for v,_,c,_ in rounds(ms) if t<v<=t+6 and any(op+'(' in c for op,_,_ in ops)})
            r=dict(group=g,task=read(p/'snapshot.json')['task_id'],trigger=t,msg0=i,checks=checks,ops=ops,later6=future,
                   tokens=sum(costs[v-1] for v in future),run=p.name)
            result.append(r)
            print(g,r['task'],t,i,checks,future,r['tokens'])
    with (M/'batch_probe.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=result[0]);w.writeheader();w.writerows(result)

