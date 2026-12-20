"""Release-independent verification and blocked, balanced diagnostic queue."""
from peer import *
from pipeline import ARMS,CFG
import random,collections as co
def verify():
    lock=load(HERE/'results/pins.json')
    drift=[f for f,h in lock.items() if digest(ROOT/f)!=h]
    sim=rows(HERE/'internal/repeat01/simulation.csv')
    assert len(sim)==54 and all(s['api']=='0' and s['operation_ok']=='True' for s in sim)
    public=rows(HERE/'results/comparison.csv')
    review=rows(two/'evidence_interface/diagnosis.csv')
    assert all(x['strict_pass']=='False' for x in review if x['test'] in ['fence','missing','other_state'])
    print('diagnostic verdicts',co.Counter((x['test'],x['strict_pass']) for x in review))
    history=rows(four/'runtime_intervention/prefix.csv')
    print('prefix',len(history),sum(bool(x['id']) for x in history))
    print('dependencies changed since measured',drift)
    print('formal release: BLOCKED')
    return drift
def plan():
    rng=random.Random(CFG['seed']);order=list(ARMS);rng.shuffle(order)
    total=[]
    for rep in range(3):
        todo=[]
        for j,c in enumerate(('RC01','RC03','RC05')):
            for k in range(6):
                todo.append(dict(case_id=c,rep=rep+1,arm=order[(k+rep+j)%6],attempt=1,
                                 status='diagnostic_only',authorized=False))
        rng.shuffle(todo)
        total+=todo
    assert len(set((x['case_id'],x['rep'],x['arm']) for x in total))==54
    return total
if __name__=='__main__':
    changed=verify()
    print('queue size',len(plan()),'release false')
    if '--export' in sys.argv:
        with (HERE/'diagnostic_queue.json').open('x') as f:json.dump(plan(),f,indent=1)
    if changed:sys.exit(2)
