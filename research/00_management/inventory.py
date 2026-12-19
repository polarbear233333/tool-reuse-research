"""Local identity spine; no transcript parsing. Run at repository root."""
from pathlib import Path as P
import csv,collections,hashlib,json,os,re
M=P(__file__).resolve().parent
os.chdir(M.parents[1])
hold={json.loads(l)['task_id'] for l in P('script_reuse_restart_20261118/campaign/three_iteration_v1/batch_09/final80/jobs.jsonl').read_text().splitlines()}
assert len(hold)==80
norm=lambda s:re.sub('[^a-z0-9]','',s.lower())
ban=re.compile('|'.join(map(norm,hold)))
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(524288),b''):h.update(b)
 return h.hexdigest()
def get(p):
 if not p.exists():return {}
 try:
  x=json.loads(p.read_bytes())
  return x if isinstance(x,dict) else {}
 except Exception:return {}
rows=[];skip=collections.Counter()
for path,ds,fs in os.walk('.'):
 ds.sort()
 for d in ds[:]:
  if d.startswith('.') or d in ('node_modules','__pycache__'):ds.remove(d)
  elif re.search(r'final.?80|holdout|held.?out|final.?test',d,re.I) or ban.search(norm(d)):
   skip[P(path,d).parts[0]]+=1;ds.remove(d)
 p=P(path)
 if not p.parts:continue
 family=p.parts[0]
 for n in sorted(fs):
  if n=='trajectory.json':kind='trajectory'
  elif n=='events.json' and 'oracle_b09_v1' in path and 'attempts' in p.parts:kind='oracle'
  elif family=='research':continue
  elif n=='snapshot.json' and 'trajectory.json' not in fs and 'runs' in path:kind='snapshot_only'
  elif n.endswith(('.json','.jsonl')) and re.search('strong_reviews|revision|generation|strong_review|reviewed_source|review\\.json$|weak_sources|review_attempt|curation|behavior_patterns|manifest.json|reviewed_behavior|strong_checkpoint',path+'/'+n,re.I):kind='provenance'
  elif n.endswith(('.json','.jsonl')) and re.search('results|jobs|plan|reports|summary|assessment|response|artifact_lineage',n,re.I):kind='index'
  else:continue
  f=p/n
  if f.is_symlink() or ban.search(norm(n)) or re.search('final.?80|holdout|held.?out',n,re.I):continue
  snap=get(p/('record.json' if kind=='oracle' else 'snapshot.json')) if kind in ('trajectory','oracle','snapshot_only') else {}
  tid=snap.get('task_id','')
  if tid in hold:skip[family]+=1;continue
  elig='metadata_only';sha='';net='';sig=''
  if kind in ('trajectory','oracle'):
   elig='quarantine'
   if tid and '__' in tid:
    elig='identity_only'
    sha=digest(f)
    cfg=p/'agent.yaml'
    if cfg.exists():
     s=cfg.read_text(errors='replace')
     sig=digest(cfg)
     modes=set(re.findall(r'--network[= ]+([\w-]+)',s))
     net=next(iter(modes)) if len(modes)==1 else ''
    if kind=='oracle':net=snap['network'];sig=snap['config_hash']
  batch=re.search(r'(?:^|[/_-])(?:b|batch_?)(\d{2})(?=[/_-]|$)',str(f),re.I)
  v=re.search(r'(?:/|-)([RVF]\d\d)(?:/|-)',str(f),re.I)
  rows.append(dict(source_id=hashlib.sha256(str(f).encode()).hexdigest(),relpath=str(f),family=family,kind=kind,run_id=snap.get('run_id',''),task_id=tid,arm=snap.get('arm',''),model=snap.get('model','') if isinstance(snap.get('model',''),str) else '',status=snap.get('status',''),network=net,batch=batch[1] if batch else '',variant=v[1].upper() if v else '',sha256=sha,config_sha=sig,eligibility=elig,bytes=f.stat().st_size))
def write(name,rows):
 with (M/name).open('w',newline='') as out:
  w=csv.DictWriter(out,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
assert len(set(x['source_id'] for x in rows))==len(rows)
write('inventory_local.csv',rows)
out=[]
for g in sorted(set(r['family'] for r in rows))+['ALL']:
 a=[r for r in rows if g in (r['family'],'ALL')]
 t=[x for x in a if x['kind'] in ('trajectory','oracle')]
 b=[x for x in t if x['sha256']]
 out.append(dict(family=g,paths=len(t),identified=len(b),distinct_sha=len(set(x['sha256'] for x in b)),tasks=len(set(x['task_id'] for x in b)),network_none=sum(x['network']=='none' for x in b),bridge=sum(x['network']=='bridge' for x in b),unknown_network=sum(not x['network'] for x in b),**{k:sum(x['kind']==k for x in a) for k in ['provenance','index','snapshot_only']}))
write('inventory_summary.csv',out)
print(out[-1])

