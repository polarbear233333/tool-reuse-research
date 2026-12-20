"""Paired public-input audit. Only aggregate lengths, counts and verdicts are exported."""
from peer import *
from pipeline import CFG
from run import budget
def save(p,z):
    with p.open('x') as f:
        w=csv.DictWriter(f,list(z[0]));w.writeheader();w.writerows(z)
def compute(inp,out):
    out.mkdir(parents=True,exist_ok=False)
    pins=load(inp/'pins.json')
    assert all(digest(ROOT/key)==h for key,h in pins.items()),'frozen peers changed'
    jobs=rows(inp/'wiring.csv')
    outrows=[];counts=[]
    j=module('review',two/'evidence_interface/judge.py')
    for cid in sorted({x['case'] for x in jobs}):
        arms={x['arm']:x for x in jobs if x['case']==cid}
        pub={x['variant']:x for x in load(pkg/'public_run'/(cid+'.json'))}
        n=pub['native']
        assert n['rc']==0
        facts=json.loads(n['raw'])
        a_match=arms['A']['visible_hash']==arms['F']['visible_hash']
        assert arms['D']['visible_hash']==arms['E']['visible_hash']
        for arm in (['D','E','F'] if arms['F']['selected'] else ['D','E']):
            log=inp/(cid+'-'+arm)
            work=rows_json(log/'worker.jsonl')[0]
            assert work['image']==n['image'] and work['commit']==n['base']
            event=next(x for x in rows_json(log/'events.jsonl') if x['kind']=='tool')
            shown=json.loads(event['result'])
            raw=json.loads(work['stdout'])
            assert j.same(shown['facts'],raw['facts'])
            strict=j.same(raw['facts'],facts)
            def normalized(x):
                return dict(x,tables=sorted(x['tables'])) if isinstance(x.get('tables'),list) else x
            equivalent=j.same(normalized(raw['facts']),normalized(facts))
            if not equivalent:raise ValueError('reference mismatch '+cid)
            if arm!='D':assert not ('log' in shown or 'steps' in shown)
            if not raw['ok']:assert shown['errors'] and not shown['ok']
        counts.append(dict(case=cid,full_bytes=arms['D']['visible_bytes'],compact_bytes=arms['E']['visible_bytes'],
            native_bytes=n['visible_bytes'],strict_equal=strict,inventory_normalized=equivalent,component_ok=arms['D']['tool_ok'],compact_ok=arms['E']['tool_ok'],af_same=a_match,
            triggered=bool(arms['F']['selected']),d_ms=arms['D']['tool_ms'],e_ms=arms['E']['tool_ms']))
        for arm,r in arms.items():
            first=int(r['first_bytes'])
            old=arm=='C'
            ref=pub['old'] if old else n
            resp=int(r['visible_bytes']) or int(ref['visible_bytes'])
            cmd=len(('reuse-v1 run '+r['selected']).encode()) if r['selected'] else int(ref['call_bytes'])
            # budget() adds generated tokens again, so exclude command bytes in context delta.
            outrows.append(dict(case=cid,arm=arm,first_bytes=first,request_bytes=2*first+resp+160,
                model_command_bytes=cmd,result_bytes=resp,observed_s=float(r['tool_ms'])/1000 if r['selected'] else ref['seconds']))
    (out/'pins.json').write_text(dump(pins))
    save(out/'comparison.csv',counts);save(out/'payload_sizes.csv',outrows)
    chosen=[x for x in outrows if x['case'] in ('RC01','RC03','RC05')]
    budget(chosen,out)
    print('bytes',sum(int(x['full_bytes']) for x in counts),sum(int(x['compact_bytes']) for x in counts))
    print('tools',sum(x['observed_s'] for x in chosen))
def rows_json(path):return list(map(json.loads,path.read_text().splitlines()))
if __name__=='__main__':compute(Path(sys.argv[1]),Path(sys.argv[2]))
