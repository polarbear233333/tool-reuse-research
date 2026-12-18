from inspect_cases import *
V=root/'script_reuse_restart_20261118'
J=[json.loads(l) for l in (V/'campaign/three_iteration_v1/batch_09/development.jobs.jsonl').read_text().splitlines()]
M=Path(J[0]['library_path']);L=read(M)
P=rows('pairs')
W=[x for x in P if len(x['group'])==2 and x['win']=='1']
def path(x):return root/x['path']
def events(x):return list(map(json.loads,(path(x)/'events.jsonl').read_text().splitlines()))
def tag(x):return x['group']+'-'+x['task'].split('-')[-1]
import difflib
facts={
'B1-10323':{11:'JSON失败→12手跑，13查解释器，14入口手跑',15:'首次正式适配返回→16扩大矩阵',16:'3/5失败→17改源码',18:'1/6失败→19查解析器；非立即修复',37:'6/6过→38转端到端构建'},
'G1-10323':{25:'2/4失败→26改代码',27:'5/5过，同轮40项pytest→28查边界'},
'G2-7277':{13:'路径、runpy及单测通过→14撤补丁',15:'原版丢哨兵→16恢复',19:'2 passed但未覆盖→20扩大；非依赖证明',20:'9 passed→21再验，非因果',21:'再查哨兵→22审diff'},
'G2-25102':{52:'选other/cat→53改选择探针',54:'small/cat保持→55明确确认并加helper',56:'映射/列表等→57明确确认并跑套件',62:'合批复验→63审diff，未证逐项采纳'}}
prep={'B1-10323':[6,7,8,9,10,12,13,14],'G1-10323':[4,5,22,23,24],'G2-7277':[4,5,6,7,9,10,11,12],'G2-25102':[12,28,48,49,50,51,53,55]}
def deep():
 A=[];C=[];D=[];cost=[];out=Path('diffs');out.mkdir(exist_ok=True)
 ids={x['scripts'].split()[0] for x in W if int(x['started'])}
 for x in P:
  name=tag(x);focus=name in facts
  if not int(x['started']):continue
  if not focus and not (int(x['d_tokens'])>0 or int(x['d_api'])>0 or float(x['d_wall'])>0 or x['ok']=='0'):continue
  p=path(x);t=read(p/'trajectory.json');T=list(turns(t));ms=t['messages'];es=events(x)
  if focus:
   for j in sorted(set(prep[name])|set(facts[name])):
    i,cs,os,u=T[j-1]
    cost.append(dict(case=name,turn=j,stage='执行' if j in facts[name] else '准备或排错',commands=len(cs),tokens=u['prompt_tokens']+u['completion_tokens'],output_chars=sum(map(len,os)),msg=i,cmd_sha=sha(json.dumps(cs).encode())))
  for k,e in enumerate(es):
   if e['kind']!='execution_started':continue
   rid=e['request_id'];sid=e['script_id']
   end,=[z for z in es[k+1:] if z['kind']=='execution_finished' and z['request_id']==rid]
   matches=[]
   for j,(i,cs,os,u) in enumerate(T,1):
    for m in ms[i+1:i+1+len(cs)]:
     if m['role']!='tool':continue
     try:r=json.loads(m['extra']['raw_output'])
     except:continue
     if isinstance(r,dict) and r.get('request_id')==rid:
      q,=[a['command'] for a in ms[i]['extra']['actions'] if a['tool_call_id']==m['tool_call_id']]
      matches.append((j,i,m['tool_call_id'],q,r))
   row=dict(case=name,task_id=x['task'],run_id=p.name,path=x['path'],trace_sha=x['sha256'],snapshot_sha=sha((p/'snapshot.json').read_bytes()),script=sid,request_id=rid,kind=e['reuse_kind'],success=end['success'],covered=end.get('covered'),seconds=end['seconds'],turn=matches[0][0] if len(matches)==1 else None,matched_parent=sid in ids,ok=x['ok'],d_ok=x['d_ok'],d_tokens=x['d_tokens'],d_api=x['d_api'],d_wall=x['d_wall'])
   if not focus:
    C.append(row);continue
   (j,i,tc,q,r),=matches
   assert es[k-1]['kind'] in ('call_attempt','adapted_package_loaded') and end['script_id']==sid
   mod=e['reuse_kind']=='modified';a=e.get('adaptation');artifact=''
   assert es[k-1-int(mod)]['request_id']==rid
   if mod:
    assert es[k-1]['kind']=='adapted_package_loaded' and es[k-1]['artifact_sha256']==a['artifact_sha256']
    f=p/a['artifact'];artifact=f.stem;assert sha(f.read_bytes())==a['artifact_sha256']
    pack=read(f)
    b=next(z for z in rows('library') if z['id']==sid and z['batch']==x['group'][1])
    for key,code in pack['package'].items():
     source=(root/b['manifest']).parent/(b['file'] if key=='entry.py' else key)
     assert sha(source.read_bytes())==pack['parent_package_hashes'][key] and sha(code.encode())==pack['package_hashes'][key]
     if key not in pack['changed_files']:continue
     diff=list(difflib.unified_diff(source.read_text().splitlines(True),code.splitlines(True),'original/'+key,'adapted/'+key))
     target=out/(artifact[:12]+'_'+Path(key).name+'.diff')
     target.write_text(''.join(diff))
     D.append(dict(package=artifact,source=str(source.relative_to(root)),old_sha=sha(source.read_bytes()),new_sha=sha(code.encode()),diff=str(target),added=sum(l.startswith('+') for l in diff[2:]),deleted=sum(l.startswith('-') for l in diff[2:])))
   A.append(dict(**row,tool_call_id=tc,msg=i,artifact=artifact,load_event=es[k-1]['event_id'] if mod else '',start=e['event_id'],finish=end['event_id'],cmd_sha=sha(q.encode()),form=('直接执行' if not mod else '基本完全重写' if name=='G2-25102' else '借用模板重新编写'),evidence=facts[name][j],result=str(r['result'])[:250]))
 assert len(A)==16 and len(set(z['request_id'] for z in A))==16 and sum(bool(z['artifact']) for z in A)==15
 save('requests16',A);save('cost_windows',cost);save('changes',list({z['diff']:z for z in D}.values()));save('controls',C)
 for n in facts:print(n,[(h,sum(z['tokens'] for z in cost if z['case']==n and z['stage']==h)) for h in ['准备或排错','执行']])
 print(len(C),sum(not z['turn'] for z in C))
if __name__=='__main__':deep()
