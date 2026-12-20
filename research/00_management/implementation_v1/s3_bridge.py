"""Local extension for an externally constructed S3 harness. Does not create a model."""
import sys,time,copy,json
from pathlib import Path
from pipeline import ROOT,Session,sha
base=ROOT/'scheme3_fixed60_20261127/base'
sys.path[:0]=[str(base),str(base/'legacy_snapshot/src')]
from harness.runtime import ReuseAgent,ReuseEnvironment

class V1Environment(ReuseEnvironment):
    extension=None
    def execute(self,action,cwd='',*,timeout=None):
        side=self.extension
        command=action.get('command','').strip()
        start=time.monotonic()
        original=True
        try:
            if side and side.selected and command.startswith('reuse-v1 '):
                original=False
                return dict(output=side.tool(command,None),returncode=0)
            return super().execute(action,cwd=cwd,timeout=timeout)
        finally:
            if side and original:
                side.event('s3_native_tool',seconds=time.monotonic()-start,command=command)

class V1Agent(ReuseAgent):
    """C leaves search, patterns, source, adaptation, and tool execution with ReuseAgent."""
    def bind(self,side):
        if self.n_calls or self.config.initial_diagnostic_observation_path:
            raise ValueError('requires clean history')
        if (self.config.reuse_mode!='none')!=(side.arm=='C'):
            raise ValueError('unexpected automatic library')
        self.side=side
        self.env.extension=side
        self.announced=False
    def query(self):
        s=self.side
        if s.arm=='F' and self.n_calls and not s.selected:
            # Avoid raw_output, extra.response, events and hidden metadata.
            s.history=[{k:v for k,v in msg.items() if k in ('role','content','tool_calls','tool_call_id')}
                       for msg in self.messages]
            s.trigger()
        if s.selected and not self.announced:
            card=next(m['content'] for m in reversed(s.history)
                      if m['role']=='user' and 'Optional bash: reuse-v1 run ' in m['content'])
            self.add_messages(self.model.format_message(role='user',content=card))
            self.announced=True
        if s.arm=='B' and not self.n_calls:
            self.add_messages(self.model.format_message(role='user',content=s.guide))
        s.event('s3_query_start',turn=self.n_calls+1)
        start=time.perf_counter()
        try:
            msg=super().query()
            r=msg.get('extra',{}).get('response',{})
            s.event('s3_response',turn=self.n_calls,seconds=time.perf_counter()-start,
                    provider_id=r.get('id'),usage=r.get('usage'),tools=len(msg.get('tool_calls') or []))
            return msg
        except Exception as e:
            s.event('s3_query_failure',seconds=time.perf_counter()-start,error=type(e).__name__)
            raise

def parity():
    """Exercise real base step/query/execute_actions with injected deterministic model and environment."""
    import tempfile
    from types import SimpleNamespace
    from pipeline import HERE,load,base_messages
    class Fake:
        def query(self,msgs):
            snapshots.append(copy.deepcopy(msgs))
            return dict(role='assistant',content='',extra=dict(actions=[dict(command='pwd')]))
        def format_observation_messages(self,msg,outputs,template):return [dict(role='tool',content=outputs[0]['output'])]
        def format_message(self,**kw):return kw
    class Env:
        def execute(self,a):
            assert a==dict(command='pwd')
            return dict(output='/testbed',returncode=0)
    c=load(HERE/'fixtures.json')[0]
    with tempfile.TemporaryDirectory() as tmp:
        seen=[]
        for cls in (ReuseAgent,V1Agent):
            snapshots=[]
            ag=object.__new__(cls)
            ag.model=Fake();ag.env=Env();ag.n_calls=ag.cost=0
            ag.config=SimpleNamespace(reuse_mode='none',initial_diagnostic_observation_path=None,step_limit=0,cost_limit=0,wall_time_limit_seconds=0)
            ag.messages=base_messages(c['goal'],c['visible_inputs'])
            ag.get_template_vars=lambda:{}
            ag.add_messages=lambda *ms:ag.messages.extend(ms)
            if cls==V1Agent:
                ag.bind(Session(c,'F',Path(tmp)/'off',router=lambda v,t:dict(id=None,reason='no match')))
            ag.step();ag.step();seen.append(snapshots)
        assert seen[0]==seen[1]
        print('base and no-offer V1: identical model messages across two steps',sha(seen[0]))
if __name__=='__main__':parity()
