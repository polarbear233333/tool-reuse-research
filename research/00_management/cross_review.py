from pathlib import Path as P
import csv,json,os,sys,collections,hashlib,re
d=P(__file__).resolve().parent
os.chdir(d.parents[1])
read=lambda p:json.loads(P(p).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
sys.dont_write_bytecode=True
p=P('research/04_trigger')
sys.path.insert(0,str(p))
from events import stream
from trigger import Trigger
rows=lambda f:list(csv.DictReader(open(f,encoding='utf-8-sig')))
labels=[x.split('|')[1] for x in (p/'labels.tsv').read_text().splitlines()]
proof=list(map(json.loads,(p/'proof.jsonl').read_text().splitlines()))
matches=rows(d/'trigger42.csv')
assert len(labels)==len(proof)==len(matches)==42
for z,x,y in zip(labels,proof,matches):
 f=P(x['path']);assert sha(f.read_bytes())==x['hash'] and y['run']==f.parent.name
 ms=read(f)['messages'];t=x['turn']
 end=next((i for i,m in enumerate(ms) if m['role']=='assistant' and sum(q['role']=='assistant' for q in ms[:i])==t),len(ms))
 assert sha(json.dumps(ms[:end],ensure_ascii=False).encode())==x['prefix']
 gate=Trigger('django/django',True);by=collections.defaultdict(list)
 for k,c,v in stream(ms[:end]):by[k].append((c,v))
 for seq in by.values():a=gate.decide(seq)
 assert a['hint'].split()[-2:]==[y['module'],y['method']]
print('prefix',len(proof),'labels',collections.Counter(labels))
r=P('research/01_benefit_analysis')
R=rows(r/'requests16.csv')
for x in R:
 f=P(x['path']);es=list(map(json.loads,(f/'events.jsonl').read_text().splitlines()))
 starts=[e for e in es if e['kind']=='execution_started' and e['request_id']==x['request_id']]
 assert len(starts)==1 and starts[0]['reuse_kind']==x['kind']
assert {x['case'] for x in rows(r/'review34.csv')}=={x['arm']+'-'+x['task'].split('-')[-1] for x in rows(d/'noexec34.csv')}
print('executions',collections.Counter(x['form'] for x in R),'unmarked',collections.Counter(x['classification'] for x in rows(r/'review34.csv')))
pilot=P('research/02_oracle/pilot4data')
lock=read(pilot/'lock.json')
assert all(sha(P(k).read_bytes())==v for k,v in lock.items())
print('lock',sha((pilot/'lock.json').read_bytes()),len(lock))
cand=read(r/'candidates.json');hold=read(r/'reserved12.json')
dev={x['task_id'] for x in cand+hold}
assert len(dev)==20 and dev=={json.loads(l)['task_id'] for l in P('script_reuse_restart_20261118/campaign/three_iteration_v1/batch_09/development.jobs.jsonl').read_text().splitlines()}
lib=P('script_reuse_restart_20261118/library/variants/iteration_b08_v1/original')
m=read(lib/'manifest.json');idx={x['script_id']:x for x in m['scripts']}
miss=set();seen=set()
def visit(k):
 if k in seen:return
 seen.add(k)
 if k not in idx:miss.add(k);return
 x=idx[k]
 assert not dev.intersection(x['source_task_ids'])
 for k in x['parent_ids']:visit(k)
for k,x in idx.items():
 if x['status']=='executable':visit(k)
print('ancestor ids',len(seen),'unresolved',len(miss))
words=lambda s:re.findall('[a-z0-9_]+',s.lower())
def grams(s):
 w=words(s);return {tuple(w[i:i+12]) for i in range(len(w)-11)}
g=set()
for p in [lib/'manifest.json',lib.parent/'shared_capabilities.json',*lib.rglob('*.py')]:g.update(grams(p.read_text()))
for x in cand+hold:
 s=read(x['trajectory'])['messages'][1]['content'].split('</pr_description>')[0].split('following PR description:')[-1]
 if grams(s)&g:print('text overlap',x['task_id'],len(grams(s)&g))
for x in cand:
 p=pilot/(x['id']+'.json')
 if not p.exists():continue
 z=read(p)
 assert z['task_id']==x['task_id'] and z['trace_sha']==sha(P(x['trajectory']).read_bytes())
 print(x['id'],z['task_id'],z['order'],z['source_tasks'])

