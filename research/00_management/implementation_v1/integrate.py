"""Agent 0: diagnostic wiring only. No model transport, no model answers."""
import os,sys,shutil,tempfile,csv,time
from peer import *
from pipeline import Session,ARMS,CFG,size
from run import budget
def verified(bundle):
    files=load(bundle/'bundle.json')
    assert set(files)=={'entry.py','operations.py','declarations.py','orm.py','probes.py'}
    for file,h in files.items():assert digest(bundle/file)==h
    cat=load(bundle/'scripts.json')
    for item in cat:
        assert item['sha256']==files['entry.py'] and item['bundle_sha256']==sha(files)
    return cat,files
def invoke(bundle,files,info,case,path):
    def call(op,args,version):
        assert version=='original' or bundle!=pkg
        commit=case['base_commit']
        assert info['base']==commit and len(commit)==40 and int(commit,16)>=0
        image=info['image']
        assert image.startswith('sha256:') and len(image)==71
        shell='set -e\ngit checkout -q --detach '+commit+'\ntest "$(git rev-parse HEAD)" = '+commit+'\nexport PATH=/opt/miniconda3/envs/testbed/bin:$PATH\npython /pkg/entry.py --full'
        with tempfile.TemporaryDirectory() as tmp:
            for f,h in files.items():
                shutil.copyfile(bundle/f,Path(tmp)/f)
                assert digest(Path(tmp)/f)==h
            start=time.monotonic()
            r=subprocess.run(['docker','run','--pull=never','--rm','-i','--network=none','--cpus=2','--memory=3g','--pids-limit=180',
                '-v',tmp+':/pkg:ro','-w','/testbed','-e','PYTHONIOENCODING=utf-8','-e','PYTHONDONTWRITEBYTECODE=1','-e','EVIDENCE_DIR=/tmp/events','--entrypoint','bash',image,'-c',shell],
                input=dump(dict(id=op,args=args)),capture_output=True,text=True,timeout=60)
            with (path/'worker.jsonl').open('a') as log:
                print(dump(dict(rc=r.returncode,stdout=r.stdout,stderr=r.stderr,seconds=time.monotonic()-start,image=image,commit=commit)),file=log)
            r.check_returncode()
            return json.loads(r.stdout)
    return call

def pins(bundle):
    files=[one/'implementation_v1/cases.json',one/'replacement_cases/replay.json',two/'implementation_v1/public_inputs.json',
           two/'implementation_v1/goals.json',four/'implementation_v1/trigger.py',bundle/'bundle.json',bundle/'scripts.json',
           ROOT/'docs/research/protocol_v1/defaults.json',two/'pilot4data/formal.json',
           *[two/'evidence_interface'/f for f in ('judge.py','boundary.py','contract.py')],
           *[HERE/f for f in ('pipeline.py','integrate.py','arms.json','run.py','compare.py','s3_bridge.py','peer.py')]]
    return {str(f.relative_to(ROOT)):digest(f) for f in files}
def main(out,version="original"):
    out.mkdir(exist_ok=False,parents=True)
    if version not in ('original','revised'):raise ValueError('unknown version')
    bundle=pkg/'releases'/version
    cat,files=verified(bundle)
    lock=pins(bundle)
    (out/'pins.json').write_text(dump(lock))
    if version=='original':assert files==load(pkg/'bundle.json')
    public=load(two/'implementation_v1/public_inputs.json')
    guides={g['case_id']:g['guidance'] for g in load(two/'implementation_v1/goals.json')}
    cases=load(one/'implementation_v1/cases.json')
    images={r['case_id']:r for r in load(one/'replacement_cases/replay.json')}
    fn=trigger().recommend
    results=[]
    for i,c in enumerate(cases):
        cid=c['case_id']
        v=public[cid]
        assert v['inputs']==load(pkg/'fixtures.json')[i]
        setup=dict(case_id=cid,goal=v['goal'],visible_inputs=v['inputs'],guidance=guides[cid],operation=c['operation'])
        pair={};raw={}
        for a in ARMS:
            dst=out/(cid+'-'+a)
            s=Session(setup,a,dst,version=version,catalog=cat,router=fn,execute=invoke(bundle,files,images[cid],c,dst))
            first=dict(messages=s.history,tools=[CFG['tool']],model=CFG['model']['model_name'],**CFG['model']['model_kwargs'])
            pair[a]=sha(first)
            result='';ok=None;tool_ms=0;cmd=''
            if s.selected:
                cmd='reuse-v1 run '+s.selected
                start=time.monotonic();result=s.tool(cmd,None);tool_ms=round(1000*(time.monotonic()-start),2)
                obj=json.loads(result);ok=obj.get('ok')
                assert 'facts' in obj and 'errors' in obj,(cid,a,result[:120])
                raw[a]=obj['facts']
                if a=='E':
                    assert 'steps' not in obj and 'log' not in obj
                    assert s.store.read(obj['evidence_id'])
            row=dict(case=cid,arm=a,first_bytes=size(first),prefix_bytes=s.extra,selected=s.selected or '',
                     tool_ms=tool_ms,tool_ok=ok,visible_bytes=len(result.encode()),request_bytes=2*size(first)+len(result.encode())+len(cmd.encode())+160,
                     visible_hash=pair[a],model_calls=0)
            results.append(row);s.event('diagnostic_end',**row)
        assert pair['D']==pair['E'] and raw['D']==raw['E']
        if 'F' not in raw:assert pair['A']==pair['F']
        print(cid,[(r['arm'],r['selected'],r['visible_bytes'],r['tool_ok']) for r in results[-3:]],flush=True)
    assert pins(bundle)==lock,'input drift: keep artifacts, do not report'
    with (out/'wiring.csv').open('x') as f:
        w=csv.DictWriter(f,list(results[0]));w.writeheader();w.writerows(results)

if __name__=='__main__':main(Path(sys.argv[1]),*sys.argv[2:])
