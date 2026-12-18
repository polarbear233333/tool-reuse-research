"""Compile reviewed operation transfers. No model calls."""
from oracle import ROOT, HERE, sha, check, save, docker, CANDIDATES
import ast, json, random, subprocess, sys, time
from pathlib import Path
import pyarrow as pa

read=lambda p: json.loads(p.read_bytes())
hashfile=lambda p:sha(p.read_bytes())
lib=ROOT/'script_reuse_restart_20261118'
manifest=lib/'library/variants/iteration_b08_v1/original/manifest.json'
jobs=lib/'campaign/three_iteration_v1/batch_09/development.jobs.jsonl'
templates=ROOT/'docs/research/protocol_v1/defaults.json'
tool=next((ROOT/'.venv/lib').glob('python*/site-packages/minisweagent/models/utils/actions_toolcall.py'))
sources=[manifest,jobs,CANDIDATES,templates,tool]
from adapt4 import adapt
cases=[('B09-01',14089,'run'),('B09-02',13023,'run'),('B09-04',16527,'discover'),('B09-06',11815,'enum')]

def build():
    out=HERE/'pilot4data'
    out.mkdir(exist_ok=True)
    cfg=dict(agent=dict(**read(templates)['none'],step_limit=0,cost_limit=0,wall_time_limit_seconds=0,
                max_requeries=3),model=dict(model_name='openai/deepseek-flash',
                model_kwargs=dict(temperature=0,parallel_tool_calls=True,drop_params=True,timeout=120)),
                environment=dict(network='bridge',timeout=60,cwd='/testbed'),seed=20261219,
                tool=next(ast.literal_eval(n.value) for n in ast.parse(tool.read_text()).body
                          if isinstance(n,ast.Assign) and n.targets[0].id=='BASH_TOOL'))
    save(out/'formal.json',cfg)
    meta=next((Path.home()/'.cache/huggingface/datasets/princeton-nlp___swe-bench_verified').glob('*/*/*/*test.arrow'))
    fields=['instance_id','base_commit','problem_statement']
    dataset={x['instance_id']:x for x in pa.ipc.open_stream(str(meta)).read_all().select(fields).to_pylist()}
    dev={json.loads(l)['task_id'] for l in jobs.read_text().splitlines()}
    excluded=set()
    for name in ['tracking60','final80']:
        excluded.update(x['instance_id'] for x in read(ROOT/f'budget_recovery_v2_20261123/datasets/{name}.json'))
    rows={x['id']:x for x in read(CANDIDATES)}
    blocks=list(cases)
    rng=random.Random(cfg['seed'])
    rng.shuffle(blocks)
    arms=list('ABCD')
    rng.shuffle(arms)
    schedule=[]
    for i,(oid,num,kind) in enumerate(blocks):
        task=f'django__django-{num}'
        check(task in dev-excluded and task not in manifest.read_text(),task)
        row=rows[oid]
        check(row['task_id']==task and row['library_sha256']==hashfile(manifest),'candidate drift')
        sid=row['script_id']
        entry=row['scripts'][0]
        src=manifest.parent/entry['entry']
        check(hashfile(src)==entry['entry_sha256'],'source')
        asset=manifest.parent/'reuse_assets'/(sid.split('__')[0]+'.py')
        sources.extend([src,asset])
        (out/asset.name).write_bytes(asset.read_bytes())
        if kind=='discover':
            extra=manifest.parent/row['scripts'][1]['entry']
            check(hashfile(extra)==row['scripts'][1]['entry_sha256'],'second entry')
            sources.append(extra)
            (out/'run.py').write_bytes(extra.read_bytes())
        start=time.perf_counter()
        raw=src.read_bytes()
        ready=adapt(raw.decode(),kind).encode()
        compile(ready,sid,'exec')
        check(raw!=ready and str(num).encode() not in ready,'unsafe source')
        (out/f'{oid}.C.py').write_bytes(raw)
        (out/f'{oid}.D.py').write_bytes(ready)
        prep=time.perf_counter()-start
        inputs=next(iter(entry['args']['inputs'].values()))
        goal='Run the entire requested module serially with verbosity 2. Return a JSON object mapping every dotted test ID to ok, FAIL or skipped. No collection errors or unrelated tests.'
        if kind=='discover':
            goal='Find all directly declared test_ methods matching the substring in the given module and run all matches serially at verbosity 2. Do not infer permission coverage. Return a JSON object mapping every dotted test ID to ok, FAIL or skipped.'
        if kind=='enum':
            goal='Create the given isolated module and nested enum.Enum with the indicated sole member valued 1. Use Django serializer_factory on that member. Return JSON keys serialized (expression) and imports (sorted list).'
        guide=row['guidance_BC']+('；使用 tests/runtests.py --parallel=1 -v 2' if kind!='enum' else '')
        data=dataset[task]
        tag='docker.1ms.run/swebench/sweb.eval.x86_64.django_1776_django-'+str(num)
        image=docker('image','inspect',tag,'--format','{{.Id}}')
        info=dict(id=oid,task_id=task,kind=kind,inputs=inputs,goal=goal,guide=guide,
            image=image,tag=tag,base=data['base_commit'],task=data['problem_statement'],
            candidate_task=row['task_id'],source=sid,source_tasks=sorted({t for e in row['scripts'] for t in e['source_tasks']}),asset=asset.name,origin=row['run_id'],message_index=1,trace_sha=row['sha256'],
            C=sha(raw),D=sha(ready),cut='before first request',order=arms[i:]+arms[:i])
        save(out/f'{oid}.json',info)
        save(out/f'{oid}.cost.json',dict(auto_build_s=prep,human_prepare_s=None,human_adapt_s=None,
             human_review_s=None,model_tokens=None,model_api=None,method='shared transformation; unmeasured authoring'))
        for a in info['order']:
            schedule.append(dict(id=oid,arm=a,run_id=f'local4-{oid}-{a}',task_id=task))
    save(out/'jobs.json',schedule)
    save(out/'lock.json',{str(p.relative_to(ROOT)):hashfile(p) for p in sources+
        [HERE/n for n in ['build4.py','oracle.py','pilot4.py','launch4.py','adapt4.py','report4.py']]+[p for p in out.glob('*') if p.name!='lock.json']})
    print('compiled',len(schedule))

if __name__=='__main__':
    build()
