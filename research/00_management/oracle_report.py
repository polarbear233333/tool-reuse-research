"""Post-review only. Read the frozen ledger, never change automatic verdicts."""
import json,csv,itertools,hashlib,sys,statistics
from pathlib import Path as P
m=P(__file__).resolve().parent
sys.path.insert(0,str(m.parent/'02_oracle'))
from audit4 import strict_json,extract
read=lambda p:json.loads(p.read_bytes())
root=m/'runs/oracle_b09_v1'
details=read(m/'reports/v1/details.json')
rows={};ids=set();rounds=[]
def write(n,data):
 with (m/n).open('x',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
for f in sorted((root/'attempts').glob('*')):
 r=read(f/'record.json');ev=read(f/'events.json');a=read(f/'audit.json')
 v=read(root/'blind'/(a['code']+'.verdict.json'))
 k=r['id'][-2:]+r['arm'];d=details[r['attempt']];t=r['total']
 assert k not in rows and r['reason']=='original' and a['pr']=='none_observed'
 target=read(root/(r['id']+'.judge.json'))['target']
 assert strict_json(ev[-1]['message']['content'])==target and v['verified']
 raw=ev[v['evidence'][0][0]-1]['tools'][v['evidence'][0][1]]['output']
 if not d['match']:
  if k=='01D':assert extract(raw.replace('System check identified no issues (0 silenced).\nok','ok'))==target
  elif k=='01C':assert extract(raw)==target
  elif k=='04B':
   parts=raw.split('EXIT:0')
   assert len(parts)==5 and {key:value for part in parts[:4] for key,value in extract(part).items()}==target
  elif k=='06B':assert strict_json(raw.splitlines()[0])==target
  elif k=='06A':
   obj=strict_json(raw);obj['serialized']=obj.pop('expression');assert obj==target
  else:raise AssertionError(k)
 tools=[z for e in ev for z in e['tools']]
 assert not any(z['search_signal'] or z['pr_signal'] or z['script_changed'] for z in tools)
 for e,p in zip(ev,a['phases']):
  u=e['usage']
  assert e['request_id'] and e['request_id'] not in ids and e['returned_model']=='deepseek-flash'
  ids.add(e['request_id'])
  assert u['prompt_cache_miss_tokens']+u['prompt_cache_hit_tokens']==u['prompt_tokens']
  assert u['prompt_tokens']+u['completion_tokens']==u['total_tokens']
  assert len(e['message'].get('tool_calls') or [])==len(e['tools'])
  rounds.append(dict(cell=k,round=e['attempt'],stage='+'.join(p['stages']),operation=p['note'],tokens=u['total_tokens'],api_s=e['api_s'],tool_s=sum(z['tool_s'] for z in e['tools'])))
 rows[k]=dict(cell=k,completed=int(a['verified_execution']),answer_match=1,auto=int(d['success']),attempt=r['attempt'],
  input=t['input_tokens'],cached=t['cached'],uncached=t['input_tokens']-t['cached'],output=t['output_tokens'],tokens=t['tokens'],
  api=t['responses'],requests=t['attempts'],tools=len(tools),api_s=sum(e['api_s'] for e in ev),tool_s=t['tool_s'],seconds=r['elapsed_s'],setup_s=r['prep_s'],
  read_script=int(k in ['01C','02C','02D','04C','04D','06C','06D']),edited=0,invoked=int(d['script_used']),
  result_used=int(k in ['04D','06C','06D']),repeat_check=int(k in ('01C','04A','04D','06D')),
  recovery={'01A':'入口路径','01C':'不覆盖后原生再跑','06B':'改查工厂函数','02D':'依赖导入失败后停止'}.get(k,'未见'),
  network_bytes=sum(z['network_bytes_delta'] for z in tools),external_search='none_observed',pr=a['pr'],reruns=0,
  steps=' → '.join(p['note'] for p in a['phases']),events_sha=a['events_sha'])
assert len(rows)==16 and len(ids)==78
metrics='input cached uncached output tokens api requests tools api_s tool_s seconds'.split()
def total(rs):return {k:sum(r[k] for r in rs) for k in metrics}
pairs=[]
for a,b in itertools.combinations('ABCD',2):
 xy=[]
 for s in ['01','02','04','06']:
  x,y=rows[s+a],rows[s+b]
  valid=x['completed'] and y['completed']
  if valid:xy.append((x,y))
  pairs.append(dict(pair=a+b,scene=s,eligible=valid,**{k:y[k]-x[k] if valid else None for k in metrics}))
 pairs.append(dict(pair=a+b,scene='paired_sum',eligible=len(xy),**{k:sum(y[k]-x[k] for x,y in xy) for k in metrics}))
print(total(rows.values()))
ledger=[]
for a in 'ABCD':
 rs=[r for k,r in rows.items() if k.endswith(a)]
 for mode in ['original','reruns','cumulative','last_prespecified']:
  q=[] if mode=='reruns' else rs
  ledger.append(dict(arm=a,scope=mode,n=len(q),completed=sum(r['completed'] for r in q),**total(q)))
 print(a,ledger[-1])
for x in pairs:
 if x['scene']=='paired_sum':print(x['pair'],x['tokens'],x['api'],round(x['seconds'],2))
write('oracle_cells.csv',[rows[k] for k in sorted(rows)])
write('oracle_pairs.csv',pairs)
write('oracle_rounds.csv',rounds)
write('oracle_ledger.csv',ledger)

