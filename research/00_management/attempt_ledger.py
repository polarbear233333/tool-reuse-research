"""Read JSONL, one physical run per row; do not include scoring-only retries."""
import json,sys,collections,math
def summarize(rows):
 ids=set();groups=collections.defaultdict(list)
 for x in rows:
  key=(x['experiment'],x['task'],x['arm'])
  if not x['attempt'] or x['attempt'] in ids:raise ValueError('duplicate/missing attempt')
  ids.add(x['attempt'])
  if x['reason'] not in ('original','infra','direct_adoption'):raise ValueError('reason')
  if x['pr'] not in ('none_observed','search','read','direct','uncertain'):raise ValueError('pr')
  if x['network']!='bridge' or x['guard'] is not False:raise ValueError('protocol')
  if not x['config_hash'] or not x['evidence']:raise ValueError('missing provenance')
  if x['success'] is not None and type(x['success'])!=bool:raise ValueError('outcome')
  for k in ['tokens','api','seconds']:
   v=x[k]
   if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or v<0):raise ValueError(k)
  groups[key].append(x)
 pending=[]
 for key,g in groups.items():
  if [x['reason'] for x in g].count('original')!=1 or g[0]['reason']!='original':raise ValueError('original first')
  if len({x['config_hash'] for x in g})!=1:raise ValueError('config drift')
  repeated=False
  for parent,x in zip(g,g[1:]):
   if x['parent']!=parent['attempt']:raise ValueError('broken chain')
   if x['reason']=='infra' and parent['success'] is not None:raise ValueError('retry of valid result')
   if x['reason']=='direct_adoption':
    if repeated or parent['pr']!='direct' or parent['success'] is None:raise ValueError('invalid PR retry')
    repeated=True
  if g[-1]['success'] is None or (g[-1]['pr']=='direct' and not repeated):pending.append(key)
 def totals(g):
  ans={'n':len(g),'completed':sum(x['success'] is not None for x in g),'passed':sum(x['success'] is True for x in g)}
  for k in ('tokens','api','seconds'):
   ans[k]=sum(x[k] for x in g) if all(x[k] is not None for x in g) else None
   ans[k+'_missing']=sum(x[k] is None for x in g)
  return ans
 out=[]
 for exp,arm in sorted({(e,a) for e,t,a in groups}):
  data=[g for (e,t,a),g in groups.items() if (e,a)==(exp,arm)]
  out.append(dict(experiment=exp,arm=arm,original=totals([g[0] for g in data]),reruns=totals([x for g in data for x in g[1:]]),cumulative=totals([x for g in data for x in g]),last_prespecified=totals([g[-1] for g in data]),repeat_direct=sum(len(g)>1 and g[-1]['pr']=='direct' for g in data)))
 return dict(pending=pending,groups=out)
if __name__=='__main__':
 print(json.dumps(summarize(json.loads(l) for l in sys.stdin if l.strip()),indent=2))

