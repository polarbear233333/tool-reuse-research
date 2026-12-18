import json, os
from reuse_assets.django_test_runner import evaluate
def _main():
    try:
        cfg=json.loads(os.environ.get('REUSE_INPUT_JSON','{}'))
        if not isinstance(cfg,dict):raise ValueError('Input must be object')
        allowed=['django_test_discover']
        selected=cfg.get('operations',allowed)
        if not isinstance(selected,list) or not selected or not all(isinstance(x,str) for x in selected) or not set(selected)<=set(allowed):raise ValueError('unsupported operations')
        args=cfg.get('inputs')
        if args is None:args={x:{k:v for k,v in cfg.items() if k not in ('operations','inputs')} for x in selected}
        if not isinstance(args,dict):raise ValueError('inputs must be object')
        import ast
        from reuse_assets import django_test_runner as runner
        opts=args[selected[0]]
        mod=opts["module"]
        with open("tests/"+mod.replace(".","/")+".py") as f:
            tree=ast.parse(f.read())
        labels=[mod+"."+cls.name+"."+m.name for cls in tree.body if isinstance(cls,ast.ClassDef)
                for m in cls.body if isinstance(m,ast.FunctionDef) and m.name.startswith("test_") and opts["pattern"] in m.name]
        if not labels:
            raise ValueError("no matching methods")
        import inspect
        code=inspect.getsource(runner._run_single_test).replace("cmd.append('--parallel=1')","cmd.extend(['--parallel=1','-v','2'])")
        exec(code,vars(runner))
        results=[evaluate(["django_test_run"],{"django_test_run":{"label":label}}) for label in labels]
        print(json.dumps(results))
        return
        if not isinstance(result,dict):raise ValueError('evaluate result must be object')
        if len(selected)==1 and isinstance(result.get('facts'),dict) and selected[0] not in result['facts']:
            result=dict(result,facts={selected[0]:result['facts']})
        print(json.dumps(result,ensure_ascii=True,sort_keys=True))
    except Exception as exc:
        print(json.dumps({'covered':False,'facts':{},'errors':[type(exc).__name__+': '+str(exc)]}))
_main()
