"""P0-2 proposal only. Inputs from a trusted runner adapter, not raw logs."""
import ast
import re
from pathlib import Path
from trigger import LABEL,ERROR

def propose(*, root, repo, mounted, turn, label, output, single, known,
            allow_rebind, seen):
    if (repo!='django/django' or not mounted or turn<1 or not single or known
            or not allow_rebind or '_FailedTest' not in output):
        return None
    match=LABEL.fullmatch(label)
    if not match:
        return None
    mod,cls,fn=match.groups()
    err=set(ERROR.findall(output))
    if err=={('module',mod,cls)}:
        kind='missing_class'
    elif err=={('type object',cls,fn)}:
        kind='missing_method'
    else:
        return None
    key=(label,kind)
    if key in seen:
        return None
    try:
        base=(Path(root)/'tests').resolve()
        path=base.joinpath(*mod.split('.')).with_suffix('.py').resolve()
        if base.parent!=Path(root).resolve() or base not in path.parents or not (base/'runtests.py').is_file():
            return None
        tree=ast.parse(path.read_bytes())
        owners=[c.name for c in tree.body if isinstance(c,ast.ClassDef)
                for f in c.body if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)) and f.name==fn]
    except (OSError,ValueError,RuntimeError,SyntaxError):
        return None
    if len(owners)!=1 or owners[0]==cls:
        return None
    seen.add(key)
    return dict(argv=['python','/opt/reuse/resolve.py',mod,fn,'--error-type',kind,
                      '--evidence-round',str(turn)],expected=mod+'.'+owners[0]+'.'+fn)

def accepted(plan,row):
    args=plan['argv']
    return (row.get('module')==args[2] and row.get('method')==args[3]
            and row.get('error_type')==args[5] and row.get('evidence_round')==int(args[7])
            and row.get('candidates')==row.get('node_ids')==[plan['expected']]
            and row.get('count')==1 and (row.get('status'),row.get('returncode'))
            in {('passed',0),('failed',1)})
