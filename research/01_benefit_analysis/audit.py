from pathlib import Path
import json,csv,re,hashlib,collections as c,statistics as st
from functools import lru_cache
root=Path(__file__).resolve().parents[2]
def read(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def save(name,L):
 with open(name+'.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,L[0]);w.writeheader();w.writerows(L)
@lru_cache(None)
def scores(p):return read(p)['by_run_id']
def turns(t):
 for i,m in enumerate(t['messages']):
  if not m.get('extra',{}).get('response'):continue
  x=m.get('extra',{})
  cmds=[a['command'] for a in x.get('actions',[])]
  out=[]
  for q in t['messages'][i+1:]:
   if q['role']=='assistant':break
   if q['role']=='tool':out.append(str(q['extra'].get('raw_output',q['content'])))
  u=x.get('response',{}).get('usage') or {}
  yield i,cmds,out,u
def audit():
 runs=[]; events=[]; rounds=[]
 for r in read(root/'OFFLINE_RERUN_ACCURACY_20261208.json')['rows']:
  if r['scope']!='scheme3_offline_rerun':continue
  v=r['variant'];rid=r['effective_run_id'];task=r['task_id']
  g='N' if v=='SHARED' else v[0]+str(r['batch'])+('w' if 'without' in r['group'] else '')
  p=Path(r['source_root'])/'variants'/v/'runs'/rid
  s=read(p/'snapshot.json');raw=(p/'trajectory.json').read_bytes();t=json.loads(raw)
  score=scores(Path(r['official_path']))[rid]
  assert r['valid'] and sha(raw)==r['trajectory_sha256'] and s['task_id']==task and s['run_id']==rid and s['status']=='completed'
  assert score['resolved']==r['resolved'] and score['patch_sha256']==sha((t['info']['submission'] or '').encode()) and not score.get('error')
  es=[json.loads(l) for l in (p/'events.jsonl').read_text().splitlines()]
  ex=[e for e in es if e['kind']=='execution_finished']
  key=dict(group=g,task=task)
  for e in ex:events.append(dict(**key,**{k:e.get(k) for k in 'script_id request_id returncode success seconds output_chars'.split()}))
  rr=[]
  for j,(i,cmds,out,u) in enumerate(turns(t),1):
   cmd='\n'.join(cmds)
   rr.append(dict(**key,turn=j,msg=i,inp=u.get('prompt_tokens',0),gen=u.get('completion_tokens',0),commands=len(cmds),reuse=int(bool(re.search(r'\breuse(?:_run|[ -])|reuse-copies|REUSE_INPUT',cmd))),execute=int(bool(re.search(r'\breuse(?:_run| +run\b)',cmd))),copy=int('reuse-copies' in cmd or 'REUSE_INPUT' in cmd),chars=sum(map(len,out))))
  rounds.extend(rr)
  a={k:sum(x[k] for x in rr) for k in ['inp','gen','reuse','execute','copy']}
  runs.append(dict(**key,ok=int(score['resolved']),tokens=a['inp']+a['gen'],api=t['info']['model_stats']['api_calls'],wall=s['elapsed_wall_seconds'],**a,turns=len(rr),missing=sum(not x['inp'] for x in rr),started=sum(e['kind']=='execution_started' for e in es),finished=len(ex),failed=sum(not e['success'] for e in ex),scripts=' '.join(e['script_id'] for e in ex),offline=int(any(e['kind']=='offline_network_verified' and e['network_mode']=='none' for e in es)),attempts=r['attempts'],**{k:s.get(k) for k in 'model_key step_limit model_output_limit library_sha256 library_entry_count started_utc'.split()},path=str(p.relative_to(root)),official=r['official_path'],sha256=sha(raw)))
 save('runs',runs);save('events',events);save('rounds',rounds)
 N={r['task']:r for r in runs if r['group']=='N'}
 assert len(N)==60 and len(set((r['group'],r['task']) for r in runs))==len(runs)==540
 pairs=[]
 for r in runs:
  if r['group']=='N':continue
  n=N[r['task']]
  pairs.append(dict(**r,base=n['path'],both=n['ok']*r['ok'],win=int(n['ok'] and r['ok'] and r['tokens']<n['tokens'] and r['api']<n['api']),**{'d_'+k:r[k]-n[k] for k in ['ok','tokens','api','wall']}))
 save('pairs',pairs)
 for g in sorted(set(x['group'] for x in runs)):
  R=[r for r in runs if r['group']==g];W=[x for x in pairs if x['group']==g and x['win']]
  print(g,sum(x['ok'] for x in R),*[round(st.mean(x[k] for x in R),2) for k in ['tokens','api','wall']],len(W),sum(bool(x['started']) for x in W),sum(x['started'] for x in R))
if __name__=='__main__':audit()
