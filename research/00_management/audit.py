from pathlib import Path as P
import hashlib,json,statistics,collections,subprocess
root=P(__file__).resolve().parents[2]
o=root/'scheme3_offline_rerun_20261207'
read=lambda p:json.loads(p.read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
ids={}
for name in ['tracking60','final80']:
 p=root/f'budget_recovery_v2_20261123/datasets/{name}.json'
 ids[name]={r['instance_id'] for r in read(p)}
 print(name,len(ids[name]),sha(p.read_bytes()))
s=root/'script_reuse_restart_20261118'
for b in ['08','09']:
 p=s/f'campaign/three_iteration_v1/batch_{b}/development.jobs.jsonl'
 ids[b]={json.loads(l)['task_id'] for l in p.read_text().splitlines()}
 print('dev',b,len(ids[b]),sha(p.read_bytes()))
for k,v in ids.items():print(k,'overlap',[(l,len(v&w)) for l,w in ids.items() if l!=k])
for b in ['08','09']:
 p=s/f'library/variants/iteration_b{b}_v1/original/manifest.json'
 d=read(p)
 bad=[r['script_id'] for r in d['scripts'] if sha((p.parent/r['source_file']).read_bytes())!=r['sha256']]
 src={i for r in d['scripts'] for i in r['source_task_ids']}|{e.get('task_id') for r in d['patterns'] for e in r['evidence']}
 print('lib',b,sha(p.read_bytes()),len(d['scripts']),len(d['patterns']),'bad',len(bad),'source overlap',[(k,len(v&src)) for k,v in ids.items()])
imgs=set(subprocess.check_output(['docker','image','ls','--format','{{.Repository}}:{{.Tag}}'],text=True).splitlines())
for k,v in ids.items():print('images',k,sum('docker.1ms.run/swebench/sweb.eval.x86_64.'+i.replace('__','_1776_').lower()+':latest' in imgs for i in v))
scores={}
for p in o.glob('variants/*/campaign/*/*/*/official_by_run_id.json'):scores.update(read(p)['by_run_id'])
groups=collections.defaultdict(dict)
for r in read(o/'OFFLINE_RESULTS.json')['runs']:
 if not r['completed']:continue
 rid=r['run_id'];p=o/'variants'/r['variant']/'runs'/rid
 raw=(p/'trajectory.json').read_bytes()
 assert sha(raw)==r['trajectory_sha256']
 t=json.loads(raw);info=t['info'];a=scores[rid]
 assert not a['error'] and a['resolved']==r['resolved'] and a['patch_sha256']==sha((info.get('submission') or '').encode())
 assert '--network=none' in info['config']['environment']['run_args']
 u=[m['extra']['response']['usage'] for m in t['messages'] if m.get('extra',{}).get('response')]
 n=sum(x['prompt_tokens']+x['completion_tokens'] for x in u)
 api=info['model_stats']['api_calls']
 assert (n,api)==(r['observed']['total'],r['observed']['api'])
 ev=p/'events.jsonl'
 runs=[e['script_id'] for e in map(json.loads,ev.read_text().splitlines()) if e['kind']=='execution_finished'] if ev.exists() else []
 assert len(runs)==r['events']['executions']
 groups[r['variant']+str(r['batch'])+r['group']][r['task_id']]=(a['resolved'],n,api,r['observed']['seconds'],runs)
base=groups['SHARED0none']
for k,g in sorted(groups.items()):
 assert set(g)==set(base)==ids['tracking60']
 wins=[i for i,(ok,n,a,_,_) in g.items() if ok and base[i][0] and n<base[i][1] and a<base[i][2]]
 print(k,sum(x[0] for x in g.values()),*[round(statistics.mean(x[j] for x in g.values()),2) for j in [1,2,3]],'wins',len(wins),'exec',sum(bool(x[4]) for x in g.values()))
 if 'with_patterns' in k:
  for i in wins:
   if g[i][4]:print(i,collections.Counter(g[i][4]))

