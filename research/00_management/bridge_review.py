"""No provider: reference probes and unedited C/D only, ephemeral containers."""
import sys,concurrent.futures as cf
from pathlib import Path
d=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(d.parent/'02_oracle'))
import pilot4 as p
def one(oid):
 c=p.read(p.P/(oid+'.json'));cfg=p.read(p.P/'formal.json')
 assert p.messages(c,'C',cfg)==p.messages(c,'D',cfg)
 states=set();results={}
 for a in 'ABCD':
  with p.clone(c,'bridge') as (cid,state):
   states.add(state)
   env=p.install(cid,c,a)
   before=p.net(cid)
   if a in 'AB':
    got,cmd,out=p.reference(cid,c)
    if a=='A':target=got
    match=got==target
   else:
    rc,out=p.execute(cid,env+'python '+p.SCRIPT,60)
    try:match=p.script_result(c,out,rc)==target
    except (ValueError,KeyError,IndexError,RuntimeError):match=False
   results[a]=(match,p.net(cid)-before)
 return oid,len(states),len(target),results
jobs=p.verify()
print('lock',p.sha((p.P/'lock.json').read_bytes()),flush=True)
with cf.ThreadPoolExecutor(max_workers=2) as pool:
 for result in pool.map(one,sorted(set(x['id'] for x in jobs))):print(result,flush=True)

