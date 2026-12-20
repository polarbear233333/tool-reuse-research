"""Isolated local runner. Callbacks may use the existing bash transport; no provider imported."""
import hashlib,json,subprocess,sys,time,shlex,copy
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def load(p):return json.loads(p.read_text())
def dump(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False)
def size(x):return len(dump(x).encode())
def sha(x):return hashlib.sha256(dump(x).encode()).hexdigest()
ARMS=load(HERE/'arms.json')
CFG=load(ROOT/'research/02_oracle/pilot4data/formal.json')
DEFAULT=load(ROOT/'docs/research/protocol_v1/defaults.json')
TOOL=CFG['tool']
CATALOG=[
 dict(id=k,operation=k,inputs=['data'],summary=t,keywords=w)
 for k,t,w in [('query','Temporary SQLite group sums','group sum'),('mock','Bind send calls and extract items lengths','calls lengths'),('checks','Independent JSON parse checks','json independently')]]
def legacy(query):
    sys.path.insert(0,str(ROOT/'scheme3_fixed60_20261127/base'))
    from harness.library import Catalog
    path=ROOT/'script_reuse_restart_20261118/library/variants/iteration_b08_v1'
    lib=Catalog(path/'original/manifest.json')
    return dict(protocol='operation_demand_v3',candidates=lib.search(query,5,load(path/'shared_capabilities.json'))[:5],
                selection='script_only_keyword',next='reuse describe ID; optional patterns only for a current operation')

def base_messages(goal,inputs,old=False):
    template=DEFAULT['with' if old else 'none']
    task=goal+' Inputs: '+dump(inputs)+'. Local operation only. Do not fix or submit. Return JSON facts.'
    return [dict(role='system',content=template['system_template']),
            dict(role='user',content=template['instance_template'].replace('{{task}}',task))]

def worker(op,args,version):
    r=subprocess.run([sys.executable,'-B',str(HERE/'components.py')],input=dump(dict(op=op,args=args,version=version)),
                     capture_output=True,text=True,timeout=60)
    if r.returncode:raise ValueError(r.stderr)
    return json.loads(r.stdout)

class Session:
    def __init__(self,case,arm,path,rep=1,attempt=1,version='original',options=None,router=None,catalog=None,execute=None):
        self.start=time.perf_counter()
        self.path=Path(path)
        self.path.mkdir(parents=True,exist_ok=False)
        self.id=self.path.name
        self.arm=arm
        self.guide=case.get("guidance","")
        self.opt={**ARMS[arm],**(options or {})}
        if version not in ('original','revised'):raise ValueError('unregistered version')
        if self.opt.get('oracle') and self.opt.get('trigger'):raise ValueError('conflicting routing')
        self.seq=self.calls=self.tools=self.failed=self.fallback=self.details=0
        self.evidence={}
        self.version=version
        self.selected=None
        self.catalog=CATALOG if catalog is None else catalog
        self.execute=execute or worker
        self.store=None
        self.visible_bytes=0
        self.script_messages=[]
        self.propagation_bytes=0
        self.script_errors=0
        self.fallback_after_failure=0
        self.visible=dict(goal=case['goal'],inputs=copy.deepcopy(case['visible_inputs']))
        self.history=base_messages(**self.visible)
        before=size(self.history)
        self.event('start',case_id=case['case_id'],arm=arm,rep=rep,attempt=attempt,version=version,
                   options=self.opt,config_hash=sha(CFG),component_hash=sha((HERE/'components.py').read_text()) if execute is None else sha(self.catalog))
        if self.opt.get('guide'):self.history[-1]['content']+='\n'+case['guidance']
        if self.opt.get('legacy'):
            self.history=base_messages(**self.visible,old=True)
            self.history.append(dict(role='user',content='Available reuse candidates:\n'+json.dumps(legacy(case['goal']),indent=2,ensure_ascii=False,sort_keys=True)+'\n'))
        if self.opt.get('oracle'):self.offer(case['operation'],'oracle')
        if router is None and self.opt.get('trigger'):
            from peer import trigger
            fn=trigger().recommend
            def router(prefix,entries):
                return fn(dict(**prefix,local_worker=execute is None and catalog is None),entries)
        self.router=router
        self.trigger()
        self.extra=size(self.history)-before
        self.event('ready',extra_bytes=self.extra,visible_hash=sha([self.history,TOOL]),init_s=self.elapsed())
    def elapsed(self):return time.perf_counter()-self.start
    def event(self,kind,**kw):
        self.seq+=1
        with (self.path/'events.jsonl').open('a') as f:
            print(dump(dict(kind=kind,seq=self.seq,run_id=self.id,elapsed_s=self.elapsed(),**kw)),file=f)
    def offer(self,key,reason):
        entry=next((c for c in self.catalog if c['id']==key),None)
        if entry is None:return
        self.selected=key
        card=entry['summary']+'. Optional bash: reuse-v1 run '+key+' (uses supplied inputs); reuse-v1 evidence ID for compact result details.'
        if self.version=='revised' and self.execute is worker:card+=' Check scope; unresolved facts require native verification.'
        self.history.append(dict(role='user',content=card))
        self.event('offer',script=key,reason=reason)
    def trigger(self):
        if not self.opt.get('trigger') or self.selected:return
        t=time.perf_counter()
        try:
            choice=self.router(dict(**self.visible,messages=copy.deepcopy(self.history)),copy.deepcopy(self.catalog))
            self.event('decision',choice=choice,seconds=time.perf_counter()-t)
            if choice['id']:self.offer(choice['id'],'prefix')
        except Exception as err:self.event('trigger_error',error=str(err),seconds=time.perf_counter()-t)
    def tool(self,cmd,native):
        self.tools+=1
        t=time.perf_counter()
        kind='native'
        try:
            if self.selected and cmd.startswith('reuse-v1 '):
                kind='script'
                _,verb,key=shlex.split(cmd)
                if verb=='evidence':
                    kind='detail';self.details+=1
                    if self.store is None:raise KeyError('missing evidence')
                    result=self.store.read(key)
                elif verb=='describe' and key==self.selected:
                    kind='describe'
                    result=dump(next(x for x in self.catalog if x['id']==key))
                elif verb=='run' and key==self.selected:
                    full=self.execute(key,self.visible['inputs'],self.version)
                    sys.path.insert(0,str(ROOT/'research/02_oracle'))
                    from evidence_interface.boundary import Store
                    if not self.store:self.store=Store(self.path/'evidence',self.id)
                    mode='evidence' if self.opt.get('compact') else 'full'
                    result=self.store.publish(dump(full),mode,operation=key,state=sha([self.visible['inputs'],self.version]))
                    if not json.loads(result).get('ok'):
                        self.failed+=1;self.script_errors+=1
                else:raise ValueError('not offered')
            else:
                if self.selected:self.fallback+=1
                if self.script_errors:self.fallback_after_failure+=1
                result=native(cmd)
            if kind!='native':self.visible_bytes+=len(result.encode())
            return result
        except Exception as err:
            self.failed+=1
            if kind=='script':self.script_errors+=1
            self.event('error',detail=str(err))
            result=dump(dict(ok=False,errors=[type(err).__name__],fallback='native'))
            return result
        finally:
            self.event('tool',tool=kind,command=cmd,result=locals().get('result'),seconds=time.perf_counter()-t)
    def run(self,model,native,judge,simulation=True):
        usage=[];fact=accepted=None;cost=tools=prop=0;error=None
        status='failed';seen=set();rounds=0
        try:
            while True:
                rounds+=1
                payload=dict(messages=copy.deepcopy(self.history),tools=[TOOL],model=CFG['model']['model_name'],**CFG['model']['model_kwargs'])
                self.propagation_bytes+=sum(n for turn,n in self.script_messages if rounds>turn+1)
                self.event('request',round=rounds,payload=payload,component_bytes=self.visible_bytes)
                start=time.perf_counter()
                try:res=model(payload)
                finally:cost+=time.perf_counter()-start
                self.event('response',round=rounds,data=res,seconds=time.perf_counter()-start)
                if not simulation:
                    if res['id'] in seen:raise ValueError('duplicate response')
                    seen.add(res['id'])
                    u=res['usage']
                    if not 0<=u['cached']<=u['input']:raise ValueError('cache')
                    usage.append(u)
                msg=res['message']
                self.history.append(msg)
                if not msg.get('tool_calls'):
                    if judge(msg['content']):
                        accepted=rounds;status='passed'
                        if fact is None:fact=rounds
                    break
                
                for call in msg['tool_calls']:
                    cmd=json.loads(call['function']['arguments'])['command']
                    start=time.perf_counter()
                    last=self.visible_bytes
                    result=self.tool(cmd,native)
                    if self.visible_bytes>last:self.script_messages.append((rounds,self.visible_bytes-last))
                    tools+=time.perf_counter()-start
                    self.history.append(dict(role='tool',content=result,tool_call_id=call['id']))
                    if fact is None and judge(result):fact=rounds
                self.trigger()
                prop+=self.visible_bytes
        except Exception as exc:
            error=type(exc).__name__;self.event('failure',error=error,detail=str(exc))
        def metric(k):
            return sum(u[k] for u in usage) if not simulation and len(usage)==rounds else None
        i,o,c=map(metric,('input','output','cached'))
        z=dict(run_id=self.id,arm=self.arm,status=status,error=error,operation_ok=bool(accepted),task_resolved=None,
               input=i,cached=c,uncached=None if i is None else i-c,output=o,total=None if i is None else i+o,
               api=0 if simulation else rounds,simulation=simulation,turns=rounds,tools=self.tools,
               fact= fact,accepted=accepted,post_fact=None if fact is None else rounds-fact,
               model_s=None if simulation else cost,callback_s=cost,tool_s=tools,wall_s=self.elapsed(),
               prefix_bytes=self.extra,script_result_exposure_bytes=prop,script_result_repeat_bytes=self.propagation_bytes,script_prefix_tokens=None,script_carry_tokens=None,
               failures=self.failed,script_errors=self.script_errors,fallback_after_failure=self.fallback_after_failure,native_after_offer=self.fallback,details=self.details)
        self.event('end',**{k:v for k,v in z.items() if k!='run_id'})
        (self.path/'summary.json').write_text(dump(z))
        return z
