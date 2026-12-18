import json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def paths():
    for pattern in ('scheme3_offline_rerun_20261207','resource_reduction_online_20261207'):
        yield from sorted(ROOT.glob(pattern+'/variants/*/runs/*/trajectory.json'))
def stream(messages):
    pending={}
    turn=0
    for m in messages:
        if m['role']=='assistant':
            turn+=1
            for c in m.get('tool_calls') or []:
                try: cmd=json.loads(c['function']['arguments'])['command']
                except (ValueError,KeyError,TypeError): cmd=''
                pending[c['id']]=cmd
        if m['role']=='tool':
            yield turn,pending.pop(m.get('tool_call_id'),''),m['content']
if __name__=='__main__':
    for p in paths():
        if 'django-' not in p.parent.name:continue
        for t,c,o in stream(json.loads(p.read_bytes())['messages']):
            if re.search('FailedTest|has no attribute|no tests ran|not found:|Cannot find test|no such test',o,re.I) and re.search('runtests|django_test|pytest|unittest|manage.py',c):
                print(p.parent.name,t,c[:150].replace('\n',' '),re.findall('.*(?:has no attribute|FailedTest|not found:).*',o)[:1].__str__()[:130])
