"""P0-2: exact local Django selector recovery. Run from checkout root."""
import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

def evidence(text, code, target):
    counts = re.findall(r'(?m)^Ran (\d+) tests? in ', text)
    lines = re.findall(r'(?m)^(test_\w+) \(([\w.]+)\) \.\.\. (.+)$', text)
    nodes = [owner if owner.endswith('.'+method) else owner+'.'+method
             for method, owner, outcome in lines if '_FailedTest' not in owner]
    result = dict(count=int(counts[0]) if len(counts)==1 else None,
                  node_ids=nodes, returncode=code, detail=text[-1200:])
    if '_FailedTest' in text or 'Failed to import test module' in text:
        result.update(status='load_error', count=0 if not nodes else None)
    elif counts==['0']:
        result.update(status='empty')
    elif counts!=['1'] or nodes!=[target] or len(lines)!=1:
        result.update(status='unverified')
    elif lines[0][2]=='ok' and code==0 and re.search(r'(?m)^OK$',text):
        result.update(status='passed')
    elif lines[0][2]=='FAIL' and code==1 and 'FAILED (failures=1)' in text:
        result.update(status='failed')
    elif lines[0][2].startswith('skipped'):
        result.update(status='skipped')
    else:
        result.update(status='unverified')
    return result

def resolve(module, method, error_type, evidence_round, root=Path('.')):
    row=dict(module=module, method=method, error_type=error_type,
             evidence_round=evidence_round, candidates=[], node_ids=[], count=0,
             status='invalid', returncode=None, detail='')
    if (not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*',module)
        or not re.fullmatch(r'test_\w+',method) or evidence_round<1
        or error_type not in ('missing_class','missing_method')):
        return row
    base=(root/'tests').resolve()
    path=base.joinpath(*module.split('.')).with_suffix('.py').resolve()
    if base not in path.parents or base.parent!=root.resolve():
        return row
    try:
        tree=ast.parse(path.read_bytes())
        row['candidates']=[module+'.'+c.name+'.'+method for c in tree.body
            if isinstance(c,ast.ClassDef) for f in c.body
            if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)) and f.name==method]
        if len(row['candidates'])!=1:
            row['status']='ambiguous' if row['candidates'] else 'not_found'
            return row
        target=row['candidates'][0]
        p=subprocess.run([sys.executable,'runtests.py','--parallel=1','-v','2',target],
            cwd=str(base),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            universal_newlines=True,errors='replace')
        row.update(evidence(p.stdout,p.returncode,target))
    except (OSError,SyntaxError,ValueError) as exc:
        row.update(status='load_error',detail=str(exc)[-500:])
    return row

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('module')
    p.add_argument('method')
    p.add_argument('--error-type',required=True)
    p.add_argument('--evidence-round',type=int,required=True)
    row=resolve(**vars(p.parse_args()))
    print(json.dumps(row))
    sys.exit(0 if row['status']=='passed' else 1)
