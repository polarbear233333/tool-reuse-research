"""Run in the target checkout: python diagnose.py tests/test_x.py [--confirm]."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

class Evidence:
    def __init__(self):
        self.ids = []
        self.events = []
        self.errors = []

    def pytest_collection_finish(self, session):
        self.ids = [item.nodeid for item in session.items]
        self.paths = {item.nodeid: str(item.path.resolve()) for item in session.items}

    def pytest_collectreport(self, report):
        if report.failed or report.skipped:
            self.errors.append(str(report.longrepr)[-900:])

    def pytest_runtest_logreport(self, report):
        event = dict(id=report.nodeid, phase=report.when, outcome=report.outcome)
        if report.failed or report.skipped or hasattr(report, 'wasxfail'):
            event['detail'] = str(report.longrepr)[-1200:]
        if report.failed and report.when=='call':
            crash=getattr(report.longrepr,'reprcrash',None)
            if crash and crash.message:
                signature=[str(crash.path),crash.lineno,crash.message]
                event['signature']=hashlib.sha256(json.dumps(signature).encode()).hexdigest()
        self.events.append(event)

def worker(dest, targets):
    import pytest
    evidence = Evidence()
    code = pytest.main(['-q', '-p', 'no:cacheprovider', '--', *targets], plugins=[evidence])
    Path(dest).write_text(json.dumps(vars(evidence) | dict(code=int(code))))

def run(targets, timeout):
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        report = Path(tmp) / 'result'
        with tempfile.TemporaryFile(dir=tmp) as log:
            try:
                process = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                    '--worker', str(report), *targets], stdout=log, stderr=log,
                    timeout=timeout, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
            except subprocess.TimeoutExpired:
                return dict(status='timeout')
            log.seek(max(0, log.tell()-1000))
            tail = log.read().decode(errors='replace')
        if process.returncode or not report.exists():
            return dict(status='error', detail=tail)
        data = json.loads(report.read_text())
    ids = data['ids']
    events = data['events']
    result = dict(ids=ids, code=data['code'], issues=[e for e in events if 'detail' in e])
    phases = {node: [] for node in ids}
    for e in events:
        phases.setdefault(e['id'], []).append(e['phase'])
    if all('::' not in x for x in targets) and ids and set(data['paths'].values())!=set(targets):
        return result | dict(status='incomplete', detail=data['errors'] or tail)
    if data['errors'] or data['code'] not in (0,1,5):
        return result | dict(status='error', detail=data['errors'] or tail)
    if not ids:
        return result | dict(status='empty', detail=tail)
    if (len(set(ids)) != len(ids) or set(phases)!=set(ids)
            or any(p != ['setup','call','teardown'] for p in phases.values())
            or any(e['outcome']!='passed' and (e['phase']!='call' or e['outcome']!='failed')
                   or e['outcome']=='passed' and 'detail' in e for e in events)):
        return result | dict(status='incomplete', detail=tail)
    if data['code']==0 and not result['issues']:
        return result | dict(status='passed')
    if data['code']==1 and result['issues']:
        node = result['issues'][0]['id']
        if len(result['issues'])!=1:
            return result | dict(status='multiple')
        if '::' not in node or data['paths'].get(node) not in targets and all('::' not in x for x in targets):
            return result | dict(status='incomplete')
        result['target'] = data['paths'][node] + '::' + node.split('::',1)[1]
        return result | dict(status='failed')
    return result | dict(status='error', detail=tail)

def diagnose(files, confirm=False, timeout=60):
    if not files or any(not Path(f).is_file() or not f.endswith('.py')
                        or not Path(f).resolve().is_relative_to(Path.cwd()) for f in files):
        return dict(status='invalid_scope')
    first = run([str(Path(f).resolve()) for f in files], timeout)
    if confirm and first['status']=='failed':
        node = first['issues'][0]['id']
        second = run([first['target']], timeout)
        first['confirmation'] = second
        first['status'] = ('reproduced' if second.get('ids')==[node] and
                           second['status']=='failed' and
                           first['issues'][0].get('signature') and
                           first['issues'][0]['signature']==second['issues'][0].get('signature') else 'unconfirmed')
    return first

if __name__=='__main__':
    if sys.argv[1:2]==['--worker']:
        worker(sys.argv[2],sys.argv[3:])
    else:
        parser=argparse.ArgumentParser()
        parser.add_argument('files',nargs='+')
        parser.add_argument('--confirm',action='store_true')
        result=diagnose(**vars(parser.parse_args()))
        for stage in [result,result.get('confirmation',{})]:
            if 'ids' in stage:
                stage['selected']=len(stage.pop('ids'))
                stage.pop('target',None)
                stage['issue_count']=len(stage['issues'])
                stage['issues']=stage['issues'][:4]
        print(json.dumps(result,ensure_ascii=False))
        sys.exit(0 if result['status']=='passed' else 1)
