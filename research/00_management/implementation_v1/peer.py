"""Read-only peer audit and isolated component adapter. No trajectory commands."""
import csv,json,hashlib,sys,subprocess,importlib.util,time
from pathlib import Path
from pipeline import ROOT,HERE,load,sha,dump
R=ROOT/'research'
one,two,three,four=[next(R.glob('0%d_*'%n)) for n in range(1,5)]
pkg=three/'replacement_pipeline'
def module(name,f):
    spec=importlib.util.spec_from_file_location(name,f)
    obj=importlib.util.module_from_spec(spec);spec.loader.exec_module(obj);return obj
def trigger():
    return module('peer_trigger',four/'implementation_v1/trigger.py')
def rows(f):return list(csv.DictReader(open(f,encoding='utf-8-sig')))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def audit():
    old=rows(HERE.parent/'bridge_local.csv')
    new=rows(two/'behavior_study/acceptance/recovery.csv')
    assert {(r['source_id'],r['request']) for r in old if not r['msg0']}=={(r['source_id'],r['request']) for r in new}
    prior={(r['source_id'],r['msg0']) for r in old if r['msg0']}
    extra={(r['source_id'],r['msg0']):int(r['tokens']) for r in new}
    print('recovery',len(new),len(extra),len(extra.keys()-prior),sum(extra[k] for k in extra.keys()-prior))
    pairs=rows(HERE.parent/'gap_pairs.csv')
    p={r['source_id']:int(r['total']) for r in pairs}
    h=[x for x in rows(one/'context_study/phase_pairs.csv') if x['phase']=='all']
    assert len(h)==480 and all(float(x['d_tokens'])==p[x['source_id']] for x in h)
    assert all(int(r['prefix_extra'])+int(r['prefix_repeat'])==int(r['initial_all']) for r in pairs)
    print('prefix',sum(int(r['prefix_repeat']) for r in pairs))
    cases=load(one/'replacement_cases/cases.json')
    exchange=load(one/'implementation_v1/cases.json')
    assert {x['source_id'] for x in cases}=={x['source_id'] for x in exchange}
    goals={r['case_id']:r for r in load(two/'implementation_v1/goals.json')}
    scripts=load(three/'implementation_v1/scripts.json')
    tr=trigger()
    for c in cases:
        path=ROOT/c['native_trace_reference']
        assert c['split']=='dev' and 'dev_batch_01' in str(path) and 'none' in str(path)
        assert digest(path)==c['history_hash']
        ms=load(path)['messages']
        z=[x['extra']['response']['usage'] for x in ms[int(c['start_msg0']):int(c['end_msg0'])+1] if x.get('extra',{}).get('response')]
        t=sum(x['total_tokens'] for x in z)
        print(c['case_id'],len(z),t,c['native_token_cost'],c['case_id'] in goals,tr.recommend(dict(inputs=c['visible_inputs']),scripts))
        assert len(z)==int(c['native_model_rounds']) and t==int(c['native_token_cost'])
def exercise(dest):
    dest.mkdir(parents=True,exist_ok=False)
    images=module('peer_images',pkg/'images.py')
    for i,c in enumerate(images.cases):
        req=dict(id=c['operation'],args=images.fixtures[i])
        t=time.perf_counter()
        try:
            r,image=images.docker(i,'python /pkg/entry.py --full',dump(req))
            record=dict(image=image,rc=r.returncode,stderr=r.stderr,stdout=r.stdout,request=req,
                        elapsed=time.perf_counter()-t,entry=digest(pkg/'entry.py'))
            (dest/(c['case_id']+'.json')).write_text(dump(record))
            z=json.loads(r.stdout)
            print(c['case_id'],r.returncode,z['ok'],len(z['steps']),list(z['facts']),z['errors'][:1],flush=True)
        except Exception as e:
            (dest/(c['case_id']+'.err')).write_text(repr(e));print(c['case_id'],str(e)[:100])
if __name__=='__main__':
    if len(sys.argv)==1:audit()
    else:exercise(Path(sys.argv[1]))
