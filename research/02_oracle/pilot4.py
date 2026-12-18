"""Four-arm local operation pilot. No network client in the smoke entry point."""
from oracle import *
import ast
import sys
from jinja2 import Template

P=HERE/'pilot4data'
read=lambda p:json.loads(p.read_bytes())
SCRIPT='/tmp/oracle.py'
PROBE="""set -eo pipefail
git rev-parse HEAD
git status --porcelain
git diff HEAD --binary | sha256sum
git ls-files -oz --exclude-standard | sort -z | xargs -0 -r sha256sum | sha256sum
find /tmp -type f -print0 | sort -z | xargs -0 -r sha256sum | sha256sum
python -V
python -m pip list --disable-pip-version-check --format=freeze | sort | sha256sum
"""
def verify():
    for name,digest in read(P/'lock.json').items():
        check(sha((ROOT/name).read_bytes())==digest,'drift: '+name)
    jobs=read(P/'jobs.json')
    for oid in {x['id'] for x in jobs}:
        c=read(P/(oid+'.json'))
        check(c['order']==[j['arm'] for j in jobs if j['id']==oid] and sorted(c['order'])==list('ABCD'),'job order')
        cfg=read(P/'formal.json')
        prompts=[messages(c,a,cfg) for a in 'ABCD']
        check(prompts[2]==prompts[3] and prompts[2][-1]['content'].startswith(prompts[1][-1]['content']+'\nOptional') and
              prompts[1][-1]['content']==prompts[0][-1]['content']+'\n'+c['guide'],'guidance drift')
    check(len(jobs)==16 and len({x['run_id'] for x in jobs})==16,'jobs')
    for i in range(4):
        check(sorted(x['arm'] for x in jobs[i::4])==list('ABCD'),'position imbalance')
    subprocess.run([sys.executable,'-B',ROOT/'docs/research/verify_protocol.py','none',P/'formal.json'],check=True)
    return jobs

def shell(cid,cmd):
    rc,out=execute(cid,cmd,60)
    check(rc==0,out[:500])
    return out

@contextmanager
def clone(c,network):
    cid=docker('run','--pull=never','--network='+network,'--hostname=oracle','-d',
               '-w','/testbed','--entrypoint=sleep',c['image'],'infinity')
    try:
        d=json.loads(docker('inspect',cid))[0]
        check(d['Image']==c['image'] and not d['Mounts'] and d['HostConfig']['NetworkMode']==network,'runtime')
        base=c['base']
        check(re.fullmatch('[0-9a-f]{40}',base),'commit')
        shell(cid,f'git rev-parse --verify {base} && git checkout -q --detach {base} && test -z "$(git status --porcelain)" && test ! -e {SCRIPT}')
        state=shell(cid,PROBE)
        check(state.splitlines()[0]==base,'wrong base')
        yield cid,state
    finally:
        docker('rm','-f',cid)

def messages(c,a,cfg):
    t=cfg['agent']
    goal=c['goal']+' Inputs: '+json.dumps(c['inputs'])+'. Local operation only. Do not fix or submit. Return only the requested JSON when done.'
    if a!='A':
        goal+='\n'+c['guide']
    if a in 'CD':
        goal+='\nOptional editable '+SCRIPT+' reads the same inputs via REUSE_INPUT_JSON. Run with python '+SCRIPT+'.'
        if c['kind']=='discover':
            goal+=' Additional single-method runner /tmp/run.py reads a JSON label.'
    return [dict(role='system',content=t['system_template']),
            dict(role='user',content=Template(t['instance_template']).render(task=c['task'])),
            dict(role='user',content=goal)]

def install(cid,c,a):
    if a in 'CD':
        src=P/f"{c['id']}.{a}.py"
        check(sha(src.read_bytes())==c[a],'script drift')
        shell(cid,'mkdir /tmp/reuse_assets')
        files={SCRIPT:src,'/tmp/reuse_assets/'+c['asset']:P/c['asset']}
        if c['kind']=='discover':
            files['/tmp/run.py']=P/'run.py'
        for path,local in files.items():
            docker('exec','-i',cid,'bash','-c','cat > '+shlex.quote(path),input=local.read_bytes())
            check(shell(cid,'test -w '+path+' && sha256sum '+path).split()[0]==sha(local.read_bytes()),'not editable')
        check(shell(cid,'sha256sum '+SCRIPT).split()[0]==c[a],'copy')
    return 'export PYTHONUNBUFFERED=1 REUSE_INPUT_JSON='+shlex.quote(json.dumps(c['inputs']))+'; '

def tests(out,rc):
    found=re.findall(r'^(test\w+) \(([^)]+)\)(?:\n[^\n]*)? \.\.\. (ok|FAIL|skipped)\b',out,re.M)
    count=re.search(r'^Ran (\d+) tests? in ',out,re.M)
    result={(cls if cls.endswith('.'+m) else cls+'.'+m):status for m,cls,status in found}
    check(count and len(result)==len(found)==int(count[1])>0 and rc==int('FAIL' in result.values()),out[-500:])
    return result

def reference(cid,c):
    x=c['inputs']
    if c['kind']=='enum':
        cmd="""python - <<'PYENUM'
import types,sys,json,django
from django.conf import settings
settings.configure(INSTALLED_APPS=[])
django.setup()
from django.db.migrations.writer import MigrationWriter
mod=types.ModuleType('probe_enum_mod')
sys.modules[mod.__name__]=mod
exec('import enum\\nclass Outer:\\n class Status(enum.Enum):\\n  GOOD=1',mod.__dict__)
exp,imports=MigrationWriter.serialize(mod.Outer.Status.GOOD)
print(json.dumps(dict(serialized=exp,imports=sorted(imports))))
PYENUM"""
        out=shell(cid,cmd)
        return json.loads(out.splitlines()[-1]),cmd,out
    if c['kind']=='run':
        cmd='cd tests && python -u runtests.py --parallel=1 -v 2 '+x['label']+' 2>&1'
        rc,out=execute(cid,cmd,60)
        return tests(out,rc),cmd,out
    mod=x['module']
    cmd='cat tests/'+mod.replace('.','/')+'.py'
    src=shell(cid,cmd)
    ids=sorted(mod+'.'+cls.name+'.'+f.name for cls in ast.parse(src).body if isinstance(cls,ast.ClassDef)
        for f in cls.body if isinstance(f,ast.FunctionDef) and f.name.startswith('test_') and x['pattern'] in f.name)
    check(ids,'empty target')
    cmd='cd tests && python -u runtests.py --parallel=1 -v 2 '+' '.join(ids)+' 2>&1'
    rc,out=execute(cid,cmd,60)
    actual=tests(out,rc)
    check(sorted(actual)==ids,'unexpected discovery set')
    return actual,cmd,out

def script_result(c,out,rc):
    obj=json.loads(out.splitlines()[-1])
    if c['kind']=='enum':
        if 'facts' in obj:
            check(obj['covered'],'not covered')
            obj=obj['facts']['enum_serializer_nested_class']
        return {key:obj[key] for key in ('serialized','imports')}
    results={}
    for r in (obj if isinstance(obj,list) else [obj]):
        check(r['covered'] and 'django_test_run' in r['facts'],'no execution')
        facts=r['facts']['django_test_run']
        hits=tests(r['diagnostics']['test_run_output'],facts['returncode'])
        check(not results.keys() & hits.keys(),'duplicate execution')
        results.update(hits)
    return results

def smoke(dest):
    jobs=verify()
    dest.mkdir(parents=True)
    cfg=read(P/'formal.json')
    for oid in dict.fromkeys(j['id'] for j in jobs):
        c=read(P/(oid+'.json'))
        with clone(c,'none') as (cid,state):
            expected,cmd,_=reference(cid,c)
        for a in c['order']:
            with clone(c,'none') as (cid,s):
                check(s==state,'snapshot drift '+s+state)
                env=install(cid,c,a)
                ok=False
                if a in 'CD':
                    rc,out=execute(cid,env+'python '+SCRIPT,60)
                    try:
                        ok=script_result(c,out,rc)==expected
                    except (ValueError,KeyError,IndexError):
                        pass
                else:
                    got,_,out=reference(cid,c)
                    ok=got==expected
                save(dest/(oid+a+'.json'),dict(mode='engineering',network='none',arm=a,expected=expected,
                    equal=ok,output=out,state=state,initial=messages(c,a,cfg)))
                print(oid,a,len(expected),ok,out[-150:] if not ok else '',flush=True)


def checksum(cid):
    return sha(shell(cid,"find /tmp/oracle.py /tmp/run.py /tmp/reuse_assets -name '*.py' -type f -exec sha256sum {} + 2>/dev/null | sort").encode())


def net(cid):
    raw=shell(cid,"cat /proc/net/dev")
    return sum(int(z.split(':')[1].split()[k]) for z in raw.splitlines()
               if ':' in z and z.split(':')[0].strip()!='lo' for k in (0,8))


def action(cid,env,cmd):
    before=checksum(cid)
    b=net(cid)
    t=time.monotonic()
    rc,out=execute(cid,env+cmd,60)
    dt=time.monotonic()-t
    change=net(cid)-b
    after=checksum(cid)
    return dict(command=cmd,rc=rc,output=out,tool_s=dt,script_before=before,script_after=after,
        script_changed=before!=after,script_mentioned=any(p in cmd for p in ('oracle.py','run.py','reuse_assets')),
        network_bytes_delta=change,urls=re.findall(r'https?://[^\s"<>]+',cmd),
        search_signal=bool(re.search(r'curl|wget|gh |requests\.|urllib|github|git (fetch|clone)|https?://',cmd,re.I)),
        pr_signal=bool(re.search(r'/pull[s]?/|gh pr|pull request|\.patch\b',cmd+'\n'+out,re.I)))


def measure(events):
    def costs(items):
        def total(k):
            vals=[(e.get('usage') or {}).get(k) for e in items]
            return None if None in vals else sum(vals)
        x,y=total('prompt_tokens'),total('completion_tokens')
        return dict(attempts=len(items),responses=sum('message' in e for e in items),
            input_tokens=x,output_tokens=y,tokens=None if None in (x,y) else x+y,
            cached=total('prompt_cache_hit_tokens'),seconds=sum(e['seconds'] for e in items),
            tool_s=sum(z['tool_s'] for e in items for z in e['tools']))
    return dict(total=costs(events),
        edit_rounds=costs([e for e in events if any(t['script_changed'] for t in e['tools'])]),
        script_related=costs([e for e in events if any(t['script_changed'] or t['script_mentioned'] for t in e['tools'])]))


def trial(cid,c,a,cfg,request,log):
    env=install(cid,c,a)
    history=messages(c,a,cfg)
    events=[]
    errors=0
    start=time.monotonic()
    status='submitted'
    while True:
        t=time.monotonic()
        e=dict(utc=datetime.now(timezone.utc).isoformat(),tools=[],attempt=len(events)+1)
        events.append(e)
        try:
            response=request(dict(model=cfg['model']['model_name'],messages=copy.deepcopy(history),
                tools=[cfg['tool']],**cfg['model']['model_kwargs']))
            e.update(response)
            check('tools' not in response,'provider overwrote events')
        except (TimeoutError,ConnectionError) as err:
            e['error']=type(err).__name__
            if len(events)>=3 and all('error' in z for z in events[-3:]):
                status='infra'
        finally:
            e['api_s']=time.monotonic()-t
        if 'message' in e:
            msg=e['message']
            history.append(msg)
            if not msg.get('tool_calls'):
                e['seconds']=time.monotonic()-t
                break
            for call in msg['tool_calls']:
                try:
                    cmd=command(call)
                    check(isinstance(cmd,str),'bad command')
                except (ValueError,KeyError,TypeError):
                    errors+=1
                    z=dict(rc=2,output='Invalid Bash call',tool_s=0,script_changed=False,script_mentioned=False)
                else:
                    errors=0
                    try:
                        z=action(cid,env,cmd)
                    except subprocess.TimeoutExpired:
                        status='infra'
                        e['timeout_command']=cmd
                        break
                e['tools'].append(z)
                history.append(dict(role='tool',tool_call_id=call['id'],
                    content=f"<returncode>{z['rc']}</returncode>\n<output>\n{z['output']}</output>"))
                if errors>=cfg['agent']['max_requeries']:
                    status='format'
                    break
        e['seconds']=time.monotonic()-t
        save(log,events)
        if status!='submitted':
            break
    elapsed=time.monotonic()-start
    save(log,events)
    return dict(status=status,elapsed_s=elapsed,initial=messages(c,a,cfg),**measure(events))
