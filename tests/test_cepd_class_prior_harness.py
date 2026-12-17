import argparse
import copy
import importlib.util
import json
import sys
import types
import urllib.error
from pathlib import Path

import pytest


@pytest.fixture
def harness(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / 'scripts'))
    spec = importlib.util.spec_from_file_location('cepd_class_prior_harness_test',
                                                 root / 'scripts/cepd_class_prior_harness.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def setup_candidate(harness, monkeypatch, tmp_path, script):
    base = harness.load_auto_module()
    monkeypatch.setattr(harness, 'ROOT', tmp_path)
    monkeypatch.setattr(base, 'CAPABILITIES', ['django_orm'])
    candidate = {
        'capability': 'django_orm', 'atomic_probes': [
            {'probe_id': 'bounded_probe', 'origin': 'A',
             'evidence_task_ids': [base.TRAIN_IDS['django_orm'][0]], 'observation_schema': 'bounded shape'}],
        'micro_suites': [{'suite_id': 'bounded_suite', 'probes': ['bounded_probe'], 'script': script}],
        'rejected_fragments': [], 'risks': [],
    }
    path = tmp_path / 'data/cepd/generalized/test-variant/django_orm.json'
    harness.write_json(path, {'schema': 'cepd-auto-passed-training-gate-v1', 'train_replay_rows': 1,
                              'result': candidate})
    return base, candidate, path


def test_exact_serializer_unwraps_and_gates_inner_source(harness, monkeypatch, tmp_path):
    base = harness.load_auto_module()
    script = base.normalize_runtime_script('print(1)')
    setup_candidate(harness, monkeypatch, tmp_path, script)
    result = harness.validate_candidate('test-variant')
    assert result['capabilities']['django_orm']['accepted_runtime_wrapper']


@pytest.mark.parametrize('source', ['open("unsafe", "w")', 'exec("print(1)")'])
def test_replay_count_cannot_exempt_unsafe_inner_code(harness, monkeypatch, tmp_path, source):
    base = harness.load_auto_module()
    setup_candidate(harness, monkeypatch, tmp_path, base.normalize_runtime_script(source))
    with pytest.raises(ValueError, match='candidate static gate failed'):
        harness.validate_candidate('test-variant')


def test_modified_serializer_is_rejected(harness, monkeypatch, tmp_path):
    base = harness.load_auto_module()
    script = base.normalize_runtime_script('print(1)') + '\nprint("changed")\n'
    setup_candidate(harness, monkeypatch, tmp_path, script)
    with pytest.raises(ValueError, match='exact trusted serializer'):
        harness.validate_candidate('test-variant')


def test_parent_facts_serializer_survives_probe_removal(harness, monkeypatch):
    base = harness.load_auto_module()
    prior = importlib.import_module('cepd_prior_generalizer')
    parent = {'atomic_probes': [{'probe_id': 'parent', 'observation_schema': {'facts': {
        'shape_kind': {'type': 'enum', 'values': ['scalar', 'record']}}}}]}
    wrapper = prior.normalize_runtime_script('print(1)', parent)
    source, accepted = harness.unwrap_runtime_script(wrapper, {'atomic_probes': []}, base)
    assert source == 'print(1)' and accepted


def test_preflight_checks_both_real_models(harness, monkeypatch, tmp_path):
    monkeypatch.setattr(harness, 'ROOT', tmp_path)
    monkeypatch.setattr(harness, 'run_command', lambda *args, **kwargs: 0)
    monkeypatch.setattr(harness, 'validate_blueprint', lambda path: {'capabilities': {'one': {}}})
    monkeypatch.setattr(harness, 'validate_candidate', lambda variant: {})
    monkeypatch.setattr(harness, 'validate_feedback_source', lambda: {})
    monkeypatch.setattr(harness, 'file_hash', lambda path: 'hash')
    monkeypatch.setattr(harness, 'api_models', lambda api: {'deepseek-v4-pro', 'deepseek-flash'})
    calls = []
    monkeypatch.setattr(harness, 'api_smoke', lambda api, model: calls.append(model) or {'model': model})
    result = harness.preflight(tmp_path, tmp_path / 'blueprint.json', 'http://localhost')
    assert set(calls) == {'deepseek-flash', 'deepseek-v4-pro'}
    assert len(result['api_smoke']) == 2


def test_offline_validation_does_not_claim_live_api(harness, monkeypatch, tmp_path):
    monkeypatch.setattr(harness, 'run_command', lambda *args, **kwargs: 0)
    monkeypatch.setattr(harness, 'validate_blueprint', lambda path: {'capabilities': {}})
    monkeypatch.setattr(harness, 'validate_candidate', lambda variant: {})
    monkeypatch.setattr(harness, 'validate_feedback_source', lambda: {})
    monkeypatch.setattr(harness, 'file_hash', lambda path: 'hash')
    monkeypatch.setattr(harness, 'api_models', lambda api: pytest.fail('offline API access'))
    result = harness.preflight(tmp_path, tmp_path / 'blueprint.json', 'http://localhost', offline=True)
    assert result['validation_scope'] == 'offline_only'
    assert result['api_smoke'] == {}


@pytest.mark.parametrize('status,returncode', [('stopped', 0), ('needs_attention', 3),
                                             ('waiting_for_balance', 3)])
def test_consumer_failure_cannot_be_called_completed(harness, monkeypatch, tmp_path, status, returncode):
    monkeypatch.setattr(harness, 'ROOT', tmp_path)
    run_dir = tmp_path / 'run'
    run = run_dir / 'consumer/baseline'
    harness.write_json(run / 'state.json', {'status': status})
    consumer = types.SimpleNamespace(main=lambda: returncode)
    monkeypatch.setitem(sys.modules, 'cepd_consumer_pipeline', consumer)
    expected = urllib.error.HTTPError if status == 'waiting_for_balance' else RuntimeError
    with pytest.raises(expected):
        harness.invoke_consumer(run_dir, 'variant', 'http://localhost', 'baseline')
    assert (run_dir / 'consumer/baseline-summary.json').exists()


def test_negative_scientific_selection_is_valid_completion(harness, monkeypatch, tmp_path):
    monkeypatch.setattr(harness, 'ROOT', tmp_path)
    run_dir = tmp_path / 'run'
    run = run_dir / 'consumer/baseline'
    harness.write_json(run / 'state.json', {'status': 'validation_complete'})
    harness.write_json(run / 'selection.json', {'selected_capabilities': []})
    monkeypatch.setitem(sys.modules, 'cepd_consumer_pipeline', types.SimpleNamespace(main=lambda: 0))
    result = harness.invoke_consumer(run_dir, 'variant', 'http://localhost', 'baseline')
    assert result['selection'] == {'selected_capabilities': []}


def test_stopped_baseline_never_advances_to_primary(harness, monkeypatch, tmp_path):
    monkeypatch.setattr(harness, 'validate_candidate', lambda variant: {})
    checkpoint = {'producer': {'baseline': {}, 'prior_only': {}, 'feedback_only': {}, 'prior_feedback': {}},
                  'consumer': {}, 'generation_attempts': {},
                  'variants': {'baseline': 'a', 'prior': 'b', 'feedback': 'c', 'primary': 'd'}}
    harness.write_json(tmp_path / 'checkpoint.json', checkpoint)
    calls = []

    def failed_consumer(run_dir, variant, api_base, label, resume=False):
        calls.append(label)
        raise RuntimeError('stopped')

    monkeypatch.setattr(harness, 'invoke_consumer', failed_consumer)
    args = argparse.Namespace(skip_feedback=False, skip_consumer=False, resume=False)
    with pytest.raises(RuntimeError, match='stopped'):
        harness.execute_pilot(tmp_path, args, 'http://localhost')
    assert calls == ['baseline']


def test_checkpoint_skips_completed_consumer_without_hiding_fallback(harness, monkeypatch, tmp_path):
    monkeypatch.setattr(harness, 'validate_candidate', lambda variant: {})
    checkpoint = {'producer': {'baseline': {}, 'prior_only': {}, 'feedback_only': {},
                               'prior_feedback': {'materialized': {'fallback': True}}},
                  'consumer': {'baseline': {'status': 'saved'}}, 'generation_attempts': {},
                  'variants': {'baseline': 'a', 'prior': 'b', 'feedback': 'c', 'primary': 'd'}}
    harness.write_json(tmp_path / 'checkpoint.json', checkpoint)
    calls = []
    monkeypatch.setattr(harness, 'invoke_consumer',
                        lambda directory, variant, api, label, resume=False: calls.append(label) or {})
    args = argparse.Namespace(skip_feedback=False, skip_consumer=False, resume=True, run_id='run')
    result = harness.execute_pilot(tmp_path, args, 'http://localhost')
    assert calls == ['primary']
    assert result['status'] == 'pilot_completed_with_fallback'
    assert result['independent_confirmation_opened'] is False


def test_development_probe_requires_verified_source(harness, monkeypatch, tmp_path):
    base, candidate, path = setup_candidate(harness, monkeypatch, tmp_path, 'print(1)')
    candidate['atomic_probes'][0].update(origin='V', evidence_task_ids=['dev-task'])
    artifact = json.loads(path.read_text())
    artifact['result'] = candidate
    artifact['adaptive_output'] = 'runs/adaptive'
    harness.write_json(path, artifact)
    adaptive = importlib.import_module('cepd_adaptive_feedback')
    monkeypatch.setattr(adaptive, 'load_feedback', lambda *args: {
        'paired_development_traces': {'django_orm': [{'task_id': 'dev-task'}]}})
    harness.write_json(tmp_path / 'runs/adaptive/django_orm/adaptive_candidate.json', {
        'status': 'training_regression_passed', 'result': candidate, 'development_task_ids': ['dev-task']})
    assert harness.validate_candidate('test-variant')['capabilities']['django_orm']
    modified = copy.deepcopy(candidate)
    modified['micro_suites'][0]['script'] = 'print(2)'
    artifact['result'] = modified
    harness.write_json(path, artifact)
    with pytest.raises(ValueError, match='verified development provenance'):
        harness.validate_candidate('test-variant')


def test_no_gap_is_not_mislabeled_as_a_failed_adaptation(harness, monkeypatch, tmp_path):
    base, candidate, source = setup_candidate(harness, monkeypatch, tmp_path, 'print(1)')
    output_dir = tmp_path / 'runs/adaptive'
    harness.write_json(output_dir / 'django_orm/candidate_attempt.json', {'status': 'no_gap_identified'})
    result = harness.materialize_adaptive_variant('test-variant', output_dir, 'unchanged', 'feedback_only', {})
    assert result['fallback'] is False
    assert result['capabilities']['django_orm']['status'] == 'no_gap_identified_parent_unchanged'
    assert harness.read_json(tmp_path / 'data/cepd/generalized/unchanged/django_orm.json')['result'] == candidate
