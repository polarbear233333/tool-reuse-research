from pathlib import Path as P
import json,hashlib,collections,datetime,os
os.chdir(P(__file__).resolve().parents[2])
read=lambda p:json.loads(P(p).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
pr=P("pr_recovery_and_fusion_20261208")
R=read(pr/'reports/METHODS_PR_CORRECTED.json')['rows']
R.sort(key=lambda r:-r['original_correct'])

d=read(pr/'reports/RESULTS.json')
O=read(pr/'OFFICIAL.json')
rep={x['source']:x for r in R for x in r['runs'] if x['replaced']}
attempts=[x for x in d['all_attempts'] if x['variant']=='PR']
runs=[x for x in d['runs'] if x['variant']=='PR']
assert len(rep)==len(runs)==511
for x in runs:
 a=O[x['run_id']];t=read(P(x['run_dir'])/'trajectory.json')
 assert a['patch_sha256']==sha((t['info'].get('submission') or '').encode()) and not a['error'] and a['resolved']==x['official_resolved']
print('PR unique transitions',collections.Counter((x['old_resolved'],x['new_resolved']) for x in rep.values()))
def cost(g):
 g=list(g);return [len(g)]+[round(sum(x[k] for x in g),2) for k in ('total','api','seconds')]
print('original, effective reruns, all reruns',cost(x['original_metrics'] for x in rep.values()),cost(x['metrics'] for x in runs),cost(attempts))
print('F00-03',[(v,sum(x['official_resolved'] for x in d['runs'] if x['variant']==v)) for v in ['F00','F01','F02','F03']])
print('cells',len(R),'pending',sum(x['pending'] for x in R))
for r in R[:4]:
 root=P(r['runs'][0]['source']).parents[2]
 official=read(root/f"campaign/three_iteration_v1/batch_{r['batch']:02d}/tracking60/official_by_run_id.json")['by_run_id']
 dates=[];configs=set()
 for x in r['runs']:
  p=P(x['source']);t=read(p);s=read(p.parent/'snapshot.json');a=official[p.parent.name]
  assert not a['error'] and a['resolved']==x['old_resolved'] and a['patch_sha256']==sha((t['info'].get('submission') or '').encode())
  c=t['info']['config'];m=c['model'];e=c['environment'];ag=c['agent']
  lib=P(e['reuse_library_path']);dates.append(s['started_utc'])
  assert sha(lib.read_bytes())==s['library_sha256']
  configs.add((m['model_name'],tuple((k,v) for k,v in m['model_kwargs'].items() if k in ['temperature','timeout','parallel_tool_calls','drop_params','max_tokens']),ag['step_limit'],ag['cost_limit'],ag['wall_time_limit_seconds'],str(e['run_args']),e['timeout'],e['reuse_retrieval_protocol'],s['library_sha256'],s['harness_runtime_sha256'],sha(ag['system_template'].encode()),a['harness_commit']))
 print(r['method'],r['batch'],r['group'],r['original_correct'],r['updated_correct'],r['replaced'],[datetime.datetime.fromtimestamp(i,datetime.timezone.utc).isoformat() for i in (min(dates),max(dates))])
 print(lib.relative_to(P.cwd()),s['library_entry_count'],s['available_behavior_patterns'],len(configs),next(iter(configs)))
 print('root freeze',sha((root/'EXECUTION_FREEZE.json').read_bytes()),'runtime',sha((root/'harness/runtime.py').read_bytes()))
 print('old, corrected, extra attempts',cost(x['original_metrics'] for x in r['runs']),cost(x['updated_metrics'] for x in r['runs']),cost(y for y in attempts if y['original_run_id'] in {z['original_run_id'] for z in runs if z['run_dir'] in {i['new_run_dir'] for i in r['runs']}}))

