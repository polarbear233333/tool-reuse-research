"""Trusted synthetic operations only. No shell or provider in this worker."""
import json,sqlite3,sys
from pathlib import Path
from unittest.mock import Mock
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'research/03_multi_step/resource_first'))
from probes import captured,observe

def calls(x):
    def send(items,*,flag=False): pass
    m=Mock()
    for c in x: m(*c["args"],**c["kwargs"])
    return captured(send,m.call_args_list,"items",length=True)

def run(op,args,version):
    data=args['data']
    if op=='query':
        conn=sqlite3.connect(':memory:')
        try:
            def setup():
                conn.execute('create table sample(k text, v integer)')
                conn.executemany('insert into sample values(?,?)',data)
                return len(data)
            def select(_):
                return [list(x) for x in conn.execute('select k,sum(v) from sample group by k order by k')]
            trace=observe(('setup',setup),('query',select,'setup'))
        finally: conn.close()
    elif op=='mock':
        trace=observe(('bind',lambda:calls(data)),
                      ('lengths',lambda r:[x['length'] for x in r['calls']],'bind'))
    elif op=='checks':
        trace=observe(*[(str(i),lambda s=s:json.loads(s)) for i,s in enumerate(data)])
    else: raise ValueError('unknown operation')
    checks=trace['checks']
    errors=[r for r in checks if r['status']!='observed']
    if op=='checks':
        facts=[(r['id'],r['status']) for r in checks]
    else: facts=checks[-1].get('fact')
    result=dict(ok=not errors,facts=facts,errors=errors,steps=checks)
    if version=='revised':
        result['scope']={'mock':'bound arguments only','query':'in-memory aggregation only','checks':'independent JSON parsing only'}[op]
        if errors: result['next_check']='inspect failed steps; no inference from missing facts'
    return result
if __name__=='__main__':
    print(json.dumps(run(**json.load(sys.stdin)),allow_nan=False))
