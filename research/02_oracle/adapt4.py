"""Generic package transformations, no benchmark answers or test IDs."""
def adapt(src,kind):
    if kind=='enum':
        return src.replace('print(json.dumps(result,ensure_ascii=True,sort_keys=True))',
          '''if not result.get("covered"):
            raise ValueError(result.get("errors"))
        facts=result["facts"][selected[0]]
        print(json.dumps({k:facts[k] for k in ("serialized","imports")},sort_keys=True))''')
    if kind=='run':
        return src.replace('result=evaluate(selected,args)', '''from reuse_assets import django_test_runner as runner
        import inspect
        code=inspect.getsource(runner._run_single_test)
        code=code[:code.index("    if not isinstance(label")] + code[code.index("    runtests ="):]
        code=code.replace("cmd.append('--parallel=1')","cmd.extend(['--parallel=1','-v','2'])")
        exec(code,vars(runner))
        result=evaluate(selected,args)''')
    return src.replace('result=evaluate(selected,args)', '''import ast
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
        return''')
