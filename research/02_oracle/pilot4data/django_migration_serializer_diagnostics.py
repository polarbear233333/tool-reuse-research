import json
import sys
import types
import enum


def evaluate(operations, inputs):
    """
    Evaluate selected Django migration serializer diagnostics.

    operations: list of operation IDs to run.
    inputs: dict mapping operation_id to its JSON object arguments.

    Returns dict with covered, facts, errors.
    """
    result = {
        "covered": False,
        "facts": {},
        "errors": []
    }

    # Lazy imports and setup
    try:
        import django
        from django.conf import settings
        if not settings.configured:
            settings.configure(INSTALLED_APPS=[], DATABASES={})
        django.setup()
        from django.db.migrations.serializer import serializer_factory
        from django.db import models
    except Exception as e:
        result["errors"].append(f"Django setup failed: {e}")
        return result

    # Shared module registry to avoid duplicate module creation
    module_registry = {}
    previous_modules = {}
    module_reuses = [0]

    def get_or_create_module(module_name):
        if module_name in module_registry:
            module_reuses[0] += 1
            return module_registry[module_name]
        previous_modules[module_name] = (module_name in sys.modules, sys.modules.get(module_name))
        mod = types.ModuleType(module_name)
        sys.modules[module_name] = mod
        module_registry[module_name] = mod
        return mod

    # Define operation handlers
    def op_type_serializer(args):
        module_name = args.get('module_name')
        outer_name = args.get('outer_name')
        inner_name = args.get('inner_name')
        if not all(isinstance(x, str) and x for x in [module_name, outer_name, inner_name]):
            raise ValueError('module_name, outer_name, inner_name must be non-empty strings')
        mod = get_or_create_module(module_name)
        exec('class %s:\n    class %s:\n        pass' % (outer_name, inner_name), mod.__dict__)
        inner_cls = getattr(getattr(mod, outer_name), inner_name)
        serialized, imports = serializer_factory(inner_cls).serialize()
        return {
            'serialized': serialized,
            'imports': sorted(imports),
            'qualname': inner_cls.__qualname__,
            'name': inner_cls.__name__,
            'module': inner_cls.__module__
        }

    def op_field_deconstruct(args):
        module_name = args.get('module_name')
        outer_name = args.get('outer_name')
        inner_name = args.get('inner_name')
        max_length = args.get('max_length')
        if not all(isinstance(x, str) and x for x in [module_name, outer_name, inner_name]):
            raise ValueError('module_name, outer_name, inner_name must be non-empty strings')
        if not isinstance(max_length, int) or max_length <= 0:
            raise ValueError('max_length must be a positive integer')
        mod = get_or_create_module(module_name)
        exec('from django.db import models\nclass %s:\n    class %s(models.CharField):\n        pass' % (outer_name, inner_name), mod.__dict__)
        inner_cls = getattr(getattr(mod, outer_name), inner_name)
        field = inner_cls(max_length=max_length)
        name, path, args, kwargs = field.deconstruct()
        return {
            'deconstruct_path': path,
            'args': args,
            'kwargs': kwargs,
            'qualname': inner_cls.__qualname__,
            'name': inner_cls.__name__,
            'module': inner_cls.__module__
        }

    def op_enum_serializer(args):
        module_name = args.get('module_name')
        outer_name = args.get('outer_name')
        inner_name = args.get('inner_name')
        member_name = args.get('member_name')
        if not all(isinstance(x, str) and x for x in [module_name, outer_name, inner_name, member_name]):
            raise ValueError('module_name, outer_name, inner_name, member_name must be non-empty strings')
        mod = get_or_create_module(module_name)
        exec('import enum\nclass %s:\n    class %s(enum.Enum):\n        %s = 1' % (outer_name, inner_name, member_name), mod.__dict__)
        inner_cls = getattr(getattr(mod, outer_name), inner_name)
        member = getattr(inner_cls, member_name)
        serialized, imports = serializer_factory(member).serialize()
        return {
            'serialized': serialized,
            'imports': sorted(imports),
            'qualname': inner_cls.__qualname__,
            'name': inner_cls.__name__,
            'module': inner_cls.__module__
        }

    def op_function_type_serializer(args):
        module_name = args.get('module_name')
        outer_name = args.get('outer_name')
        method_name = args.get('method_name')
        if not all(isinstance(x, str) and x for x in [module_name, outer_name, method_name]):
            raise ValueError('module_name, outer_name, method_name must be non-empty strings')
        mod = get_or_create_module(module_name)
        exec('class %s:\n    @classmethod\n    def %s(cls):\n        pass' % (outer_name, method_name), mod.__dict__)
        outer_cls = getattr(mod, outer_name)
        method = getattr(outer_cls, method_name)
        serialized, imports = serializer_factory(method).serialize()
        return {
            'serialized': serialized,
            'imports': sorted(imports),
            'qualname': method.__qualname__,
            'name': method.__name__,
            'module': method.__module__
        }

    handlers = {
        'type_serializer_nested_class': op_type_serializer,
        'field_deconstruct_nested_class': op_field_deconstruct,
        'enum_serializer_nested_class': op_enum_serializer,
        'function_type_serializer_nested_method': op_function_type_serializer,
    }

    # Execute selected operations
    for op_id in operations:
        if op_id not in handlers:
            result["errors"].append(f"Unknown operation: {op_id}")
            continue
        if op_id not in inputs:
            result["errors"].append(f"Missing input for operation: {op_id}")
            continue
        try:
            facts = handlers[op_id](inputs[op_id])
            result["facts"][op_id] = facts
            result["covered"] = True
        except Exception as e:
            result["errors"].append(f"{op_id}: {e}")

    for module_name, (existed, previous) in previous_modules.items():
        if existed:
            sys.modules[module_name] = previous
        else:
            sys.modules.pop(module_name, None)
    result['diagnostics'] = {
        'module_reuses': module_reuses[0],
        'module_bindings_restored': all(
            (name in sys.modules) == existed and (not existed or sys.modules.get(name) is previous)
            for name, (existed, previous) in previous_modules.items()
        )
    }
    return result
