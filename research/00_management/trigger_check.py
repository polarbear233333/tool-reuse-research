import sys,itertools,collections,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
d=Path(__file__).resolve().parents[1]/'04_trigger'
sys.path.insert(0,str(d))
from trigger import Trigger
from events import paths,stream
for name in ('trigger.py','events.py','lookup.py'):
 print(name,hashlib.sha256((d/name).read_bytes()).hexdigest())
counts=collections.Counter()
for p in paths():
 if 'django-' not in p.parent.name:continue
 rule=Trigger('django/django',True)
 k=p.parts[-6]
 counts[k,'files']+=1
 for turn,g in itertools.groupby(stream(json.loads(p.read_bytes())['messages']),lambda x:x[0]):
  a=rule.decide([(c,out) for _,c,out in g])
  counts[k,a['reason']]+=1
print(counts)
