import json
read=lambda path:json.loads(P(path).read_bytes())
from pathlib import Path as P
import csv,collections,os
m=P(__file__).resolve().parent
os.chdir(m.parents[1])
a,b,c,d=map(P,["research/01_benefit_analysis/large_scale_study","research/02_oracle/behavior_study","research/03_multi_step/experience_allocation","research/04_trigger/literature_review"])
get=lambda p:list(csv.DictReader(open(p,encoding='utf-8-sig')))
L={(x['source_id'],x['request']):x for x in get(a/'aligned.csv')}
R={(x['source_id'],x['request']):x for x in get(b/'verified_calls.csv')}
C={(x['source_id'],x['request']):x for x in get(b/'calls.csv')}
print('execution sides',len(L),len(R),len(L.keys()-R.keys()),len(R.keys()-L.keys()))
print(collections.Counter(('missing' if k not in C else 'no msg' if not C[k]['msg0'] else 'other',bool(L[k]['turn'])) for k in L.keys()-R.keys()))
print(collections.Counter((x['form'],x['covered']) for x in L.values()))
q={x['cell']+x['rep']:x for x in get(m/'repeat48.csv')}
for k,r in [('called','invoked'),('facts','used'),('repeat_any','repeat'),('source_read','read_script')]:
 print(k,'disagree',[(x['key'],x[k],q[x['key']][r]) for x in get(b/'cd24.csv') if x[k]!=q[x['key']][r]])
s={x['source_id']:x for x in get(a/'runs.csv')};ps=get(a/'pairs.csv')
print('pairs',len(ps),collections.Counter(x['tier'] for x in ps),len(set(x['baseline'] for x in ps)))
for k in ['task_id','network','budget','params','model','harness_runtime_sha256','prompt','batch']:
 print(k,sum(s[x['source_id']][k]!=s[x['baseline']][k] for x in ps))
print('delta mismatch',sum(float(x['tokens'])!=float(s[x['source_id']]['tokens'])-float(s[x['baseline']]['tokens']) for x in ps if x['tokens']))
print('paper ids',len({x['id'] for x in get(d/'literature_inventory.csv')}))


v={k:r for k,r in s.items() if r['valid']=='1'}
for model in sorted({r['model'] for r in v.values()}):
 ids={k for k,r in v.items() if r['model']==model}
 print(model,len(ids),sum(int(x['turn_output']) for x in get(a/'repeat_runs.csv') if x['source_id'] in ids),sum(int(v[k]['tokens']) for k in ids))
H=get(b/'agent3_history.csv')
Z={(r['source_id'],r['request']) for r in get(a/'label_check.csv') if r['same_label']=='1'}
print('windows',len(Z),len(H),sum((x['source_id'],x['request']) in Z for x in H))
counts=collections.Counter()
for x in H:
 if x['new_skip_reason']!='1':continue
 ms=read(s[x['source_id']]['relpath'])['messages'];j=int(x['next_msg0'])
 assert ms[j]['extra']['response']['usage']['total_tokens']==int(x['next_tokens'])
 assert 'no-op' not in ms[int(x['obs0'])]['content']
 ids={t['id'] for t in ms[j]['tool_calls'] if 'runtests.py' in json.loads(t['function']['arguments'])['command']}
 counts[x['task'],any('no-op' in str(z['content']) for z in ms[j+1:] if z.get('tool_call_id') in ids)]+=1
print(counts)
