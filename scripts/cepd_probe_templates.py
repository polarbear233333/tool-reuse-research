"""Reviewed in-memory probes; model responses never supply executable code."""
from __future__ import annotations

import copy
import re
import textwrap

SCHEMA = {'facts': {'feature': {'type': 'bool'}, 'size': {'type': 'integer', 'min': 0, 'max': 256},
                    'kind': {'type': 'enum', 'values': ['none', 'text', 'mapping', 'sql', 'scalar']}}}
DJANGO_SETUP = '''
from django.conf import settings
settings.configure(INSTALLED_APPS=['django.contrib.contenttypes'], DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}})
import django
django.setup()
from django.db import models, connection
from django.db.models import Q, Sum, Value, FilteredRelation
'''
PARENT_CHILD = '''
class Parent(models.Model):
    value = models.IntegerField()
    class Meta:
        app_label = 'probe'
class Child(models.Model):
    parent = models.ForeignKey(Parent, on_delete=models.CASCADE)
    class Meta:
        app_label = 'probe'
'''
CATALOG = {
    'orm.lazy_value': {
        'capability': 'django_orm', 'api': 'IntegerField.get_prep_value',
        'description': 'SimpleLazyObject integer-field value preparation, plain and lazy inputs; feature reports scalar type.',
        'setup': DJANGO_SETUP + '\nfrom django.utils.functional import SimpleLazyObject\n',
        'cases': [
            ('plain', 'result = models.IntegerField().get_prep_value(7)\nfeature = isinstance(result, int)\nsize = 1\nkind = "scalar"'),
            ('lazy', 'result = models.IntegerField().get_prep_value(SimpleLazyObject(lambda: 7))\nfeature = isinstance(result, int)\nsize = 1\nkind = "scalar"'),
        ],
    },
    'orm.aggregate_default': {
        'capability': 'django_orm', 'api': 'QuerySet.annotate/aggregate',
        'description': 'Aggregate default after annotate on in-memory SQLite, populated and empty inputs; reports mapping shape and exceptions.',
        'setup': DJANGO_SETUP + '''
class Sample(models.Model):
    value = models.IntegerField()
    class Meta:
        app_label = 'probe'
with connection.schema_editor() as editor:
    editor.create_model(Sample)
Sample.objects.create(value=7)
''',
        'cases': [
            ('populated', 'result = Sample.objects.annotate(marker=Value(1)).aggregate(total=Sum("value", default=0))\nfeature = isinstance(result, dict)\nsize = len(result)\nkind = "mapping"'),
            ('empty', 'result = Sample.objects.filter(value__lt=0).annotate(marker=Value(1)).aggregate(total=Sum("value", default=0))\nfeature = isinstance(result, dict)\nsize = len(result)\nkind = "mapping"'),
        ],
    },
    'orm.related_in': {
        'capability': 'django_orm', 'api': 'QuerySet.filter/Q/Query.sql_with_params',
        'description': 'Annotated related __in subquery structure, single and OR-composed filters; feature reports where-clause presence, size counts children; no raw SQL.',
        'setup': DJANGO_SETUP + PARENT_CHILD + '\ninner = Parent.objects.annotate(marker=Value(1))\n',
        'cases': [
            ('single', 'query = Child.objects.filter(parent__in=inner)\nquery.query.sql_with_params()\nfeature = bool(query.query.where.children)\nsize = len(query.query.where.children)\nkind = "sql"'),
            ('or', 'query = Child.objects.filter(Q(parent__in=inner) | Q(parent__value=2))\nquery.query.sql_with_params()\nfeature = bool(query.query.where.children)\nsize = len(query.query.where.children)\nkind = "sql"'),
        ],
    },
    'orm.filtered_aliases': {
        'capability': 'django_orm', 'api': 'FilteredRelation/QuerySet.annotate',
        'description': 'Multiple FilteredRelation filters on the same relation, single and paired aliases; feature reports separate joins, size counts aliases.',
        'setup': DJANGO_SETUP + PARENT_CHILD,
        'cases': [
            ('single', 'query = Child.objects.annotate(first=FilteredRelation("parent", condition=Q(parent__value=1))).values("first__value")\nquery.query.sql_with_params()\nsize = len(query.query.alias_map)\nfeature = size > 1\nkind = "sql"'),
            ('paired', 'query = Child.objects.annotate(first=FilteredRelation("parent", condition=Q(parent__value=1)), second=FilteredRelation("parent", condition=Q(parent__value=2))).values("first__value", "second__value")\nquery.query.sql_with_params()\nsize = len(query.query.alias_map)\nfeature = size > 2\nkind = "sql"'),
        ],
    },
    'printer.mathml_symbol': {
        'capability': 'sympy_printer', 'api': 'sympy.printing.mathml.mathml',
        'description': 'MathML presentation plain/digit-suffixed symbol names; feature reports subscript element, size counts identifier tags.',
        'setup': 'from sympy import Symbol\nfrom sympy.printing.mathml import mathml\n',
        'cases': [
            ('plain', 'result = mathml(Symbol("z"), printer="presentation")\nfeature = "<msub>" in result\nsize = result.count("<mi>")\nkind = "text"'),
            ('digit_suffix', 'result = mathml(Symbol("z7"), printer="presentation")\nfeature = "<msub>" in result\nsize = result.count("<mi>")\nkind = "text"'),
        ],
    },
    'printer.latex_subs': {
        'capability': 'sympy_printer', 'api': 'sympy.printing.latex/ Subs',
        'description': 'LaTeX Subs with additive inner expression, standalone and multiplied; feature reports delimiters, size counts opening delimiters.',
        'setup': 'from sympy import Symbol, Subs, latex\nleft = Symbol("u")\nright = Symbol("v")\ninner = Subs(left + right, left, 2)\n',
        'cases': [
            ('standalone', 'result = latex(inner)\nfeature = chr(92) + "left(" in result\nsize = result.count(chr(92) + "left(")\nkind = "text"'),
            ('multiplied', 'result = latex(3 * inner)\nfeature = chr(92) + "left(" in result\nsize = result.count(chr(92) + "left(")\nkind = "text"'),
        ],
    },
}


def catalog_for(capability: str) -> list[dict]:
    return [{'template_id': identity, 'description': item['description'], 'api': item['api'],
             'partitions': [name for name, body in item['cases']]}
            for identity, item in CATALOG.items() if item['capability'] == capability]


def render_template(template_id: str, probe_ids: list[str]) -> str:
    item = CATALOG[template_id]
    if len(probe_ids) != len(item['cases']) or any(not re.fullmatch(r'[A-Za-z0-9_.-]{1,159}', identity) for identity in probe_ids):
        raise ValueError('template probe identity mismatch')
    parts = ['import json\nobservations = []\n', 'try:\n', textwrap.indent(item['setup'].strip() + '\n', '    '),
             '    setup_error = None\nexcept Exception as error:\n    setup_error = type(error).__name__\n']
    for identity, (partition, body) in zip(probe_ids, item['cases']):
        initial = {'probe': identity, 'status': 'error', 'error_type': None, 'shape': 'none', 'enum': 'exception',
                   'length': 0, 'facts': {'feature': False, 'size': 0, 'kind': 'none'}}
        parts.extend(['row = ' + repr(initial) + '\n', 'if setup_error is not None:\n    row["error_type"] = setup_error\nelse:\n    try:\n',
                      textwrap.indent(body + '\n', '        '),
                      '        row.update(status="ok", error_type=None, shape="record", enum="nonempty", length=min(256, max(0, int(size))))\n',
                      '        row["facts"] = {"feature": bool(feature), "size": min(256, max(0, int(size))), "kind": kind}\n',
                      '    except Exception as error:\n        row["error_type"] = type(error).__name__\n', 'observations.append(row)\n'])
    parts.append('print(json.dumps({"observations": observations}, separators=(",", ":")))\n')
    return ''.join(parts)


def compile_plan(response: dict, cards: list[dict], capability: str) -> dict:
    if set(response) != {'capability', 'selections'} or response['capability'] != capability:
        raise ValueError('template selection schema/capability mismatch')
    selections = response['selections']
    if not isinstance(selections, list) or len(selections) > 6:
        raise ValueError('template selections must be a list of at most six')
    by_gap = {card['gap_id']: card for card in cards}
    result = {'capability': capability, 'atomic_probes': [], 'micro_suites': [], 'remove_probe_ids': [],
              'remove_suite_ids': [], 'change_log': [], 'rejected_fragments': [], 'risks': []}
    used_gaps, used_templates = set(), set()
    for selection in selections:
        if not isinstance(selection, dict) or set(selection) != {'gap_id', 'template_id'}:
            raise ValueError('selection permits only gap_id and template_id; no model code or parameters')
        gap, template_id = selection['gap_id'], selection['template_id']
        if gap not in by_gap or template_id not in CATALOG or CATALOG[template_id]['capability'] != capability:
            raise ValueError('unknown evidence gap or unsupported template')
        if gap in used_gaps or template_id in used_templates:
            raise ValueError('duplicate gap/template selection')
        card = copy.deepcopy(by_gap[gap])
        if card['action'] != 'add' or card['observation_schema'] != SCHEMA:
            raise ValueError('reviewed template cards must declare add and the exact template schema')
        used_gaps.add(gap)
        used_templates.add(template_id)
        item = CATALOG[template_id]
        suite_id = 'adaptive.' + template_id
        probe_ids = [suite_id + '.' + partition for partition, body in item['cases']]
        for identity, (partition, body) in zip(probe_ids, item['cases']):
            result['atomic_probes'].append({'probe_id': identity, 'uncertainty': card['diagnosis'], 'api': item['api'],
                'input_partition': partition, 'observation_schema': copy.deepcopy(SCHEMA), 'origin': 'V',
                'evidence_task_ids': list(card['source_tasks']), 'evidence_card': card,
                'estimated_runtime_ms': 1000, 'estimated_output_tokens': 100, 'keep_reason': card['expected_transfer'],
                'rejection_condition': card['rejection_condition']})
        result['micro_suites'].append({'suite_id': suite_id, 'uncertainty_family': item['description'], 'probes': probe_ids,
            'rationale': card['proposed_change'], 'listing': item['description'], 'output_budget_tokens': 300,
            'runtime_budget_ms': 10000, 'script': render_template(template_id, probe_ids), 'template_id': template_id})
        result['change_log'].append({'gap_id': gap, 'action': 'add', 'old_probe_ids': [], 'old_suite_ids': [],
                                     'new_probe_ids': probe_ids, 'new_suite_ids': [suite_id]})
    return result
