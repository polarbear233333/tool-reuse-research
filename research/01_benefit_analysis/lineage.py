from phase2 import *
from collections import defaultdict
def desc(q):
 t=read(V/'runs'/q['run_id']/'trajectory.json')
 return t['messages'][1]['content'].split('<pr_description>')[1].split('</pr_description>')[0].strip()
scripts={s['script_id']:s for s in L['scripts']}
def closure(sid,seen):
 if sid in seen:return
 seen.add(sid)
 for p in scripts[sid]['parent_ids']:closure(p,seen)
def words(s):return re.findall('[a-zA-Z_][a-zA-Z_0-9]+',s.lower())
def grams(s):
 w=words(s);return {' '.join(w[i:i+9]) for i in range(len(w)-8)}
if __name__=='__main__':
 F=read(M.parent/'freeze.json')
 assert all(q['library_sha256']==sha(M.read_bytes())==F['manifest_sha256'] for q in J)
 for f,h in F['artifact_sha256'].items():assert sha((M.parent/f).read_bytes())==h,f
 G=[];src=set();anc=set();pats=set()
 for sid,s in scripts.items():
  if s['status']!='executable':continue
  ids=set();closure(sid,ids)
  direct=set(s['source_task_ids'])
  inherited={v for a in ids for v in scripts[a]['source_task_ids']}|{e['task_id'] for a in ids for e in scripts[a]['evidence'] if e.get('task_id')}
  src.update(direct);anc.update(inherited)
  G.append(dict(id=sid,entry=s['source_file'],source=sorted(direct),parents=sorted(ids-{sid}),lineage=sorted(inherited)))
 save('b08_lineage',G)
 pats={e['task_id'] for p in L['patterns'] for e in p['evidence'] if e.get('task_id')}
 docs={q['task_id']:desc(q) for q in J}
 index=defaultdict(set)
 for task,d in docs.items():
  for gram in grams(d):index[gram].add(task)
 hits=defaultdict(set);matches=defaultdict(set);inv=[]
 files=[p for p in M.parent.rglob('*') if p.is_file()]+[M.parent.parent/f for f in ['conditions.json','shared_capabilities.json']]
 for p in files:
  raw=p.read_bytes();rel=str(p.relative_to(M.parent.parent));txt=raw.decode('utf8');inv.append(dict(file=rel,sha256=sha(raw),bytes=len(raw)))
  for g in grams(txt):
   if g in index:
    for task in index[g]:matches[task].add((rel,g))
  for task in docs:
   repo,num=task.rsplit('-',1)
   if re.search(r'(?<![0-9a-f])'+num+r'(?![0-9a-f])',txt,re.I) or task in rel:hits[task].add(rel)
 save('b08_inventory',inv)
 B=[]
 for task,d in docs.items():
  B.append(dict(task=task,description_sha=sha(d.encode()),direct=task in src,ancestry=task in anc,pattern=task in pats,id_files=sorted(hits[task]),ngram_hits=len(matches[task]),samples=sorted(matches[task])[:4]))
  if hits[task] or matches[task]:print(task,len(hits[task]),sorted(hits[task])[:2],len(matches[task]),sorted(matches[task])[:1])
 save('b09_overlap',B)
 print(len(files),len(F['artifact_sha256']),len(G),len(src),len(anc),len(pats),set(docs)&(src|anc|pats))
