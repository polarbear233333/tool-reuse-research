import copy
import importlib
import sys
from pathlib import Path

import pytest


@pytest.fixture
def expanded(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    return importlib.import_module('cepd_expanded_development')


def metadata_pool():
    return [{'instance_id': f'django__django-{index}', 'repo': 'django/django',
             'problem_statement': 'Synthetic isolated QuerySet fixture for sampling tests'}
            for index in range(90000, 90020)]


def test_selection_uses_issue_metadata_not_results_or_patches(expanded):
    rows = metadata_pool()
    design = expanded.design_splits(rows, [], set())
    for row in rows:
        row.update(patch='untrusted ignored data', resolved=True, historical_rate=1.0)
    assert expanded.design_splits(list(reversed(rows)), [], set()) == design
    assert len(design['capabilities']['django_orm']['validation']) == 12
    assert len(design['capabilities']['sympy_printer']['validation']) == 6
    assert sum(len(spec['validation']) * 2 for spec in design['capabilities'].values()) == 36
    assert len(design['remaining_reserved']['django_orm']) == 10
    assert len(design['remaining_reserved']['sympy_printer']) == 3


def test_new_orm_excludes_all_history_and_candidate_evidence(expanded):
    rows = metadata_pool()
    blocked = {row['instance_id'] for row in rows[:4]}
    design = expanded.design_splits(rows, [{'train': sorted(blocked)[:2]}], set(sorted(blocked)[2:]))
    additions = design['cohorts']['django_orm']['added_exploratory']
    assert not set(additions) & blocked


def test_reclassified_sympy_tasks_are_not_still_confirmation(expanded):
    design = expanded.design_splits(metadata_pool(), [], set())
    old = set(expanded.ORIGINAL_SPLITS['sympy_printer']['test'])
    exposed = set(design['reclassified_sympy_confirmation_to_exploratory'])
    reserved = set(design['remaining_reserved']['sympy_printer'])
    assert exposed | reserved == old
    assert not exposed & reserved
    with pytest.raises(ValueError, match='candidate evidence'):
        expanded.design_splits(metadata_pool(), [], exposed)


def test_insufficient_pool_is_not_filled_with_training_or_other_classes(expanded):
    with pytest.raises(ValueError, match='insufficient'):
        expanded.design_splits(metadata_pool()[:7], [], set())


def synthetic_pair(task, empty, auto):
    return [{'task': task, 'arm': arm, 'evaluation': {'status': 'complete', 'resolved': value},
             'input_tokens': 100 if arm == 'empty' else 80,
             'tool_invocations': 0 if arm == 'empty' else 1}
            for arm, value in [('empty', empty), ('auto', auto)]]


def test_paired_statistics_report_discordance_and_uncertainty(expanded):
    outcomes = [(True, True), (True, False), (False, True), (False, True)]
    tasks = [f'synthetic-{index}' for index in range(4)]
    rows = [row for task, outcomes in zip(tasks, outcomes)
            for row in synthetic_pair(task, *outcomes)]
    report = expanded.paired_statistics(rows, tasks)
    assert report['paired_outcomes'] == {'both_resolved': 1, 'empty_only': 1, 'auto_only': 2, 'neither_resolved': 0}
    assert report['arms']['empty']['resolved'] == 2
    assert report['arms']['auto']['resolved'] == 3
    assert report['accuracy_difference_auto_minus_empty'] == 0.25
    assert report['exact_mcnemar_two_sided_p'] == 1.0
    assert report['input_change_fraction'] == pytest.approx(-0.2)
    assert report['arms']['auto']['tasks_with_invocations'] == 4
    assert report['arms']['auto']['wilson_95_percent'][0] < 0.75 < report['arms']['auto']['wilson_95_percent'][1]


def test_exact_paired_probability_and_zero_discordance(expanded):
    tasks = [f'synthetic-{index}' for index in range(6)]
    report = expanded.paired_statistics([row for task in tasks for row in synthetic_pair(task, False, True)], tasks)
    assert report['exact_mcnemar_two_sided_p'] == pytest.approx(0.03125)
    report = expanded.paired_statistics(synthetic_pair('synthetic', False, False), ['synthetic'])
    assert report['exact_mcnemar_two_sided_p'] == 1


@pytest.mark.parametrize('mutation', ['duplicate', 'missing', 'incomplete', 'nonboolean', 'unknown'])
def test_statistics_never_silently_drop_or_impute_bad_assignments(expanded, mutation):
    rows = synthetic_pair('synthetic', False, True)
    if mutation == 'duplicate':
        rows.append(copy.deepcopy(rows[0]))
    elif mutation == 'missing':
        rows.pop()
    elif mutation == 'incomplete':
        rows[0]['evaluation']['status'] = 'infrastructure'
    elif mutation == 'nonboolean':
        rows[0]['evaluation']['resolved'] = None
    else:
        rows[0]['task'] = 'unknown'
    with pytest.raises(ValueError):
        expanded.paired_statistics(rows, ['synthetic'])


def test_wilson_interval_known_counts_and_bad_inputs(expanded):
    assert expanded.wilson(0, 4) == pytest.approx([0, 0.4898908364545973])
    assert expanded.wilson(4, 4) == pytest.approx([0.5101091635454027, 1])
    with pytest.raises(ValueError):
        expanded.wilson(0, 0)


def test_configure_does_not_open_confirmation_or_modify_original_splits(expanded, monkeypatch, tmp_path):
    design = expanded.design_splits(metadata_pool(), [], set())
    original = copy.deepcopy(expanded.ORIGINAL_SPLITS)
    for field in ['RUN', 'API', 'MODEL', 'CANDIDATE_VARIANT', 'CAPABILITIES', 'WORKERS', 'HALT', 'EXPERIMENT_CONTEXT']:
        monkeypatch.setattr(expanded.consumer, field, getattr(expanded.consumer, field))
    expanded.configure({'api_base': 'http://local.invalid', 'consumer_model': 'synthetic-model',
        'variant': 'synthetic', 'run_id': 'test', 'protocol': {'workers': 4}, 'design': design}, tmp_path)
    assert expanded.ORIGINAL_SPLITS == original
    assert expanded.consumer.EXPERIMENT_CONTEXT['independent_confirmation_opened'] is False
    assert expanded.consumer.WORKERS == 4
    assert expanded.consumer.EXPERIMENT_CONTEXT['split_audit'] == design
