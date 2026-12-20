from peer import *
from pipeline import CFG,size
import statistics
from compare import rows_json
p=Path(sys.argv[1])
assert all(digest(ROOT/k)==h for k,h in load(p/'lock.json').items())
hist=[]
for f in sorted((ROOT/'deliverables/short_pattern_20261214/scheme3_online_uncapped/runtime/runs').glob('*baseline*/trajectory.json')):
    ms=load(f)['messages']
    resp=next(x['extra']['response'] for x in ms if x.get('extra',{}).get('response'))
    u=resp['usage']
    assert u['prompt_cache_hit_tokens']+u['prompt_cache_miss_tokens']==u['prompt_tokens']
    assert u['prompt_tokens']+u['completion_tokens']==u['total_tokens']
    hist.append([sha(resp['id']),u['prompt_cache_hit_tokens'],u['prompt_cache_miss_tokens'],u['completion_tokens'],u['total_tokens']])
assert len(hist)==len(set(x[0] for x in hist))==11
print('historical first responses hit/miss/out/total',list(map(sum,zip(*(x[1:] for x in hist)))))
data=rows_json(p/'ledger.jsonl')
assert len(data)==35
for r in data:
    d=p/(r['case']+'-'+r['arm'])
    ev=rows_json(d/'events.jsonl')
    tools=[t for t in ev if t['kind']=='tool']
    assert len(tools)==r['tools'] and sum(t['seconds'] for t in tools)==r['tool_s']
    assert not r['provider_requests']
    if r['selected']:
        w=rows_json(d/'worker.jsonl')[0]
        assert w['seconds']<=r['tool_s']
        if not w['rc']:assert len(json.loads(w['stdout']).get('steps',[]))==r['steps']
for r in rows(p/'matrix.csv'):
    first=load(p/(r['case']+'-'+r['arm'])/'first.json')
    assert sha(first)==r['first'] and sha(first['messages'])==r['prompt']
    assert all(k not in dump(first) for k in ('base_commit','strict_pass','native_trace_reference','reference_facts'))
wire=rows(four/'runtime_intervention/acceptance/wire.csv')
assert len(wire)==180 and all((x['received']==x['baseline'])== (not x['offered']) for x in wire)
print('tools',sum(x['tools'] for x in data),'worker',sum(bool(x['selected']) for x in data),'steps',sum(x['steps'] or 0 for x in data))
print('F probes',sum(x['prep_s'] for x in data if x['arm']=='F'))
print('PASS')
