from pathlib import Path as P
import csv,collections,statistics as st,itertools,json,hashlib,sys
from datetime import datetime
read=lambda p:json.loads(p.read_bytes())
m=P(__file__).resolve().parent;base=m/'runs/oracle_b09_v1'
roots=[base]+[base.with_name(base.name+'_r'+str(i)) for i in (2,3)]
files=lambda root:sorted((root/'attempts').glob('*'))
fs=sum([files(r) for r in roots[1:]],[])
def ev(f):return read(f/'events.json') if (f/'events.json').exists() else []
def key(f):return read(f/'start.json')['id'][-2:]+read(f/'start.json')['arm']

sys.path.insert(0,str(m.parent/'02_oracle'))
from audit4 import strict_json
def write(name,rows):
 with (m/name).open('x',newline='') as out:
  w=csv.DictWriter(out,fieldnames=rows[0]);w.writeheader();w.writerows(rows)

rows=[]; ids=set();trace=[];baseline={key(f):read(f/'record.json') for f in files(base)}
original={x['cell']:x for x in csv.DictReader(open(m/'oracle_cells.csv'))}
for rep,root in enumerate(roots,1):
 records=files(root)
 assert len(records)==16
 if rep>1:assert [read(f/'start.json')['run_id'] for f in records]==read(m/'repeat_schedule.json')['order'][str(rep)]
 for pos,f in enumerate(records,1):
  k=key(f);r=read(f/'record.json');a=read(f/'audit.json');events=ev(f)
  assert all(r[w]==baseline[k][w] for w in ['state','initial','network','guard','config_hash','endpoint','task_id'])
  judge=read(root/(r['id']+'.judge.json'))
  assert judge['target']==read(base/(r['id']+'.judge.json'))['target']
  v=read(root/'blind'/(a['code']+'.verdict.json'))
  assert v['reviewer'] and v['reviewer']!=a['reviewer']
  assert hashlib.sha256((f/'events.json').read_bytes()).hexdigest()==a['events_sha']
  try:equal=strict_json(events[-1]['message']['content'])==judge['target']
  except ValueError:equal=False
  t=r['total']; assert r['reason']=='original' and a['pr']=='none_observed'
  for e in events:
   assert e['endpoint']=='api.deepseek.com' and e['request_id']
   assert e['returned_model']=='deepseek-flash' and e['request_id'] not in ids
   ids.add(e['request_id'])
   u=e['usage'];assert u['prompt_tokens']+u['completion_tokens']==u['total_tokens']
   assert u['prompt_cache_hit_tokens']+u['prompt_cache_miss_tokens']==u['prompt_tokens']
  auto=read(m/'reports'/('v1' if rep==1 else 'r'+str(rep))/'details.json')[r['attempt']]['success']
  inner=equal
  if not equal:
   answer=events[-1]['message']['content'].strip()
   if answer.startswith('```json') and answer.endswith('```'):
    inner=strict_json(answer[7:-3])==judge['target']
  tools=[z for e in events for z in e['tools']]
  assert not any(z['script_changed'] for z in tools)
  notes=[p['note'] for p in a['phases']]

  x=original[k] if rep==1 else a
  rows.append(dict(rep=rep,position=pos,cell=k,arm=k[-1],scene=k[:2],attempt=r['attempt'],start_utc=f.name.split('-')[0],first_request=events[0]['utc'],last_request=events[-1]['utc'],
    completed=int(equal and v['verified'] and a['verified_execution']),auto=int(auto),operation=int(a["verified_execution"] and inner),answer=int(equal),blind=int(v['verified']),invoked=int(a['script_used']),used=int(x['result_used']),read_script=int(x['read_script']),
    repeat=int(original[k]['repeat_check']) if rep==1 else int(any('repeat' in p['stages'] for p in a['phases'])),
    tokens=t['tokens'],input=t['input_tokens'],cached=t['cached'],miss=t['input_tokens']-t['cached'],output=t['output_tokens'],api=t['responses'],requests=t['attempts'],tools=len(tools),
    api_s=sum(e['api_s'] for e in events),tool_s=t['tool_s'],seconds=r['elapsed_s'],prep_s=r['prep_s'],net_bytes=sum(z['network_bytes_delta'] for z in tools),pr=a['pr'],reruns=0,events_sha=a['events_sha'],path=' → '.join(notes)))
assert len(ids)==sum(x['requests'] for x in rows)
assert len(rows)==48
for r in rows:
 if not r['completed'] or not r['auto']:print(r['rep'],r['cell'],r['completed'],r['operation'],r['blind'])
write('repeat48.csv',rows)

stats=[];ledger=[]
metrics=['tokens','api','seconds']
for rep in [0,1,2,3]:
 for arm in 'ABCD*':
  q=[r for r in rows if (not rep or r['rep']==rep) and arm in ('*',r['arm'])]
  sums={k:sum(r[k] for r in q) for k in 'completed invoked used repeat tokens api seconds input cached miss output requests tools api_s tool_s prep_s reruns'.split()}
  ledger.append(dict(rep=rep,arm=arm,n=len(q),**sums,cache_rate=sums['cached']/sums['input']))
  if not rep or arm=='*':print(rep,arm,*[round(sums[k],2) for k in ['completed','invoked','repeat','tokens','api','seconds']],round(ledger[-1]['cache_rate'],3))
for arm in 'ABCD':
 for scene in ['all','01','02','04','06']:
  q=[r for r in rows if r['arm']==arm and scene in ('all',r['scene'])]
  for metric in metrics:
   v=[x[metric] for x in q]
   stats.append(dict(arm=arm,scene=scene,metric=metric,n=len(v),mean=st.mean(v),median=st.median(v),sd=st.stdev(v),min=min(v),max=max(v),values=';'.join(map(str,v))))
write('repeat_stats.csv',stats);write('repeat_ledger.csv',ledger)

pairs=[];effects=[]
idx={(r['rep'],r['cell']):r for r in rows}
for a,b in itertools.combinations('ABCD',2):
 for scene in ('01','02','04','06'):
  for rep in [1,2,3]:
   x,y=[idx[rep,scene+l] for l in (a,b)]
   good=x['completed']*y['completed']
   pairs.append(dict(pair=a+b,scene=scene,rep=rep,valid=good,**{k:y[k]-x[k] if good else None for k in metrics}))
 for scope in ('01','02','04','06','all','omit04','omit06','omit04+06','new_only'):
  q=[r for r in pairs if r['pair']==a+b and r['valid'] and (scope==r['scene'] or scope=='all' or scope=='new_only' and r['rep']>1 or scope.startswith('omit') and r['scene'] not in scope)]
  if not q:continue
  for k in metrics:
   values=[r[k] for r in q]
   worst=max(q,key=lambda r:abs(r[k]))
   effects.append(dict(pair=a+b,scope=scope,n=len(q),metric=k,total=sum(values),mean=st.mean(values),median=st.median(values),lower=sum(v<0 for v in values),equal=values.count(0),max_abs_cell=worst['scene']+'R'+str(worst['rep']),without_max_abs=sum(values)-worst[k]))
write('repeat_pairs.csv',pairs);write('repeat_effects.csv',effects)
def fmt(x):
 return f'{x:.2f}' if isinstance(x,float) else str(x)
def table(h,data):
 return '\n'.join(['|'+'|'.join(h.split())+'|','|'+'---|'*len(h.split())]+['|'+'|'.join(map(fmt,q))+'|' for q in data])
blocks=['# 48 次运行明细｜4 个场景 × 4 组 × 3 轮','[解读](11_stability.md) · [分支与路径](repeat48.csv) · [组内及场景统计](repeat_stats.csv) · [配对](repeat_pairs.csv) · [敏感性](repeat_effects.csv) · [账本](repeat_ledger.csv)','![各分支三次运行](repeat_plot.svg)','## 组内资源统计（含失败，样本标准差）',table('组 指标 均值 中位数 标准差 最小 最大',[[r[k] for k in ['arm','metric','mean','median','sd','min','max']] for r in stats if r['scene']=='all'])]
for scene in ('01','02','04','06'):
 blocks.append('## '+scene+'：各列按 R1 / R2 / R3 排列，1 表示是')
 def triple(lst):return ' / '.join(map(fmt,lst))
 q=[]
 for arm in 'ABCD':
  v=[idx[j,scene+arm] for j in [1,2,3]]
  q.append([arm]+[triple([r[k] for r in v]) for k in metrics+['completed','invoked','repeat']])
 blocks.append(table('组 Token 请求 秒 完成 调用脚本 重复核验',q))
 blocks.append('后组减前组，只比较同轮同场景双完成。')
 blocks.append(table('配对 有效数 ΔToken均值 Δ请求均值 Δ秒均值',[[pair,v[0]["n"]]+[r['mean'] for r in v] for pair in ['AB','AC','AD','BC','BD','CD'] for v in [[r for r in effects if r['scope']==scene and r['pair']==pair]] if v]))
(m/'repeat_tables.md').write_text('\n\n'.join(blocks)+'\n')

