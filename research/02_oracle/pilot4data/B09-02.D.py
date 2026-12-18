import json, os
from reuse_assets.django_test_runner import evaluate
def _main():
    try:
        cfg=json.loads(os.environ.get('REUSE_INPUT_JSON','{}'))
        if not isinstance(cfg,dict):raise ValueError('Input must be object')
        allowed=['django_test_run']
        selected=cfg.get('operations',allowed)
        if not isinstance(selected,list) or not selected or not all(isinstance(x,str) for x in selected) or not set(selected)<=set(allowed):raise ValueError('unsupported operations')
        args=cfg.get('inputs')
        if args is None:args={x:{k:v for k,v in cfg.items() if k not in ('operations','inputs')} for x in selected}
        if not isinstance(args,dict):raise ValueError('inputs must be object')
        from reuse_assets import django_test_runner as runner
        import inspect
        code=inspect.getsource(runner._run_single_test)
        code=code[:code.index("    if not isinstance(label")] + code[code.index("    runtests ="):]
        code=code.replace("cmd.append('--parallel=1')","cmd.extend(['--parallel=1','-v','2'])")
        exec(code,vars(runner))
        result=evaluate(selected,args)
        if not isinstance(result,dict):raise ValueError('evaluate result must be object')
        if len(selected)==1 and isinstance(result.get('facts'),dict) and selected[0] not in result['facts']:
            result=dict(result,facts={selected[0]:result['facts']})
        print(json.dumps(result,ensure_ascii=True,sort_keys=True))
    except Exception as exc:
        print(json.dumps({'covered':False,'facts':{},'errors':[type(exc).__name__+': '+str(exc)]}))
_main()
