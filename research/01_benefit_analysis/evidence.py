from inspect_cases import *
E=[];I=[];checks=[];groups=[];P=rows('pairs')
for b in '12':
 p=root/'scheme3_offline_rerun_20261207/variants/BASE/campaign/three_iteration_v1'/('batch_0'+b)/'tracking60/jobs.jsonl'
 job=json.loads(p.read_text().splitlines()[0]);lib=Path(job['library_path'])
 print(lib,sha(lib.read_bytes())==job['library_sha256'])
 for s in read(lib)['scripts']:
  I.append(dict(batch=b,id=s['script_id'],status=s['status'],manifest=str(lib.relative_to(root)),file=s['source_file'],digest=s['sha256'],verified=sha((lib.parent/s['source_file']).read_bytes())==s['sha256']))
for x in R:
 g=x['group'];task=x['task'];p=root/x['path']
 t=read(p/'trajectory.json')
 data=list(turns(t))
 ids={m.group():j for j,(_,cs,out,u) in enumerate(data,1) for o in out for m in re.finditer('[0-9a-f]{32}',o)}
 es=[json.loads(l) for l in (p/'events.jsonl').read_text().splitlines()]
 starts={e['request_id']:e for e in es if e['kind']=='execution_started'}
 for e in es:
  if e['kind']!='execution_finished':continue
  rid=e['request_id'];a=starts[rid];j=ids.get(rid)
  E.append(dict(group=g,task=task,turn=j,id=e['script_id'],kind=a['reuse_kind'],covered=e.get('covered'),success=e['success'],request=rid,seconds=e.get('seconds'),chars=e.get('output_chars'),path=x['path']))
 if any(y['task']==task and y['group']==g and y['win']=='1' for y in P) and len(g)==2 and not starts:
  cmds=[(j,q) for j,(_,cs,os,u) in enumerate(data,1) for q in cs]
  checks.append(dict(group=g,task=task,markers=' '.join(str(j) for j,q in cmds if re.search('reuse[ _-]+(source|copy|run)|reuse-copies|REUSE_INPUT|reuse_assets|entry[.]py',q)),writes=' '.join(str(j) for j,q in cmds if re.search('cat *>[ >]*|write_text|<<',q)),path=x['path']))
save('execution',E);save('unmarked',checks)
print('events',len(E),c.Counter((e['kind'],e['success'],e['covered']) for e in E),'unlinked',sum(not e['turn'] for e in E))
print('manual',[(x['group'],x['task'],x['markers']) for x in checks if x['markers']])
for s in I:
 A=[e for e in E if e['id']==s['id'] and e['group'][1]==s['batch']]
 s.update(n=len(A),modified=sum(e['kind']=='modified' for e in A),uncovered=sum(e['covered']==False for e in A),errors=sum(not e['success'] for e in A),runs=len(set((e['task'],e['group']) for e in A)))
save('library',I)
for h in ['pattern','without']:
 for flag in [True,False]:
  X=[x for x in P if (len(x['group'])==2)==(h=='pattern') and bool(int(x['started']))==flag]
  print(h,flag,len(X),*[sum(int(x[k]) for x in X) for k in ['ok','both','win','started','reuse']],*[round(st.median(float(x[k]) for x in X),1) for k in ['d_tokens','d_api','d_wall']])
for g in sorted(set(x['group'] for x in R)):
 X=[x for x in R if x['group']==g];Y=[x for x in P if x['group']==g]
 groups.append(dict(group=g,n=len(X),ok=sum(int(x['ok']) for x in X),**{k:round(st.mean(float(x[k]) for x in X),3) for k in ['tokens','api','wall','inp','gen']},gain=sum(x['d_ok']=='1' for x in Y),loss=sum(x['d_ok']=='-1' for x in Y),win=sum(int(x['win']) for x in Y),triple=sum(x['win']=='1' and float(x['d_wall'])<0 for x in Y)))
save('summary',groups)
