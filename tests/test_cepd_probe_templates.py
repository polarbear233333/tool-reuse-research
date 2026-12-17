import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import cepd_auto_pipeline as base
import cepd_probe_templates as templates


@pytest.mark.parametrize('template_id', list(templates.CATALOG))
def test_template_output_has_exact_rows_schema_and_budget(template_id):
    identities = ['probe.first', 'probe.second']
    script = templates.render_template(template_id, identities)
    tree = ast.parse(script)
    assert not any(isinstance(node, ast.Assert) for node in ast.walk(tree))
    process = subprocess.run([sys.executable, '-'], input=script, text=True, capture_output=True, timeout=15)
    assert process.returncode == 0, process.stderr
    valid, diagnostic = base.validate_stdout(process.stdout, identities,
        {identity: templates.SCHEMA for identity in identities})
    assert valid, diagnostic
    assert len(process.stdout.encode()) <= 1200
    rows = json.loads(process.stdout)['observations']
    assert [row['probe'] for row in rows] == identities
    assert all(set(row['facts']) == {'feature', 'size', 'kind'} for row in rows)


def reviewed_card():
    return {'gap_id': 'gap.test', 'action': 'add', 'source_tasks': ['dev-task'],
            'observation_schema': templates.SCHEMA, 'diagnosis': 'Rendering behavior gap',
            'expected_transfer': 'Nearby structural inputs', 'proposed_change': 'Add a bounded diagnostic',
            'rejection_condition': 'Reject outside the declared API partitions'}


def test_compiler_builds_v_provenance_and_exact_card_without_model_code():
    card = reviewed_card()
    revision = templates.compile_plan({'capability': 'sympy_printer', 'selections': [
        {'gap_id': card['gap_id'], 'template_id': 'printer.mathml_symbol'}]}, [card], 'sympy_printer')
    assert len(revision['atomic_probes']) == 2
    assert len(revision['micro_suites']) == 1
    assert all(probe['origin'] == 'V' and probe['evidence_task_ids'] == ['dev-task']
               and probe['evidence_card'] == card for probe in revision['atomic_probes'])
    candidate = {key: revision[key] for key in ['capability', 'atomic_probes', 'micro_suites', 'rejected_fragments', 'risks']}
    assert not base.static_gate(candidate, 'sympy_printer', allowed_evidence={'V': {'dev-task'}})


@pytest.mark.parametrize('selection', [
    {'gap_id': 'gap.test', 'template_id': 'unknown'},
    {'gap_id': 'outside', 'template_id': 'printer.mathml_symbol'},
    {'gap_id': 'gap.test', 'template_id': 'orm.lazy_value'},
    {'gap_id': 'gap.test', 'template_id': 'printer.mathml_symbol', 'script': 'not accepted'},
])
def test_compiler_rejects_unknown_cross_capability_and_extra_fields(selection):
    with pytest.raises(ValueError):
        templates.compile_plan({'capability': 'sympy_printer', 'selections': [selection]},
                               [reviewed_card()], 'sympy_printer')


def test_compiler_permits_no_change_and_rejects_duplicate_selection():
    result = templates.compile_plan({'capability': 'sympy_printer', 'selections': []}, [], 'sympy_printer')
    assert result['atomic_probes'] == result['micro_suites'] == []
    selection = {'gap_id': 'gap.test', 'template_id': 'printer.mathml_symbol'}
    with pytest.raises(ValueError, match='duplicate'):
        templates.compile_plan({'capability': 'sympy_printer', 'selections': [selection, selection]},
                               [reviewed_card()], 'sympy_printer')
