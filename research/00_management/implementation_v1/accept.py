"""Offline acceptance. Never calls model transport. Output must be new."""
from integrate import *
from compare import save,rows_json
from pipeline import TOOL
sys.path.insert(0,str(two))
from evidence_interface.boundary import project
from evidence_interface.judge import judge
gate=module('checked',four/'implementation_v1/checked.py')
out=Path(sys.argv[1])
out.mkdir(exist_ok=False)
bundle=pkg/'releases/original'
cat,files=verified(bundle)
assert gate.load_index(bundle)==cat
lock=pins(bundle)
for f in [Path(__file__).resolve(),four/'implementation_v1/checked.py',pkg/'native1.py',one/'replacement_cases/acceptance.csv']:
    lock[str(f.relative_to(ROOT))]=digest(f)
(out/'lock.json').write_text(dump(lock))
public=load(two/'implementation_v1/public_inputs.json')
guides={g['case_id']:g['guidance'] for g in load(two/'implementation_v1/goals.json')}
images={r['case_id']:r for r in load(one/'replacement_cases/replay.json')}
records=[];matrix=[];plan=[]
def native(cmd):
    assert cmd=='native1'
    src='import json\na=json.loads('+repr(dump(v['inputs']))+')\n'+(pkg/'native1.py').read_text()+'\nprint(json.dumps(facts))'
    r=subprocess.run(['docker','run','--rm','--pull=never','--network=none','-i','-w','/testbed','--entrypoint','bash',img,'-c','set -e; git checkout -q --detach '+base+'; /opt/miniconda3/envs/testbed/bin/python -B -'],input=src,text=True,capture_output=True,timeout=50)
    (dst/'native.json').write_text(dump([src,r.stdout,r.stderr,r.returncode]))
    r.check_returncode()
    return r.stdout
for case in load(one/'implementation_v1/cases.json'):
    cid=case['case_id'];info=images[cid];img=info['image'];base=case['base_commit']
    v=public[cid];op=case['operation']
    ref={x['variant']:x for x in load(pkg/'public_run'/(cid+'.json'))}
    n=ref['native']
    assert (n['image'],n['base'],n['rc'])==(img,base,0)
    state=sha([img,base,op,v])
    setup=dict(case_id=cid,goal=v['goal'],visible_inputs=v['inputs'],guidance=guides[cid],operation=op)
    baseline={}
    for a in list(ARMS)+(['shadow','missing','environment','failure','meta'] if cid=='RC01' else []):
        start=time.monotonic()
        arm=a if a in ARMS else 'F'
        dst=out/(cid+'-'+a)
        mode='shadow' if a=='shadow' else 'active' if arm=='F' else 'off'
        w=dict(v)
        if a=='missing':w['inputs']={}
        if a=='meta':w['goal']='Translate: '+w['goal']
        probes=[]
        def probe(i,b):
            t=time.monotonic();res=gate.probe(i,b)
            probes.append(dict(s=time.monotonic()-t,installed=sorted(res)))
            return res
        router=gate.prepare(mode,w,bundle,'invalid' if a=='environment' else img,base,probe)
        prep=time.monotonic()-start
        execute=invoke(bundle,files,info,case,dst)
        if a=='failure':
            real=execute
            execute=lambda key,args,version:real(key,{},version)
        s=Session(dict(setup,goal=w['goal'],visible_inputs=w['inputs']),arm,dst,catalog=cat,router=router,execute=execute)
        first=dict(messages=s.history,tools=[TOOL],model=CFG['model']['model_name'],**CFG['model']['model_kwargs'])
        (dst/'first.json').write_text(dump(first))
        baseline[a]=sha(first)
        if a in ('shadow','environment') or (a=='F' and not s.selected):assert baseline[a]==baseline['A']
        if a in ('shadow','missing','environment','meta'):assert not s.selected
        if a=='E':assert baseline[a]==baseline['D']
        if cid=='RC01' and a in ('F','failure'):assert s.selected==op
        verdict=None;visible='';steps=None;negative=[]
        if s.selected:
            visible=s.tool('reuse-v1 run '+s.selected,None)
            x=json.loads(visible)
            worker=rows_json(dst/'worker.jsonl')[0]
            raw=worker['stdout']
            if not worker['rc']:
                data=json.loads(raw);steps=len(data.get('steps') or [])
                y=project(raw,0,True,op)
                ok=y['ok'] is True and y['facts']==x['facts'] and not y.get('errors')
                record=dict(state=state,observed=True,facts=y['facts'],process_ok=ok,complete=ok,execution_success=ok)
                reference=dict(state=state,facts=json.loads(n['raw']))
                answer=dump(x['facts'])
                verdict=judge(answer,record,reference)
                for delta in [dict(state='other'),dict(observed=False),dict(process_ok=False),dict(facts=dict(wrong=1))]:
                    assert not judge(answer,dict(record,**delta),reference)['strict_pass']
                for bad,rc,complete in [(raw[:-8],0,False),(dump(dict(data,status='skipped')),0,True),(raw,9,True),(dump(dict(data,steps=[dict(status='failed')])),0,True)]:
                    assert not project(bad,rc,complete,op)['ok']
                negative=['state','unobserved','process','object','truncated','skip','rc','step']
                if a=='F' and cid=='RC01':
                    assert verdict['strict_pass']
                    page=json.loads(s.tool('reuse-v1 evidence '+x['evidence_id'],None))
                    assert page['eof'] and json.loads(page['content'])==data
                    assert not json.loads(s.tool('reuse-v1 evidence '+'0'*32,None))['ok']
            if a=='failure':
                assert s.script_errors and not (verdict or {}).get('strict_pass')
                assert json.loads(s.tool('native1',native))==json.loads(n['raw'])
                assert s.fallback_after_failure==1
        if cid=='RC01' and a=='A':assert json.loads(s.tool('native1',native))==json.loads(n['raw'])
        events=rows_json(dst/'events.jsonl')
        tools=[r for r in events if r['kind']=='tool']
        assert len(tools)==s.tools
        row=dict(case=cid,arm=a,mode=mode,selected=s.selected,prep_s=prep,probe=probes,decisions=router.log,tools=s.tools,steps=steps,details=s.details,errors=s.failed,fallback=s.fallback_after_failure,tool_s=sum(t['seconds'] for t in tools),wall_s=time.monotonic()-start,judge=verdict,negatives=negative,provider_requests=0,input_tokens=0,cached=0,uncached=0,output_tokens=0,generation_cost=None,human_s=None)
        records.append(row)
        with (out/'ledger.jsonl').open('a') as f:print(dump(row),file=f)
        print(cid,a,s.selected,(verdict or {}).get('strict_pass'),flush=True)
        if a in ARMS:
            matrix.append(dict(case=cid,arm=a,entry='Session',prompt=sha(s.history),first=sha(first),bash=sha(TOOL),model=dump(CFG['model']),guide=sha(guides[cid]) if a=='B' else 'legacy' if a=='C' else '-',bundle=sha(files) if s.selected else 'B08 search' if a=='C' else '-',mode=mode,options=dump(ARMS[a]),selected=s.selected,goal=sha(v),base=base,image=img,judge=digest(two/'evidence_interface/judge.py'),accounting='offline'))
            if cid in ('RC01','RC03','RC05'):
                src=ref['old'] if a=='C' else n
                delta=len(visible.encode()) if visible else src['visible_bytes']
                plan.append(dict(arm=a,first_bytes=size(first),request_bytes=2*size(first)+delta+160))
assert all(digest(ROOT/k)==h for k,h in lock.items())
save(out/'matrix.csv',matrix)
budget(plan,out)
