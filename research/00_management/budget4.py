"""Planning scenarios, not billed token counts. Run from repository root."""
from pathlib import Path
from statistics import mean,median
import json,sys
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'research/02_oracle'))
import pilot4 as p
dec=root/'deliverables/short_pattern_20261214/scheme3_online_uncapped'
cfg=p.read(p.P/'formal.json')
fractions=[];hist=[]
for path in sorted((dec/'runtime/runs').glob('*baseline*/trajectory.json')):
 ms=p.read(path)['messages']
 rs=[m['extra']['response'] for m in ms if m.get('extra',{}).get('response')]
 size=sum(len(m['content'].encode()) for m in ms[:2])
 fractions.append(rs[0]['usage']['prompt_tokens']/size)
 hist.append(rs)
assert len(hist)==11
print('history',len(hist),'first-input tokens per byte incl overhead',round(median(fractions),3))
def size(messages):return sum(len(m['content'].encode()) for m in messages)
base=[]
for j in p.read(p.P/'jobs.json'):
 c=p.read(p.P/(j['id']+'.json'))
 base.append(size(p.messages(c,j['arm'],cfg))*median(fractions))
print('estimated initial',round(min(base)),round(mean(base)),round(max(base)))
for k in [2,4,8]:
 rows=[r for r in hist if len(r)>=k]
 increments=[sum(x['usage']['total_tokens']-r[0]['usage']['prompt_tokens'] for x in r[:k]) for r in rows]
 total=k*sum(base)+16*mean(increments)
 print('rounds',k,'sample',len(rows),'requests',16*k,'total',round(total),'per arm',round(total/16),'historical created gap only',median(r[k-1]['created']-r[0]['created'] for r in rows))
g=[r for r in p.read(dec/'RESULTS.json') if r['arm'] in ['B','E']]
print('whole sample',len(g))
for n in (36,120,160):
 print('whole',n,[round(n*mean(r[k] for r in g)) for k in ('tokens','api','seconds')])

