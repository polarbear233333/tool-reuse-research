import json
import os
import sys
import importlib
import inspect
import unittest
import subprocess
import re


def _run_single_test(testbed, label, settings_mod, timeout=120, diagnostics=None):
    """Run a single Django test method via tests/runtests.py.

    Returns a facts dict. Raises ValueError for invalid label/settings.
    """
    if not isinstance(testbed, str) or not testbed:
        raise ValueError('testbed must be nonempty string')
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 120:
        raise ValueError('timeout must be positive and at most 120 seconds')
    if not label:
        raise ValueError("missing label")
    if not isinstance(label, str) or label.count('.') < 2 or not label.rsplit('.', 1)[-1].startswith('test_'):
        raise ValueError("require_single_test_method_label")

    runtests = os.path.join(testbed, 'tests', 'runtests.py')
    if not os.path.isfile(runtests):
        raise ValueError("runtests.py not found")

    cmd = [sys.executable, runtests]
    if settings_mod:
        cmd.append('--settings=%s' % settings_mod)
    cmd.append('--parallel=1')
    cmd.append(label)

    try:
        proc = subprocess.run(
            cmd,
            cwd=os.path.join(testbed, 'tests'),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            timeout=timeout
        )
    except subprocess.TimeoutExpired:
        raise ValueError("test execution timed out after %s seconds" % timeout)
    except Exception as e:
        raise ValueError(str(e))

    out = proc.stdout or ''
    ran = failures = errors = None
    for line in out.splitlines():
        line = line.strip()
        if line.startswith('Ran '):
            parts = line.split()
            try:
                ran = int(parts[1])
            except (ValueError, IndexError):
                pass
        if line.startswith('FAILED'):
            mf = re.search(r'failures=(\d+)', line)
            me = re.search(r'errors=(\d+)', line)
            failures = int(mf.group(1)) if mf else 0
            errors = int(me.group(1)) if me else 0

    if diagnostics is not None:
        diagnostics['test_run_output'] = out
    if not ran or '_FailedTest' in out or 'Failed to import test module' in out:
        raise ValueError('requested test unavailable or no real tests executed')
    return {
        'returncode': proc.returncode,
        'label': label,
        'settings': settings_mod,
        'tests_run': ran,
        'failures': failures,
        'errors': errors
    }


def _discover_tests(testbed, module_name, pattern):
    """Discover real test classes/methods in a Django test module.

    Returns a facts dict. Raises ValueError for invalid module/pattern.
    """
    if not module_name:
        raise ValueError("missing module")

    tests_dir = os.path.join(testbed, 'tests')
    sys.path.insert(0, tests_dir)
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'test_sqlite')
    import django
    django.setup()

    try:
        mod = importlib.import_module(module_name)
    except Exception as e:
        raise ValueError("import failed: %s: %s" % (type(e).__name__, e))

    classes = []
    for name, obj in inspect.getmembers(mod, inspect.isclass):
        if issubclass(obj, unittest.TestCase) and obj.__module__ == module_name:
            methods = [m for m in dir(obj) if m.startswith('test_')]
            if pattern and pattern not in name and not any(pattern in m for m in methods):
                continue
            classes.append({
                'class': name,
                'module': obj.__module__,
                'methods': methods,
                'dotted_class': '%s.%s' % (module_name, name),
            })

    return {
        'module': module_name,
        'pattern': pattern,
        'classes': classes
    }


def evaluate(operations, inputs):
    """Evaluate selected operations.

    operations: list of operation IDs to run.
    inputs: dict mapping operation_id to its JSON object arguments.

    Returns dict with covered, facts, errors.
    """
    result = {
        'covered': False,
        'facts': {},
        'errors': []
    }

    if not isinstance(operations, list) or not operations or not all(isinstance(x, str) for x in operations) or len(set(operations)) != len(operations) or not isinstance(inputs, dict):
        result['errors'].append('nonempty unique string operations and object inputs required')
        return result

    # Determine testbed from first operation input that has it, else default.
    testbed = '/testbed'
    for op_id in operations:
        if op_id in inputs and isinstance(inputs[op_id], dict) and 'testbed' in inputs[op_id]:
            testbed = inputs[op_id]['testbed']
            break

    any_covered = False
    result['diagnostics'] = {}
    discovered = None
    shared = 'django_test_discover' in operations and 'django_test_run' in operations
    if shared:
        try:
            discover_args = inputs['django_test_discover']
            run_args = inputs['django_test_run']
            if not isinstance(discover_args, dict) or not isinstance(run_args, dict):
                raise ValueError('merged discovery/run requires object inputs')
            if discover_args.get('testbed', testbed) != run_args.get('testbed', testbed):
                raise ValueError('merged operations require same checkout')
            discovered = _discover_tests(testbed, discover_args.get('module'), discover_args.get('pattern', ''))
            labels = {c['dotted_class'] + '.' + method for c in discovered['classes'] for method in c['methods']}
            if run_args.get('label') not in labels:
                raise ValueError('requested test label absent from actual selected discovery results')
            result['diagnostics']['run_label_validated_by_discovery'] = True
            result['diagnostics']['available_discovered_methods'] = len(labels)
        except Exception as exc:
            result['errors'].append(type(exc).__name__ + ': ' + str(exc))
            return result

    for op_id in operations:
        if op_id not in inputs:
            result['errors'].append('missing input for operation %s' % op_id)
            continue
        args = inputs[op_id]
        if not isinstance(args, dict):
            result['errors'].append('input for %s must be object' % op_id)
            continue

        try:
            if op_id == 'django_test_run':
                label = args.get('label')
                settings_mod = args.get('settings')
                timeout = args.get('timeout', 120)
                facts = _run_single_test(args.get('testbed', '/testbed'), label, settings_mod, timeout, result['diagnostics'])
                result['facts'][op_id] = facts
                any_covered = True
            elif op_id == 'django_test_discover':
                module_name = args.get('module')
                pattern = args.get('pattern', '')
                facts = discovered if shared else _discover_tests(args.get('testbed', '/testbed'), module_name, pattern)
                result['facts'][op_id] = facts
                any_covered = True
            else:
                result['errors'].append('unknown operation %s' % op_id)
        except ValueError as e:
            result['errors'].append(str(e))
        except Exception as e:
            result['errors'].append('unexpected error in %s: %s' % (op_id, e))

    result['covered'] = any_covered and not result['errors'] and len(result['facts']) == len(operations)
    return result
