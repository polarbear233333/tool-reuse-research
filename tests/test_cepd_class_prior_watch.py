import argparse
import importlib.util
from pathlib import Path
import urllib.error

import pytest


@pytest.fixture
def watcher(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(root / 'scripts'))
    spec = importlib.util.spec_from_file_location('cepd_class_prior_watch_test',
                                                 root / 'scripts/cepd_class_prior_watch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'verify_checks', lambda run_id: None)
    monkeypatch.setattr(module, 'wait_interval', lambda *args: None)
    return module


def settings(max_checks=2):
    return argparse.Namespace(max_checks=max_checks, proxy_port=4152, poll_seconds=1800,
                              checks_run_id='checks', run_id='pilot', prior_variant='')


def test_balance_failure_waits_without_launching(watcher, monkeypatch, tmp_path):
    def blocked(api):
        raise urllib.error.HTTPError(api, 402, 'Payment Required', {}, None)

    monkeypatch.setattr(watcher, 'check_endpoint', blocked)
    monkeypatch.setattr(watcher, 'run_pilot', lambda *args: pytest.fail('launched without real API'))
    state = {}
    assert watcher.supervise(tmp_path, settings(), state) == 3
    assert state['checks'] == 2
    assert state['status'] == 'wait_budget_exhausted'
    assert state['experiment_running'] is False


def test_available_endpoint_starts_one_pilot(watcher, monkeypatch, tmp_path):
    monkeypatch.setattr(watcher, 'check_endpoint', lambda api: {'models': 'verified'})
    launches = []
    monkeypatch.setattr(watcher, 'run_pilot', lambda *args: launches.append(1) or (
        0, {'status': 'pilot_completed'}))
    state = {}
    assert watcher.supervise(tmp_path, settings(), state) == 0
    assert launches == [1]
    assert state['status'] == 'pilot_completed'


def test_balance_recovery_resumes_same_run(watcher, monkeypatch, tmp_path):
    checks, launches = [], []

    def check(api):
        checks.append(1)
        if len(checks) == 1:
            raise urllib.error.HTTPError(api, 402, 'Payment Required', {}, None)
        return {}

    monkeypatch.setattr(watcher, 'check_endpoint', check)
    monkeypatch.setattr(watcher, 'run_pilot', lambda folder, args, state: launches.append(args.run_id) or (
        0, {'status': 'pilot_completed_with_fallback'}))
    state = {}
    assert watcher.supervise(tmp_path, settings(), state) == 0
    assert launches == ['pilot']
    assert state['checks'] == 2


def test_auth_failure_does_not_retry_or_launch(watcher, monkeypatch, tmp_path):
    def unauthorized(api):
        raise urllib.error.HTTPError(api, 401, 'Unauthorized', {}, None)

    monkeypatch.setattr(watcher, 'check_endpoint', unauthorized)
    state = {}
    assert watcher.supervise(tmp_path, settings(), state) == 3
    assert state['status'] == 'failed_closed'
    assert state['checks'] == 1


def test_nonbilling_experiment_failure_is_not_rerun(watcher, monkeypatch, tmp_path):
    monkeypatch.setattr(watcher, 'check_endpoint', lambda api: {})
    launches = []
    monkeypatch.setattr(watcher, 'run_pilot', lambda *args: launches.append(1) or (
        3, {'status': 'failed'}))
    assert watcher.supervise(tmp_path, settings(), {}) == 3
    assert launches == [1]


def test_real_completion_checks_both_configured_models(watcher, monkeypatch):
    calls = []
    monkeypatch.setattr(watcher.harness, 'api_smoke', lambda api, model: calls.append(model) or {})
    watcher.check_endpoint('http://localhost')
    assert set(calls) == {'deepseek-flash', 'deepseek-v4-pro'}
