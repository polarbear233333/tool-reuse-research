from pathlib import Path as P
import csv,hashlib,json,collections,re,os
m=P(__file__).resolve().parent
os.chdir(m.parents[1])
dirs=[P(d) for d in ["research/01_benefit_analysis/large_scale_study","research/02_oracle/behavior_study","research/03_multi_step/experience_allocation","research/04_trigger/literature_review"]]
read=lambda p:json.loads(P(p).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
def rows(p):return csv.DictReader(p.open(encoding='utf-8-sig'))
src={r['source_id']:r for r in rows(m/'inventory_local.csv') if r['sha256']}
a,b,c,d=dirs
x={r['source_id']:r for r in rows(a/'runs.csv')}
hist={k for k,r in src.items() if r['kind']=='trajectory'}
print('keys',len(x),len(set(x)^set(src)),len(hist^{r['source_id'] for r in rows(b/'index.csv')}),len(hist^{r['source_id'] for r in rows(c/'runs.csv')}))
print('v1',collections.Counter((r['identity'],r.get('valid')) for r in x.values()))
print('token sample',collections.Counter(str(x[r['source_id']]['tokens'])==r['usage_total'] for r in rows(m/'identity_sample.csv') if r['missing']=='False'))
sp=list(rows(a/'sim_pairs.csv'))
scripts={(s['source_id'],s['idx']):s for s in rows(a/'scripts.csv')}
print('pairs, sources, exact, marked',len(sp),len({s['source_id'] for s in sp}),sum(r['body_sha']==scripts[r['source_id'],r['prev']]['body_sha'] for r in sp),sum(r['param_like']=='1' for r in sp))
def sample(seq):return sorted(seq,key=lambda x:sha(str(x).encode()))[:30]
res=collections.Counter()
for r in sample(sp):
 key=r['source_id'];ms=read(src[key]['relpath'])['messages']
 sets=[]
 for s in [r,scripts[key,r['prev']]]:
  cmds=ms[int(s['msg'])]['extra']['actions']
  hits=[w[2] for z in cmds for w in re.finditer(r"""<<-?\s*['"]?(\w+)['"]?[^\n]*\n(.*?)^\1\s*$|python[\d.]*\s+-c\s+(['"])(.*?)\3""",z['command'],re.S|re.M) if w[2] and sha(w[2].encode())==s['body_sha']]
  if hits:sets.append({l.strip() for l in hits[0].splitlines() if l.strip() and not l.strip().startswith('#')})
 if len(sets)==2:res[round(len(sets[0]&sets[1])/len(sets[0]|sets[1]),5)==float(r['jac'])]+=1
 else:res['not_heredoc']+=1
print('heredoc sample',res)
texts=read(b/'texts.json')
ex=list(rows(b/'exposures.csv'))
print('display',collections.Counter(r['display'] for r in ex))
print('visible sample',collections.Counter(texts[r['text_key']] in read(src[r['source_id']]['relpath'])['messages'][int(r['msg0'])]['content'] for r in sample([x for x in ex if x['text_key'] in texts])))
ad=list(rows(c/'adaptations.csv'))
print('adaptations, paths, distinct parent-child, entry_only, verified',len(ad),len({r['source_id'] for r in ad}),len({(r['parent'],r['child']) for r in ad}),sum(r['entry_only']=='True' for r in ad),sum(r['verified']=='True' for r in ad))
for r in sample(ad):
 q=read(r['path']);h={n:sha(v.encode()) for n,v in q['package'].items()}
 assert h==q['package_hashes'] and sha(json.dumps(h,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode())==r['child']
print('verified sample',30)

