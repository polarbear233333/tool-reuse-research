import csv,json,re,collections as co,datetime as dt,os,hashlib
from pathlib import Path as P
m=P(__file__).resolve().parent
os.chdir(m.parents[1])
a=m.parent/'01_benefit_analysis/large_scale_study'
def rows(f):return csv.DictReader(open(f,encoding='utf-8-sig'))
def save(f,z):
 with open(m/f,'w') as h:
  w=csv.DictWriter(h,sorted(set().union(*(r.keys() for r in z))),restval=0);w.writeheader();w.writerows(z)
S={x['source_id']:x for x in rows(a/'runs.csv') if x['valid']=='1' and x['family']=='scheme3_offline_rerun_20261207'}
B={x['task_id']:s for s,x in S.items() if x['arm']=='none'}
W={(x['source_id'],int(x['msg'])):x for x in rows(m/'windows_local.csv') if x['group']=='track'}
def tag(c):
 for k,p in [('pattern',r'\breuse patterns?\b'),('search',r'\breuse search\b'),('read',r'\breuse (describe|source)\b'),('copy',r'\breuse copy\b'),('execute',r'\breuse (run|batch|run-adapted)\b'),('adapt','reuse-copies'),('misc',r'\breuse [a-z-]+'),('edit',r'apply_patch|sed -i|write_text|\.write\(|cat\s*>|patch -'),('test',r'pytest|runtests|unittest|manage.py test'),('source',r'\b(cat|grep|rg|sed|head|tail|find|ls|awk)\b'),('other',r'.*')]:
  if re.search(p,c):return k
lib='pattern search read copy execute adapt misc recovery'.split()
T={};R=[];Y=[];ids=set();check=co.Counter()
for s,x in S.items():
 p=P(x['relpath']);raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()==x['sha256']
 tr=json.loads(raw);ms=tr['messages'];I=[i for i,y in enumerate(ms) if y.get('extra',{}).get('response')]
 assert len(I)==int(x['api'])==tr['info']['model_stats']['api_calls']
 group=p.parts[2]+x['batch']+x['patterns'];task=x['task_id']
 t=T[s]=co.Counter(api=len(I),ok=int(x['ok']),wall=float(x['wall']),tools=sum(y['role']=='tool' for y in ms))
 account=json.load(open(p.parent/'V2_ACCOUNTING_CACHE.json'));check[account['usage_complete'],account['accounting']]+=1
 starts={};intervals=[]
 for l in open(p.parent/'events.jsonl'):
  e=json.loads(l);k=e['kind'];rid=e.get('request_id');ts=dt.datetime.fromisoformat(e['timestamp']).timestamp()
  if k=='command_started':starts[rid]=ts
  elif k in ('command_finished','command_failed') and rid in starts:intervals.append((starts.pop(rid),ts))
 end=0
 for u,v in sorted(intervals):
  t['cmd_seconds']+=max(0,v-max(u,end));end=max(end,v)
 t['cmd_pairs']=len(intervals);t['cmd_open']=len(starts);t['outside']=t['wall']-t['cmd_seconds']
 prev=0;share=0;last='initial';err=False
 for j,i in enumerate(I):
  y=ms[i];ex=y['extra'];resp=ex['response'];u=resp['usage'];h=u['prompt_tokens'];o=u['completion_tokens'];c=u['prompt_tokens_details']['cached_tokens']
  ids.add(resp['id']);assert h+o==u['total_tokens']
  cs=ex.get('actions',[]);tags=[tag(v['command']) for v in cs]
  for z in tags:t['tool_'+z]+=1
  k=next((v for v in lib if v in tags),tags[0] if tags else 'other')
  if err and k in lib:k='recovery'
  nxt=ms[i+1:I[j+1] if j+1<len(I) else len(ms)]
  err=k in lib and any(re.search(r'<returncode>[1-9]|"success": false|execution_failed',str(v['content'])) for v in nxt)
  if len(set(tags))>1:t['mixed']+=1
  for key,val in dict(inp=h,out=o,hit=c,miss=h-c,total=h+o).items():t[key]+=val
  t['round_'+k]+=1;t['output_'+k]+=o;t['request_'+k]+=h+o
  delta=h-prev;rem=len(I)-j
  if j==0:
   t['first']=h;t['initial_all']=h*rem
   t['sys_chars']=len(ms[0]['content']);t['candidate_chars']=sum(len(v['content']) for v in ms[2:i])
  else:
   cat=last if delta>=0 else 'reset'
   t['weighted_reuse']+=delta*rem*share
   t['fresh_'+cat]+=delta;t['carry_'+cat]+=delta*(rem-1)
   R[-1].update(fresh=delta,carry=delta*(rem-1))
  R.append(dict(source_id=s,task=task,group=group,msg=i,turn=j+1,kind=k,inp=h,out=o,hit=c,tools=len(cs),fresh=0,carry=0,tag=W.get((s,i),{}).get('tag',''),single=int(len(cs)==1)))
  size={v.get('tool_call_id') : len(str(v['content'])) for v in nxt if v['role']=='tool'}
  weights=[len(v['command'])+size.get(v.get('tool_call_id'),0) for v in cs]
  share=sum(w for w,z in zip(weights,tags) if z in lib)/max(1,sum(weights))
  t['weighted_reuse']+=o*share
  prev=h;last=k
 assert t['inp']==int(x['input']) and t['out']==int(x['output']) and t['hit']==int(x['cached']) and t['total']==int(x['tokens'])
 assert t['inp']==t['initial_all']+sum(v for k,v in t.items() if k.startswith(('fresh_','carry_')))
 for key in ['round','output','request','fresh','carry','tool']:
  t[key+'_reuse']=sum(t[key+'_'+v] for v in lib)
 Y.append(dict(source_id=s,task=task,group=group,**t))
print(check,len(ids),len(R))
save('gap_requests_local.csv',R);save('gap_runs.csv',Y)
Z=[]
for y in Y:
 s=y['source_id'];bs=B[y['task']]
 if s==bs:continue
 t=T[s];b=T[bs];g=co.Counter({k:t[k]-b[k] for k in t.keys()|b.keys()})
 for k in ['inp','out','total']:
  l=t[k]/t['api'];r=b[k]/b['api']
  g[k+'_rounds']=(l+r)/2*g['api'];g[k+'_length']=(l-r)*(t['api']+b['api'])/2
  assert abs(g[k+'_rounds']+g[k+'_length']-g[k])<1e-6
 g['prefix_extra']=g['first']*t['api'];g['prefix_repeat']=g['api']*b['first']
 assert g['prefix_extra']+g['prefix_repeat']==g['initial_all']
 Z.append(dict(source_id=s,baseline=bs,task=y['task'],group=y['group'],**g))
assert len(Z)==480 and set(co.Counter(r['task'] for r in Z).values())=={8}
save('gap_pairs.csv',Z)
def agg(z):
 c=co.Counter()
 for r in z:c.update({k:v for k,v in r.items() if type(v) in (float,int)})
 return c
A=agg(Z);U=agg([y for y in Y if y['source_id'] not in B.values()]);N=agg([y for y in Y if y['source_id'] in B.values()])
rep=json.load(open('scheme3_offline_rerun_20261207/controller_v2/REPORT.json'))
assert {x['run_id'] for x in rep['attempts'] if x['status']=='completed'}=={x['run_id'] for x in S.values()}
assert rep['observed_all_attempt_totals']=={'input':U['inp']+N['inp'],'output':U['out']+N['out'],'api':len(R)}
print('weighted',A['weighted_reuse'],U['weighted_reuse'],N['weighted_reuse'])
print('tool_count',sum(r['tools'] for r in R),sum(t['tools'] for t in T.values()))
for x in (U,N):print({k:x[k] for k in 'api total inp out hit miss ok wall tools cmd_seconds first mixed sys_chars candidate_chars'.split()})
