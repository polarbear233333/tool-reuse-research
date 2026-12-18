from pathlib import Path as P
import os,sys,subprocess,json,csv,collections,itertools,ast,re,hashlib
d=P(__file__).resolve().parent
os.chdir(d.parents[1])
sys.dont_write_bytecode=True
sys.path.insert(0,str(d.parent/'04_trigger'))
from events import paths,stream
from trigger import Trigger
from lookup import lookup
import tempfile
cache={}
def source(task,mod):
 assert re.fullmatch(r'[\w.]+',mod) and '..' not in mod
 key=task,mod
 if key not in cache:
  image='docker.1ms.run/swebench/sweb.eval.x86_64.django_1776_django-'+task+':latest'
  r=subprocess.run(['docker','run','--rm','--pull=never','--network=bridge','--read-only','--entrypoint','/bin/cat',image,'/testbed/tests/'+mod.replace('.','/')+'.py'],capture_output=True,timeout=40)
  if r.returncode and b'No such file' not in r.stderr:raise RuntimeError(r.stderr[:120])
  cache[key]=r.stdout
 return cache[key]
def match(task,mod,method):
 raw=source(task,mod)
 if not raw:return 'missing',[]
 with tempfile.TemporaryDirectory(dir=d) as td:
  p=P(td)/'tests'/(mod.replace('.','/')+'.py');p.parent.mkdir(parents=True);p.write_bytes(raw)
  names=lookup(P(td),mod,method)
 return ('empty' if not names else 'fuzzy' if not names[0].endswith('.'+method) else 'unique' if len(names)==1 else 'multiple'),names
def main():
 rows=[]
 for p in paths():
  rid=p.parent.name
  if 'django-' not in rid:continue
  gate=Trigger('django/django',True)
  turns={i:[(c,o) for _,c,o in g] for i,g in itertools.groupby(stream(json.loads(p.read_bytes())['messages']),lambda x:x[0])}
  for i,pairs in turns.items():
   hint=gate.decide(pairs)['hint']
   if not hint:continue
   mod,m=hint.split()[-2:];task=rid.split('-')[-1]
   status,names=match(task,mod,m)
   later=[];prev=False;origin='native'
   if any('reuse ' in c and '_FailedTest' in v for c,v in pairs):origin='reuse'
   for j,seq in turns.items():
    cmd=' '.join(c for c,v in seq)
    if j<=i:
     if any(('class '+n.split('.')[-2]+'(' in v and 'def '+m+'(' in v) or n in v for c,v in seq for n in names[:1]):prev=True
    elif j<=i+4:
     if any(n in cmd for n in names[:1]):later.append('exact@'+str(j))
     elif (mod.replace('.','/')+'.py' in cmd or m in cmd or mod in cmd) and re.search(r'grep|discover|sed |class |rg |cat ',cmd):later.append('lookup@'+str(j))
   rows.append([rid,i,mod,m,status,len(names),origin,prev,';'.join(later),hashlib.sha256(source(task,mod)).hexdigest()])
 with (d/'trigger42.csv').open('x') as f:
  w=csv.writer(f);w.writerow('run turn module method match count origin prior_possible next4 source_sha'.split());w.writerows(rows)
 print(collections.Counter(r[4] for r in rows),collections.Counter(r[6] for r in rows))
 for r in rows:print(r[0][-5:],r[1],*r[4:9])
if __name__=='__main__':main()
