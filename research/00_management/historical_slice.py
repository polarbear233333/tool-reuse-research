"""Cross-check denominators, no new runs. Execute from root."""
from pathlib import Path as P
import csv,json,random,collections,statistics as st
m=P(__file__).resolve().parent
a=m.parent/'01_benefit_analysis/large_scale_study'
b=m.parent/'02_oracle/behavior_study'
read=lambda p:json.loads(p.read_bytes())
rows=lambda p:csv.DictReader(open(p,encoding='utf-8-sig'))
x={r['source_id']:r for r in rows(a/'runs.csv') if r['valid']=='1'}
y={r['source_id'] for r in rows(a/'sim_pairs.csv')}
z={r['source_id'] for r in rows(b/'exposures.csv')}
print('valid, tasks, sim, exposed',len(x),len(set(r['task_id'] for r in x.values())),len(x.keys()&y),len(x.keys()&z))
for arm in ['none','original','merged','fine_split']:
 q=[k for k,r in x.items() if r['arm']==arm]
 print(arm,len(q),len(set(q)&y),len(set(q)&z),sum(int(x[k]['execs'])>0 for k in q))
v=list(rows(b/'verified_calls.csv'))
for state in ('明确执行','明确违反','部分执行','无法判断'):
 q=[r for r in v if r['strict']==state and r['source_id'] in x]
 sample=sorted(q,key=lambda r:r['source_id'])[:12]
 for r in sample:
  ms=read(P(x[r['source_id']]['relpath']))['messages']
  i,j=int(r['msg0']),int(r['obs0'])
  assert i<j and ms[j]['tool_call_id'] in {c['id'] for c in ms[i]['tool_calls']}
  if state!='无法判断':
   assert int(r['card_msg0'])<i
   assert r['closest_pid'] in ms[int(r['card_msg0'])]['content']
 print(state,len(q),len(set(r['source_id'] for r in q)),len(sample))
q=read(P('deliverables/short_pattern_20261214/scheme3_online_uncapped/RESULTS.json'))
h={(r['task'],r['batch'],r['arm']):r for r in q if r['arm'] in ('B','E')}
tasks=sorted(set(k[0] for k in h));assert len(tasks)==60 and len(h)==240
repos=collections.defaultdict(list)
for i,t in enumerate(tasks):repos[t.split('__')[0]].append(i)
rng=random.Random(20261220)
draws=[[rng.choice(g) for g in repos.values() for _ in g] for j in range(10000)]
for k in ['correct','tokens','api','seconds']:
 vals=[st.mean(h[t,b,'E'][k]-h[t,b,'B'][k] for b in (8,9)) for t in tasks]
 boot=sorted(sum(vals[i] for i in d)/60 for d in draws)
 print(k,*[round(t,4) for t in (st.mean(vals),st.median(vals),boot[249],boot[9749])])


q=[r for r in x.values() if r['family']=='scheme3_offline_rerun_20261207']
assert len(q)==540 and {r['task_id'] for r in q}==set(tasks)
for k in ['ok','tokens','api','wall']:
 vals=[]
 for task in tasks:
  cells=[r for r in q if r['task_id']==task]
  base,=[float(r[k]) for r in cells if r['arm']=='none']
  arms=[float(r[k]) for r in cells if r['arm']!='none']
  assert len(arms)==8
  vals.append(st.mean(arms)-base)
 boot=sorted(sum(vals[i] for i in d)/60 for d in draws)
 print('offline',k,*[round(t,4) for t in (st.mean(vals),st.median(vals),boot[249],boot[9749])])
