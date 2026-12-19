"""Stable stratified sample, not a new trajectory database."""
from pathlib import Path as P
import csv,hashlib,json,collections,os
m=P(__file__).resolve().parent
os.chdir(m.parents[1])
read=lambda p:json.loads(p.read_bytes())
a=collections.defaultdict(list)
for r in csv.DictReader(open(m/'inventory_local.csv')):
 if r['kind']=='trajectory' and r['sha256']:a[r['family']].append(r)
out=[]
for g,rs in a.items():
 for x in sorted(rs,key=lambda r:r['source_id'])[:10]:
  p=P(x['relpath'])
  assert hashlib.sha256(p.read_bytes()).hexdigest()==x['sha256'] and read(p.parent/'snapshot.json')['task_id']==x['task_id']
  t=read(p);calls=[v['extra']['response'] for v in t['messages'] if v.get('extra',{}).get('response')]
  reported=t['info'].get('model_stats',{}).get('api_calls')
  complete=bool(calls) and all(isinstance(v.get('usage',{}).get('total_tokens'),int) for v in calls)
  tokens=sum(z['usage']['total_tokens'] for z in calls) if complete else None
  out.append(dict(source_id=x['source_id'],family=g,status=x['status'],response_count=len(calls),reported=reported,usage_total=tokens,missing=not complete,match=reported==len(calls)))
with (m/'identity_sample.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
print(len(out),collections.Counter((r['match'],r['missing']) for r in out))

