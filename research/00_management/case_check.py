from pathlib import Path as P
import csv,json,os,hashlib,re,collections,statistics
d=P(__file__).resolve().parent
os.chdir(d.parents[1])
read=lambda p:json.loads(P(p).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
r=P('script_reuse_restart_20261118')
lib=r/'library/variants/iteration_b08_v1'
src=read(lib/'original/manifest.json')
dev={json.loads(l)['task_id'] for l in (r/'campaign/three_iteration_v1/batch_09/development.jobs.jsonl').read_text().splitlines()}
files=[p for p in lib.rglob('*') if p.is_file() and ('original' in p.parts or p.parent==lib)]
hits=collections.defaultdict(list)
for p in files:
 b=p.read_bytes().lower()
 for i in dev:
  if any(k.encode() in b for k in (i,i.replace('__','-'),i.replace('__','_1776_'))):hits[i].append(str(p.relative_to(lib)))
print('files',len(files),'hits',[(k,len(v),v[:2]) for k,v in hits.items()])
print('status',collections.Counter(x['status'] for x in src['scripts']))
for x in src['scripts']:
 if x['script_id'].startswith('django_test_runner__b01_django_test'):
  print(x['script_id'],x['source_task_ids'],x['parent_ids'],x['sha256'])
rows=[]
for a in csv.DictReader(open('research/01_benefit_analysis/pairs.csv',encoding='utf-8-sig')):
 if len(a['group'])!=2 or a['win']!='1':continue
 def get(p):
  t=read(P(p)/'trajectory.json')
  ms=t['messages'];q=[m for m in ms if m.get('extra',{}).get('response')]
  costs=[m['extra']['response']['usage']['total_tokens'] for m in q]
  cmds=[' '.join(y['command'] for y in m['extra'].get('actions',[])) for m in q]
  test=sum(bool(re.search(r'pytest|runtests\.py|unittest',c)) for c in cmds)
  return len(q),sum(costs),test,cmds
 g=a['group'];i=a['task'];n,u,tn,_=get(a['base']);m,v,tm,cmd=get(a['path'])
 assert (v-u,m-n)==(int(a['d_tokens']),int(a['d_api']))
 ev=list(map(json.loads,(P(a['path'])/'events.jsonl').read_text().splitlines()))
 e=collections.Counter(x['kind'] for x in ev)
 if e['execution_finished']:
  mods=[x for x in ev if x['kind']=='adapted_package_loaded']
  for x in mods:assert sha(P(x['artifact']).read_bytes())==x['artifact_sha256']
  print(g,i,'package',[(sha(json.dumps(x['package_hashes'],sort_keys=True).encode())[:10],x['changed_files'][-1]) for x in mods])
  continue
 count=lambda pat:sum(bool(re.search(pat,c)) for c in cmd)
 rows.append([g,i,m-n,v-u,round(float(a['d_wall']),2),round((m-n)*u/n),round(v-m*u/n),tm-tn,count(r'\breuse\s'),count(r'reuse-copies|REUSE_INPUT|reuse_assets|entry\.py'),e['script_copied'],e['source_viewed'],e['patterns_shown']])
with (d/'noexec34.csv').open('x') as f:
 w=csv.writer(f);w.writerow('arm task api_delta token_delta seconds_delta volume_delta per_round_delta test_round_delta reuse_rounds manual_marker copied source patterns'.split());w.writerows(rows)
print(len(rows),len(set(x[1] for x in rows)))
for j in range(2,13):print(j,sum(r[j] for r in rows),sum(r[j]<0 for r in rows),sum(r[j]>0 for r in rows))
print(collections.Counter(x[1] for x in rows).most_common(5))

