"""Read-only source lookup; never imports the target or runs tests."""
import ast
import re
import sys
from pathlib import Path

MODULE = r'[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*'
METHOD = r'test_\w+'

def lookup(root, module, method):
    if not re.fullmatch(MODULE, module) or not re.fullmatch(METHOD, method):
        raise ValueError('invalid test selector')
    base = (root / 'tests').resolve()
    path = base.joinpath(*module.split('.')).with_suffix('.py').resolve()
    if base not in path.parents:
        raise ValueError('outside tests')
    tree = ast.parse(path.read_bytes())
    names = [(f.name, c.name) for c in tree.body if isinstance(c, ast.ClassDef)
             for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
             and f.name.startswith('test_')]
    exact = [pair for pair in names if pair[0] == method]
    words = set(method[5:].split('_')) - {'', 'with', 'and', 'the', 'for'}
    matches = exact or sorted((p for p in names if words.intersection(p[0].split('_'))),
                              key=lambda p: -len(words.intersection(p[0].split('_'))))
    return ['%s.%s.%s' % (module,c,f) for f,c in matches]

if __name__ == '__main__':
    try:
        results = lookup(Path('/testbed'), *sys.argv[1:])
        print('Source candidates only (%d); no tests run.' % len(results), *results[:4], sep='\n')
    except (OSError, SyntaxError, ValueError, TypeError) as exc:
        sys.exit(str(exc)[:180])
