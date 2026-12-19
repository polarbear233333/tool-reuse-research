import csv,collections as co,json,re,os
from pathlib import Path as P
m=P(__file__).resolve().parent
os.chdir(m.parents[1])
a,b,d=[next(P('research').glob(x)) for x in ('01*/large_scale_study','02*/behavior_study','03*/experience_allocation')]
def rows(p):return csv.DictReader(open(p,encoding='utf-8-sig'))
def index(p):return {(x['source_id'],x['request']):x for x in rows(p)}
S={x['source_id']:x for x in rows(a/'runs.csv')}
L=index(a/'aligned.csv');V=index(b/'verified_calls.csv')
G=L.keys()-V.keys()
def save(name,z):
 with open(m/name,'w') as f:
  w=csv.DictWriter(f,list(z[0]));w.writeheader();w.writerows(z)

dev={x['task'] for x in rows(a.parent/'b09_overlap.csv')}
repeat={(x['source_id'],int(x['msg'])) for x in rows(a/'repeat_cases.csv') if x['confirmed_redirect']=='1'}
linked={(s,int(x['msg0'])) for (s,r),x in V.items() if x['closest_pid'] and x['card_msg0'] and int(x['card_msg0'])<int(x['msg0'])}
res=[];allreq=co.Counter()
for s,x in S.items():
 if x['valid']!='1':continue
 g='dev' if x['task_id'] in dev else 'track' if x['family']=='scheme3_offline_rerun_20261207' else ''
 if not g:continue
 ms=json.load(open(x['relpath']))['messages'];seen=set();prev=''
 for i,y in enumerate(ms):
  ex=y.get('extra',{})
  if not ex.get('response'):continue
  allreq[g]+=1
  u=ex['response']['usage'];cs=[z['command'].strip() for z in ex.get('actions',[])]
  cmd='\n'.join(cs);has=lambda p:bool(re.search(p,cmd))
  run=has(r'reuse (run|batch)\b')
  tags=[('retry',bool(re.search(r'<returncode>[1-9]|"success": false|execution_failed',prev)) and 'reuse' in cmd),('increment',(s,i) in repeat),('rewrite',has(r'reuse copy|(?:>\s*|sed -i |\bcp |patch )[^\n|;]*?/reuse-copies/|cd \S*reuse-copies\S*\s*&&\s*(?:sed -i|python\b|patch |cat >)')),('verify',bool(cmd and cmd in seen and has(r'pytest|runtests|reuse run|unittest'))),('init',has(r'django\.setup\(|settings\.configure\(|pip install|export PYTHONPATH')),('overlap',(s,i) in linked),('params',run and has('inputs|--args')),('read',has(r'reuse (source|describe)\b')),('search',has(r'reuse (search|patterns)\b')),('long','too long' in prev or len(prev)>8000)]
  seen.add(cmd);prev=''
  for z in ms[i+1:]:
   if z['role']=='assistant':break
   if z['role']=='tool':prev+=str(z['content'])
  hits=[k for k,v in tags if v]
  if not hits:continue
  res.append(dict(group=g,source_id=s,task=x['task_id'],msg=i,tag=hits[0],all_tags='|'.join(hits),single=int(len(cs)==1),tokens=u['total_tokens'],output=u['completion_tokens']))
assert len(set((r['source_id'],r['msg']) for r in res))==len(res)
save('windows_local.csv',res)
out=[]
for g in ('track','dev'):
 for k,_ in tags:
  z=[r for r in res if r['group']==g and r['tag']==k]
  raw=[r for r in res if r['group']==g and k in r['all_tags'].split('|')]
  w=[r for r in z if r['single']]
  n=sum(r['tokens'] for r in w);c=len(z)
  out.append(dict(group=g,tag=k,den=allreq[g],hits=len(raw),tasks=len(set(r['task'] for r in raw)),exclusive=c,total=sum(r['tokens'] for r in z),single=len(w),pool=n,low=-200*c,mid=round(.05*n-200*c),high=round(.2*n-200*c)))
save('opportunity.csv',out)
print(allreq)
for x in sorted(out,key=lambda x:-x['mid']):print(*x.values())
for r in res:
 if r['task'].endswith(('11555','10466')) and 'restart' in S[r['source_id']]['family']:print(r['task'],r['msg'],r['tag'],r['tokens'],r['single'])
