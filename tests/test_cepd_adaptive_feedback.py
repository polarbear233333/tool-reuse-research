import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest


@pytest.fixture
def adaptive(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    scripts = root / 'scripts'
    source = scripts / 'cepd_adaptive_feedback.py'
    base_source = scripts / 'cepd_auto_pipeline.py'
    if not source.exists():
        source = root / 'cepd_adaptive_feedback.py'
        base_source = root / 'cepd_auto_pipeline.py'
        monkeypatch.syspath_prepend(str(scripts))
    if 'fcntl' not in sys.modules:
        try:
            __import__('fcntl')
        except ImportError:
            fake_fcntl = types.ModuleType('fcntl')
            fake_fcntl.LOCK_EX = 1
            fake_fcntl.LOCK_NB = 2
            fake_fcntl.LOCK_UN = 4
            fake_fcntl.flock = lambda *args: None
            monkeypatch.setitem(sys.modules, 'fcntl', fake_fcntl)
    base_spec = importlib.util.spec_from_file_location('cepd_auto_pipeline', base_source)
    base_module = importlib.util.module_from_spec(base_spec)
    monkeypatch.setitem(sys.modules, 'cepd_auto_pipeline', base_module)
    base_spec.loader.exec_module(base_module)
    spec = importlib.util.spec_from_file_location('cepd_adaptive_feedback_test', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def card(adaptive, action='add', source_task='dev-task'):
    return {
        'gap_id': 'gap_aggregation', 'action': action, 'source_tasks': [source_task],
        'trace_evidence': [{'task_id': source_task, 'arm': 'auto', 'message_index': 2,
                            'quote': 'Observed OperationalError during aggregation.'}],
        'diagnosis': 'Existing probes do not distinguish aggregation after annotation.',
        'proposed_change': 'Measure the API behavior on parameterized in-memory inputs.',
        'api_hypotheses': [{'api': 'QuerySet.aggregate', 'basis': 'observed', 'reference': None}],
        'observation_schema': {'facts': {'result_kind': {'type': 'enum', 'values': ['none', 'scalar']}}},
        'expected_transfer': 'Useful for nearby aggregate composition regressions.',
        'difference_from_existing': 'Covers an aggregation ordering partition.',
        'budget_effect': 'One bounded suite; expected to replace exploratory reproduction.',
        'rejection_condition': 'Reject if it requires issue-specific expected values.', 'confidence': 'medium',
    }


def parent_candidate():
    return {
        'capability': 'django_orm',
        'atomic_probes': [{'probe_id': 'probe_old', 'origin': 'A', 'evidence_task_ids': ['train-task'],
                           'api': 'QuerySet.filter', 'uncertainty': 'filter behavior',
                           'input_partition': 'basic', 'observation_schema': 'record'}],
        'micro_suites': [{'suite_id': 'suite_old', 'probes': ['probe_old'], 'script': 'print(1)',
                          'rationale': 'Existing behavior', 'output_budget_tokens': 40,
                          'runtime_budget_ms': 200}],
        'rejected_fragments': [], 'risks': [],
    }


def test_trace_stops_before_first_edit_and_redacts_secret(adaptive):
    trace = adaptive.development_trace([
        {'role': 'user', 'content': '<pr_description>Issue statement</pr_description>'},
        {'role': 'assistant', 'content': 'I inspected the API key sk-abcdefghijklmnop and query flow.'},
        {'role': 'tool', 'content': 'Observed OperationalError during aggregation.'},
        {'role': 'assistant', 'tool_calls': [{'id': 'edit-1', 'function': {'name': 'apply_patch', 'arguments': '{}'}}]},
        {'role': 'tool', 'tool_call_id': 'edit-1', 'content': 'patch result contains issue-specific fix'},
        {'role': 'assistant', 'content': 'later hidden-test result'},
    ])
    assert trace['issue_statement'] == 'Issue statement'
    assert trace['stopped_before_first_detected_edit']
    assert len(trace['development_trace']) == 2
    assert '[REDACTED]' in trace['development_trace'][0]['content']
    assert 'hidden-test' not in json.dumps(trace)


def test_revision_can_replace_and_regroup_without_mutating_parent(adaptive):
    parent = parent_candidate()
    evidence = card(adaptive, action='replace')
    new_probe = {'probe_id': 'probe_aggregation_v1', 'origin': 'V', 'evidence_task_ids': ['dev-task'],
                 'evidence_card': evidence, 'api': 'QuerySet.aggregate', 'uncertainty': 'aggregation behavior',
                 'input_partition': 'annotate_then_aggregate', 'observation_schema': evidence['observation_schema']}
    revision = {
        'capability': 'django_orm', 'atomic_probes': [new_probe],
        'micro_suites': [{'suite_id': 'suite_aggregation_v1', 'probes': ['probe_aggregation_v1'],
                          'script': 'print(1)', 'rationale': 'Measure aggregation behavior',
                          'output_budget_tokens': 40, 'runtime_budget_ms': 200}],
        'remove_probe_ids': ['probe_old'], 'remove_suite_ids': ['suite_old'],
        'change_log': [{'gap_id': 'gap_aggregation', 'action': 'replace',
                        'old_probe_ids': ['probe_old'], 'old_suite_ids': ['suite_old'],
                        'new_probe_ids': ['probe_aggregation_v1'], 'new_suite_ids': ['suite_aggregation_v1']}],
        'rejected_fragments': [], 'risks': [],
    }
    candidate = adaptive.compose_revision(parent, revision, 'django_orm', [evidence], {'dev-task'})
    assert [probe['probe_id'] for probe in candidate['atomic_probes']] == ['probe_aggregation_v1']
    assert candidate['atomic_probes'][0]['origin'] == 'V'
    assert parent['atomic_probes'][0]['probe_id'] == 'probe_old'


def test_revision_rejects_unreviewed_or_mislabeled_evidence(adaptive):
    parent = parent_candidate()
    evidence = card(adaptive)
    revision = {'capability': 'django_orm', 'atomic_probes': [], 'micro_suites': [],
                'remove_probe_ids': [], 'remove_suite_ids': [], 'change_log': [],
                'rejected_fragments': [], 'risks': []}
    probe = {'probe_id': 'probe_new', 'origin': 'A', 'evidence_task_ids': ['dev-task'],
             'evidence_card': evidence, 'observation_schema': evidence['observation_schema']}
    revision['atomic_probes'] = [probe]
    revision['micro_suites'] = [{'suite_id': 'suite_new', 'probes': ['probe_new']}]
    revision['change_log'] = [{'gap_id': 'gap_aggregation', 'action': 'add',
                               'old_probe_ids': [], 'old_suite_ids': [],
                               'new_probe_ids': ['probe_new'], 'new_suite_ids': ['suite_new']}]
    with pytest.raises(ValueError, match='V development provenance'):
        adaptive.compose_revision(parent, revision, 'django_orm', [evidence], {'dev-task'})


def test_revision_gate_rejects_file_side_effects(adaptive):
    candidate = {'capability': 'django_orm', 'atomic_probes': [
        {'probe_id': 'probe_new', 'origin': 'V', 'evidence_task_ids': ['dev-task']}],
        'micro_suites': [{'suite_id': 'suite_new', 'probes': ['probe_new'], 'script':
                          'from pathlib import Path\nPath("artifact").write_text("x")',
                          'output_budget_tokens': 301, 'runtime_budget_ms': 10001}]}
    revision = {'micro_suites': candidate['micro_suites']}
    errors = adaptive.revision_gate(candidate, revision, 'django_orm', {'dev-task'})
    assert any('persistent file or process call forbidden' in error for error in errors)
    assert any('output budget' in error for error in errors)
    assert any('runtime budget' in error for error in errors)


def test_adaptive_revision_has_a_global_probe_budget(adaptive):
    parent = parent_candidate()
    revision = {'capability': 'django_orm', 'atomic_probes': [
        {'probe_id': f'probe_{index}', 'origin': 'V', 'evidence_task_ids': ['dev-task'],
         'evidence_card': card(adaptive), 'observation_schema': card(adaptive)['observation_schema']}
        for index in range(13)],
        'micro_suites': [], 'remove_probe_ids': [], 'remove_suite_ids': [], 'change_log': [],
        'rejected_fragments': [], 'risks': []}
    with pytest.raises(ValueError, match='probe/suite budget'):
        adaptive.compose_revision(parent, revision, 'django_orm', [card(adaptive)], {'dev-task'})


def test_development_origin_needs_explicit_scope(adaptive):
    candidate = {'capability': 'django_orm', 'atomic_probes': [
        {'probe_id': 'probe_v', 'origin': 'V', 'evidence_task_ids': ['dev-task'],
         'observation_schema': 'record'}], 'micro_suites': [
        {'suite_id': 'suite_v', 'probes': ['probe_v'], 'script': 'print("ok")'}],
        'rejected_fragments': [], 'risks': []}
    assert any('origin is not allowed' in error for error in adaptive.base.static_gate(candidate, 'django_orm'))
    scope = {'A': {'train-task'}, 'B': {'train-task'}, 'V': {'dev-task'}}
    assert adaptive.base.static_gate(candidate, 'django_orm', allowed_evidence=scope) == []


def test_bounded_facts_schema_is_exact_and_leak_limited(adaptive):
    schema = {'facts': {'result_kind': {'type': 'enum', 'values': ['none', 'scalar']},
                        'has_default': {'type': 'bool'},
                        'branch_count': {'type': 'integer', 'min': 0, 'max': 8}}}
    observation = {'probe': 'probe_v', 'status': 'ok', 'error_type': None, 'shape': 'record',
                   'enum': 'nonempty', 'length': 1,
                   'facts': {'result_kind': 'scalar', 'has_default': True, 'branch_count': 2}}
    assert adaptive.base.observation_facts_schema(schema) == schema['facts']
    assert adaptive.base.validate_stdout(json.dumps({'observations': [observation]}), ['probe_v'], {'probe_v': schema}) == (True, 'ok')
    observation['facts']['result_kind'] = 'raw_user_value'
    assert adaptive.base.validate_stdout(json.dumps({'observations': [observation]}), ['probe_v'], {'probe_v': schema})[0] is False
    unsafe = {'facts': {'verdict': {'type': 'enum', 'values': ['expected-value', 'other']}}}
    assert adaptive.base.observation_facts_schema(unsafe) is None


def test_review_repairs_with_validator_diagnostic_and_retains_attempts(adaptive, monkeypatch, tmp_path):
    requests = []
    responses = [{'capability': 'wrong', 'hypotheses': []},
                 {'capability': 'django_orm', 'hypotheses': []}]

    def generate(payload, **kwargs):
        requests.append(payload)
        return responses[len(requests) - 1], {'prompt_tokens': 10}, 0.2

    monkeypatch.setattr(adaptive.base, 'generate', generate)
    response, validated, usage, latency, calls = adaptive.generate_validated(
        {'capability': 'django_orm'}, 'review', tmp_path, 'review',
        lambda value: adaptive.validate_cards(value, 'django_orm', []))
    assert validated == []
    assert 'previous_gate_feedback' in requests[1]
    assert requests[1]['previous_gate_feedback']['previous_response'] == responses[0]
    assert usage['prompt_tokens'] == 20
    assert len(calls) == 2
    assert (tmp_path / 'review_attempt1_gate.json').exists()
    assert (tmp_path / 'review_attempt2_response.json').exists()


def test_gate_repair_is_bounded_and_does_not_weaken_validator(adaptive, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(adaptive.base, 'generate', lambda *args, **kwargs: (
        calls.append(1) or {'capability': 'wrong', 'hypotheses': []}, {}, 0.1))
    with pytest.raises(ValueError, match='exhausted 3 bounded attempts'):
        adaptive.generate_validated({}, 'review', tmp_path, 'review',
                                    lambda value: adaptive.validate_cards(value, 'django_orm', []))
    assert len(calls) == 3


def test_billing_error_is_not_regenerated_as_bad_candidate(adaptive, monkeypatch, tmp_path):
    import urllib.error
    calls = []

    def generate(*args, **kwargs):
        calls.append(1)
        raise urllib.error.HTTPError('http://localhost', 402, 'Payment Required', {}, None)

    monkeypatch.setattr(adaptive.base, 'generate', generate)
    with pytest.raises(urllib.error.HTTPError):
        adaptive.generate_validated({}, 'review', tmp_path, 'review', lambda response: [])
    assert len(calls) == 1


def test_quote_mismatch_still_fails_after_repair_budget(adaptive, monkeypatch, tmp_path):
    review = {'capability': 'django_orm', 'hypotheses': [card(adaptive)]}
    monkeypatch.setattr(adaptive.base, 'generate', lambda *args, **kwargs: (review, {}, 0.1))
    with pytest.raises(ValueError, match='evidence quote does not match'):
        adaptive.generate_validated({}, 'review', tmp_path, 'review',
                                    lambda value: adaptive.validate_cards(value, 'django_orm', [
                                        {'task_id': 'dev-task', 'arms': {
                                            'auto': {'development_trace': [{'message_index': 2,
                                                'content': 'Different source text'}]}}}]))


def test_revision_normalizer_restores_exact_reviewed_card(adaptive):
    reviewed = card(adaptive)
    normalizations = []
    response = {'atomic_probes': [{'evidence_card': reviewed['gap_id'], 'observation_schema': 'record'}]}
    normalized = adaptive.normalize_revision_response(response, [reviewed], normalizations)
    assert normalized['atomic_probes'][0]['evidence_card'] == reviewed
    assert normalized['atomic_probes'][0]['observation_schema'] == reviewed['observation_schema']
    assert normalizations == [{'index': 0, 'gap_id': reviewed['gap_id'],
                               'action': 'canonicalize_reviewed_card_and_schema'}]


def test_review_normalizer_downgrades_unsafe_facts_without_oracle(adaptive):
    response = {'capability': 'django_orm', 'hypotheses': [card(adaptive)]}
    response['hypotheses'][0]['observation_schema'] = {'facts': {'raw': {'type': 'string'}}}
    normalizations = []
    normalized = adaptive.normalize_review_response(response, normalizations)
    assert normalized['hypotheses'][0]['observation_schema'] == 'record'
    assert normalizations == [{'index': 0, 'action': 'unsafe_facts_schema_to_record'}]


def test_normalizer_unwraps_only_exact_trusted_wrapper(adaptive):
    source = 'print(1)'
    wrapper = adaptive.base.normalize_runtime_script(source)
    assert adaptive.unwrap_runtime_script(wrapper) == source
    assert adaptive.unwrap_runtime_script(wrapper + '\nopen("secret")') is None
    assert adaptive.unwrap_runtime_script(source) is None


def test_unwrapped_body_still_faces_safety_gate(adaptive):
    candidate = parent_candidate()
    candidate['micro_suites'][0]['script'] = adaptive.base.normalize_runtime_script('open("secret")')
    revision = {'atomic_probes': [], 'micro_suites': candidate['micro_suites']}
    fixed = adaptive.normalize_revision_response(revision, [], [])
    errors = adaptive.revision_gate(candidate | {'micro_suites': fixed['micro_suites']}, fixed, 'django_orm', set())
    assert any('dynamic execution or file access' in error for error in errors)


@pytest.mark.parametrize('value', [[], {'hypotheses': None}, {'hypotheses': {}}])
def test_review_normalizer_rejects_invalid_containers(adaptive, value):
    with pytest.raises(ValueError, match='hypotheses list'):
        adaptive.normalize_review_response(value, [])


def test_revision_normalizer_preserves_unknown_evidence(adaptive):
    response = {'atomic_probes': [{'evidence_card': 'unknown'}], 'micro_suites': []}
    normalized = adaptive.normalize_revision_response(response, [card(adaptive)], [])
    assert normalized == response


def test_revision_normalizer_does_not_change_provenance_or_original(adaptive):
    reviewed = card(adaptive)
    response = {'atomic_probes': [{'evidence_card': {'gap_id': reviewed['gap_id']},
                                 'origin': 'A', 'evidence_task_ids': ['outside-dev']}], 'micro_suites': []}
    normalized = adaptive.normalize_revision_response(response, [reviewed], [])
    assert normalized['atomic_probes'][0]['evidence_card'] == reviewed
    assert normalized['atomic_probes'][0]['origin'] == 'A'
    assert normalized['atomic_probes'][0]['evidence_task_ids'] == ['outside-dev']
    assert response['atomic_probes'][0]['evidence_card'] == {'gap_id': reviewed['gap_id']}


def test_stdout_diagnostic_identifies_missing_declared_facts(adaptive):
    schema = {'facts': {'kind': {'type': 'enum', 'values': ['none', 'scalar']}}}
    observation = {'probe': 'probe_v', 'status': 'error', 'error_type': 'TypeError',
                   'shape': 'none', 'enum': 'exception', 'length': 0}
    valid, reason = adaptive.base.validate_stdout(
        json.dumps({'observations': [observation]}), ['probe_v'], {'probe_v': schema})
    assert not valid
    assert 'every observation' in reason


def test_training_replay_failure_enters_bounded_repair(adaptive, monkeypatch, tmp_path):
    monkeypatch.setattr(adaptive, 'ROOT', tmp_path)
    source = tmp_path / 'data/cepd/generalized/test-parent/django_orm.json'
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps({'schema': 'cepd-auto-passed-training-gate-v1',
                                  'result': parent_candidate()}))
    monkeypatch.setattr(adaptive, 'validate_cards', lambda *args: [card(adaptive)])
    monkeypatch.setattr(adaptive, 'compose_revision', lambda *args: parent_candidate())
    monkeypatch.setattr(adaptive, 'revision_gate', lambda *args: [])
    monkeypatch.setattr(adaptive.base, 'load_images', lambda: (
        {task: 'image' for task in adaptive.base.TRAIN_IDS['django_orm']}, []))
    replay_calls = []

    def replay(*args):
        replay_calls.append(1)
        return [], ['schema mismatch'] if len(replay_calls) == 1 else []

    requests = []

    def generate(payload, **kwargs):
        requests.append(payload)
        if 'existing_candidate' in payload and 'reviewed_evidence_cards' not in payload:
            return {'hypotheses': []}, {}, 0.1
        return {'capability': 'django_orm', 'selections': []}, {}, 0.1

    monkeypatch.setattr(adaptive.base, 'replay_candidate', replay)
    monkeypatch.setattr(adaptive.base, 'generate', generate)
    feedback = {'schema': 'feedback', 'manifest_id': 'dev', 'manifest_sha256': 'a', 'ledger_sha256': 'b',
                'paired_development_traces': {'django_orm': [{'task_id': 'dev-task'}]}}
    result = adaptive.process_capability('django_orm', feedback, 'test-parent', tmp_path, True)
    assert result['status'] == 'training_regression_passed'
    assert len(replay_calls) == 2
    assert 'schema mismatch' in requests[-1]['previous_gate_feedback']['diagnostic']
    assert (tmp_path / 'django_orm/revision_replay_attempt1.json').exists()
    assert (tmp_path / 'django_orm/revision_attempt1_raw_response.json').exists()


def evidence_pairs():
    return [{'task_id': 'dev-task', 'arms': {'auto': {'development_trace': [
        {'message_index': 2, 'role': 'tool', 'content': 'Observed OperationalError during aggregation.'}]}}}]


def test_evidence_id_resolves_exact_immutable_trace(adaptive):
    pairs = adaptive.bind_evidence(evidence_pairs())
    identity = pairs[0]['arms']['auto']['development_trace'][0]['evidence_id']
    reviewed = card(adaptive)
    reviewed['trace_evidence'] = [{'evidence_id': identity}]
    response = adaptive.resolve_evidence({'capability': 'django_orm', 'hypotheses': [reviewed]}, pairs)
    resolved = response['hypotheses'][0]['trace_evidence'][0]
    assert resolved['quote'] == 'Observed OperationalError during aggregation.'
    assert resolved['task_id'] == 'dev-task'
    assert adaptive.validate_cards(response, 'django_orm', pairs)
    assert reviewed['trace_evidence'] == [{'evidence_id': identity}]


def test_evidence_ids_change_with_task_arm_position_and_content(adaptive):
    pairs = adaptive.bind_evidence(evidence_pairs())
    identity = pairs[0]['arms']['auto']['development_trace'][0]['evidence_id']
    changed = evidence_pairs()
    changed[0]['arms']['auto']['development_trace'][0]['content'] += ' changed'
    assert adaptive.bind_evidence(changed)[0]['arms']['auto']['development_trace'][0]['evidence_id'] != identity
    reviewed = card(adaptive)
    reviewed['trace_evidence'] = [{'evidence_id': identity}]
    with pytest.raises(ValueError, match='stale'):
        adaptive.resolve_evidence({'hypotheses': [reviewed]}, changed)
    reviewed['source_tasks'] = ['other-task']
    with pytest.raises(ValueError, match='different source'):
        adaptive.resolve_evidence({'hypotheses': [reviewed]}, pairs)


def test_live_review_rejects_free_text_evidence(adaptive):
    with pytest.raises(ValueError, match='evidence_id only'):
        adaptive.resolve_evidence({'hypotheses': [card(adaptive)]}, evidence_pairs())


def test_live_review_rejects_bulk_and_duplicate_evidence(adaptive):
    pairs = adaptive.bind_evidence(evidence_pairs())
    identity = pairs[0]['arms']['auto']['development_trace'][0]['evidence_id']
    reviewed = card(adaptive)
    reviewed['trace_evidence'] = [{'evidence_id': identity}] * 5
    with pytest.raises(ValueError, match='1-4 distinct'):
        adaptive.resolve_evidence({'hypotheses': [reviewed]}, pairs)
    reviewed['trace_evidence'] = [{'evidence_id': identity}] * 2
    with pytest.raises(ValueError, match='duplicate evidence_id'):
        adaptive.resolve_evidence({'hypotheses': [reviewed]}, pairs)


def test_four_maximum_length_messages_fit_unchanged_card_bound(adaptive):
    pairs = evidence_pairs()
    pairs[0]['arms']['auto']['development_trace'] = [
        {'message_index': index, 'content': 'x' * adaptive.MAX_MESSAGE_CHARS}
        for index in range(4)]
    pairs = adaptive.bind_evidence(pairs)
    reviewed = card(adaptive)
    reviewed['trace_evidence'] = [{'evidence_id': item['evidence_id']}
        for item in pairs[0]['arms']['auto']['development_trace']]
    response = adaptive.resolve_evidence({'capability': 'django_orm', 'hypotheses': [reviewed]}, pairs)
    assert adaptive.validate_cards(response, 'django_orm', pairs)
    assert all(len(item['quote']) == adaptive.MAX_MESSAGE_CHARS
        for item in response['hypotheses'][0]['trace_evidence'])


def test_retry_uses_raw_model_schema_not_expanded_quote_objects(adaptive, monkeypatch, tmp_path):
    requests = []
    raw = {'evidence_id': 'example'}

    def generate(request, **kwargs):
        requests.append(request)
        return raw.copy(), {'prompt_tokens': 1}, 0.1

    def validate(response):
        if len(requests) == 1:
            raise ValueError('reduce evidence references')
        return response

    monkeypatch.setattr(adaptive.base, 'generate', generate)
    adaptive.generate_validated({}, 'review', tmp_path, 'review', validate,
        lambda response: {'expanded': response, 'quote': 'full immutable source'})
    assert requests[1]['previous_gate_feedback']['previous_response'] == raw
    assert 'quote' not in requests[1]['previous_gate_feedback']['previous_response']
