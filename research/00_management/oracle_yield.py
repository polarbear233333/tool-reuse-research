"""Re-read physical events. Derived axes do not replace historical verdicts."""
import json,csv,hashlib,math,sys
from pathlib import Path as P
m=P(__file__).resolve().parent
sys.path.insert(0,str(m.parent/'02_oracle'))
from audit4 import strict_json
read=lambda p:json.loads(p.read_bytes())
index={r['attempt']:r for r in csv.DictReader(open(m/'repeat48.csv'))}
records=[];seen=set()
for f in sorted((m/'runs').glob('oracle_b09_v1*/attempts/*')):
 a=read(f/'record.json');x=index[a['attempt']]
 p=f/'events.json';assert hashlib.sha256(p.read_bytes()).hexdigest()==x['events_sha']
 e=read(p);u=[z['usage'] for z in e]
 for z in e:
  assert z['request_id'] not in seen
  seen.add(z['request_id'])
 total=lambda k:sum(w[k] for w in u)
 prompt=total('prompt_tokens');cache=total('prompt_cache_hit_tokens');output=total('completion_tokens')
 assert prompt+output==int(x['tokens']) and cache==int(x['cached']) and len(e)==int(x['requests'])
 truth=read(f.parent.parent/(a['id']+'.judge.json'))['target']
 answer=e[-1]['message']['content'].strip()
 fenced=answer.startswith('```json') and answer.endswith('```')
 obj=strict_json(answer[7:-3] if fenced else answer)
 process=int(read(f/'audit.json')['verified_execution'])
 exact=int(obj==truth)
 fmt=int(not fenced and isinstance(obj,dict))
 strict=int(x['completed'])
 assert strict==exact*process*fmt and exact*process==int(x['operation'])
 records.append(dict(rep=x['rep'],cell=x['cell'],strict=strict,ignore_fence=exact*process,target=exact,process=process,format=fmt,
    tokens=prompt+output,requests=len(e),seconds=a['elapsed_s'],uncached_input=prompt-cache,uncached_plus_output=prompt-cache+output))
assert len(records)==48 and len(seen)==232
def save(n,rs):
 with (m/n).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rs[0]);w.writeheader();w.writerows(rs)
save('oracle_axes.csv',records)
out=[]
for arm in 'ABCD*':
 rows=[x for x in records if arm=='*' or x['cell'][-1]==arm]
 for metric in ['strict','ignore_fence','target','process','format']:
  n=sum(x[metric] for x in rows)
  out.append(dict(arm=arm,metric=metric,n=len(rows),success=n,**{k:math.fsum(x[k] for x in rows)/n for k in ['tokens','requests','seconds','uncached_input','uncached_plus_output']},fee='unknown'))
  if metric in ('strict','ignore_fence'): print(arm,metric,n,*[round(v,3) for v in list(out[-1].values())[4:-1]])
save('oracle_yield.csv',out)

