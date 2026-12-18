"""Offline checks of frozen arms and independently adjudicated evidence."""
from pilot4 import *
import secrets


def bridge(d):
    """Exercise only frozen functions; use actual network mode verified by clone."""
    jobs=verify()
    d.mkdir(parents=True)
    cfg=read(P/'formal.json')
    for oid in dict.fromkeys(j['id'] for j in jobs):
        c=read(P/(oid+'.json'))
        with clone(c,'bridge') as (cid,state):
            expected,_,_=reference(cid,c)
        for a in c['order']:
            with clone(c,'bridge') as (cid,s):
                check(s==state,'snapshot drift')
                env=install(cid,c,a)
                b=net(cid)
                if a in 'CD':
                    cmd='python '+SCRIPT
                    rc,out=execute(cid,env+cmd,60)
                    try:
                        ok=script_result(c,out,rc)==expected
                    except (ValueError,KeyError,IndexError):
                        ok=False
                else:
                    got,cmd,out=reference(cid,c)
                    ok=got==expected
                    rc=int('FAIL' in got.values())
                save(d/(oid+a+'.json'),dict(mode='engineering',network='bridge',arm=a,expected=expected,
                    equal=ok,output=out,state=state,initial=messages(c,a,cfg),command=cmd,rc=rc,
                    network_bytes_delta=net(cid)-b))
                print(oid,a,ok,flush=True)
    leakage(d)


def leakage(d):
    jobs=verify()
    rows=[]
    cfg=read(P/'formal.json')
    for job in jobs:
        oid,a=job['id'],job['arm']
        c=read(P/(oid+'.json'))
        probe=read(d/(oid+a+'.json'))
        ref=read(d/(oid+'A.json'))
        msg=messages(c,a,cfg)
        check(probe['state']==ref['state'] and probe['initial']==msg and probe['network']=='bridge','drift')
        target=ref['expected']
        exposed=json.dumps(msg,ensure_ascii=False)
        if a in 'CD':
            paths=[P/f'{oid}.{a}.py',P/c['asset']]
            if c['kind']=='discover':
                paths.append(P/'run.py')
            exposed+='\n'.join(p.read_text() for p in paths)
        if c['kind']=='enum':
            forbidden=[target['serialized'],*target['imports']]
        else:
            forbidden=list(target)+[k.rsplit('.',1)[-1] for k in target]
            check(not re.search(rf'\b{len(target)}\s+(?:tests?|nodes?)\b',exposed,re.I),'count leak')
        check(all(x not in exposed for x in forbidden),'target exposure '+oid)
        check(c['origin'] not in exposed and c['trace_sha'] not in exposed,'trace')
        rows.append(dict(**job,network='bridge',image=c['image'],base=c['base'],
            state=sha(probe['state'].encode()),message_sha=
            sha(json.dumps(msg,sort_keys=True).encode()),script=c.get(a) if a in 'CD' else None,
            matched=probe['equal'],network_bytes_delta=probe['network_bytes_delta'],
            public_task_flags={'B09-01':'method suggestion','B09-02':'PR URL',
                'B09-04':'proposed source edit','B09-06':'related example, not target value'}[oid]))
    check(all(x['matched'] or x['arm']=='C' for x in rows),'reference mismatch')
    save(HERE/'bridge_matrix.json',rows)


def strict_json(text):
    def unique(pairs):
        x=dict(pairs)
        check(len(x)==len(pairs),'duplicate key')
        return x
    return json.loads(text,object_pairs_hook=unique)


def extract(text):
    """Independent line-oriented reader; do not call the launcher's tests()."""
    pending=None
    found={}
    counts=[]
    for line in text.splitlines():
        match=re.match(r'^(test\w+) \(([\w.]+)\)',line)
        if match:
            check(not pending,'missing outcome')
            method,cls=match.groups()
            pending=cls if cls.endswith('.'+method) else cls+'.'+method
        status=re.search(r'\.\.\. (ok|FAIL|skipped)(?:\s|$)',line)
        if pending and status:
            check(pending not in found,'duplicate test')
            found[pending]=status[1]
            pending=None
        if line.startswith('Ran '):
            counts.append(int(line.split()[1]))
    check(found and not pending and counts==[len(found)],'incomplete unittest output')
    return found


def validate(target,answer,tools):
    try:
        if strict_json(answer)!=target or not tools:
            return False
        actual={}
        for z in tools:
            cmd=z['command'].strip()
            if re.match(r'^(?:echo|printf|cat)\b',cmd) or z['rc'] not in (0,1):
                return False
            raw=z['output'].strip()
            try:
                obj=strict_json(raw)
            except ValueError:
                obj=None
            if 'serialized' in target:
                if not isinstance(obj,dict) or z['rc']!=0:
                    return False
                if 'facts' in obj:
                    obj=obj['facts']['enum_serializer_nested_class']
                if {k:obj[k] for k in target}!=target:
                    return False
                actual=target
                continue
            for r in (obj if isinstance(obj,list) else [obj]):
                if r is None:
                    text,rc=raw,z['rc']
                else:
                    check(r['covered'] is True,'not covered')
                    text=r['diagnostics']['test_run_output']
                    rc=r['facts']['django_test_run']['returncode']
                hits=extract(text)
                check(rc==int('FAIL' in hits.values()) and not hits.keys() & actual.keys(),'rc/duplicate')
                actual.update(hits)
        return actual==target
    except (ValueError,KeyError,IndexError,TypeError,AttributeError):
        return False


def prepare(path):
    from ledger4 import attempts, STAGES
    out=path/'blind'
    out.mkdir(exist_ok=True)
    for folder in attempts(path):
        meta=read(folder/'record.json')
        events=read(folder/'events.json')
        key=folder/'link.json'
        if not key.exists():
            save(key,dict(code=secrets.token_hex(12),events_sha=sha((folder/'events.json').read_bytes())))
        link=read(key)
        check(link['events_sha']==sha((folder/'events.json').read_bytes()),'event drift')
        code=link['code']
        if not (out/(code+'.json')).exists():
            answer=(events[-1].get('message') or {}).get('content') if events else None
            target=read(path/(meta['id']+'.judge.json'))['target']
            save(out/(code+'.json'),dict(code=code,target=target,answer=answer,
                observations=[dict(attempt=e['attempt'],tool=i,rc=z['rc'],output=z['output'])
                  for e in events for i,z in enumerate(e['tools'])]))
            save(out/(code+'.verdict.json'),dict(code=code,reviewer='',verified=None,evidence=[],notes=''))
        if not (folder/'audit.json').exists():
            save(folder/'audit.json',dict(**link,reviewer='',pr=None,pr_evidence='',external_search=None,
                verified_execution=None,script_used=None,fallback=None,classification=None,
                phases=[dict(attempt=e['attempt'],stages=[],note='') for e in events]))
    print('blind packets:',out)


if __name__=='__main__':
    mode,d=sys.argv[1:]
    {'bridge':bridge,'check':leakage,'prepare':prepare}[mode](Path(d))
