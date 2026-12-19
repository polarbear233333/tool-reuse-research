"""Authorized R2/R3: permute only after the frozen verifier passes."""
import dispatch4 as d
import random,secrets,fcntl,sys,os
M=d.M
base=M/'runs/oracle_b09_v1'
plan=M/'repeat_schedule.json'
verify=d.verify
def main():
 os.umask(0o077)
 with (M/'.oracle.lock').open('a') as mutex:
  fcntl.flock(mutex,fcntl.LOCK_EX|fcntl.LOCK_NB)
  jobs=verify()
  review=d.read(base/'release.json')
  config=d.release(review,jobs)
  assert all(d.read(f/'record.json')['config_hash']==config for f in d.attempts(base))
  if not plan.exists():
   seed=secrets.randbits(48)
   rng=random.Random(seed)
   order={}
   for rep in ['2','3']:
    cells=list(jobs)
    while True:
     rng.shuffle(cells)
     if all(a['arm']!=b['arm'] and a['id']!=b['id'] for a,b in zip(cells,cells[1:])):break
    order[rep]=[x['run_id'] for x in cells]
   d.save(plan,dict(seed=seed,order=order))
  schedule=d.read(plan)
  for rep in ['2','3']:
   dest=base.with_name(base.name+'_r'+rep)
   assert not dest.exists()
   order=schedule['order'][rep]
   assert sorted(order)==sorted(j['run_id'] for j in jobs)
   d.verify=lambda:sorted(verify(),key=lambda j:order.index(j['run_id']))
   release=dict(review,scope=dest.name+' only; authorized repeat and protocol retries',schedule=schedule)
   d.formal(dest,release)
   assert len(d.attempts(dest))==16 and all(d.read(f/'record.json')['status']!='infra' for f in d.attempts(dest))
if __name__=='__main__':main()

