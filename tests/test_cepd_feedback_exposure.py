import importlib
import json
import sys
from pathlib import Path

import pytest


@pytest.fixture
def exposure(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    module = importlib.import_module('cepd_feedback_exposure')
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    monkeypatch.setattr(module.harness, 'ROOT', tmp_path)
    monkeypatch.setattr(module.harness, 'DEV_MANIFEST', tmp_path / 'dev.json')
    monkeypatch.setattr(module.harness, 'DEV_LEDGER', tmp_path / 'ledger.json')
    monkeypatch.setattr(module.harness, 'file_hash', lambda path: 'frozen-hash')
    monkeypatch.setattr(module.harness, 'validate_candidate', lambda variant: {'variant': variant})
    monkeypatch.setattr(module.harness, 'preflight', lambda *args: {'passed': True})
    monkeypatch.setattr(module.harness, 'event', lambda *args, **kwargs: None)
    monkeypatch.setattr(sys, 'argv', ['exposure', '--run-id', 'test-round'])
    return module


def test_resume_requires_existing_manifest(exposure, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['exposure', '--run-id', 'missing', '--resume'])
    with pytest.raises(ValueError, match='existing frozen'):
        exposure.main()


@pytest.mark.parametrize('smoke_failed', [False, True])
def test_only_feedback_consumer_and_preserved_smoke_terminal(exposure, monkeypatch, smoke_failed):
    producers, consumers = [], []

    def produce(directory, parent, variant, arm, api, run):
        producers.append(arm)
        return {'materialized': {'variant': variant, 'fallback': False}}

    def consume(directory, variant, api, label, **kwargs):
        consumers.append((label, kwargs))
        return {'state': {'status': 'exposure_smoke_failed' if smoke_failed else 'validation_complete'}}

    monkeypatch.setattr(exposure.harness, 'invoke_feedback', produce)
    monkeypatch.setattr(exposure.harness, 'invoke_consumer', consume)
    assert exposure.main() == 0
    assert producers == ['feedback_only', 'prior_feedback']
    assert consumers == [('feedback_only', {'resume': False, 'step_limit': 120, 'smoke_steps': 8})]
    directory = exposure.ROOT / 'runs/cepd-class-prior/test-round'
    summary = json.loads((directory / 'summary.json').read_text())
    assert summary['status'] == ('exposure_smoke_failed' if smoke_failed else 'feedback_validation_complete')
    assert not summary['independent_confirmation_opened']
    monkeypatch.setattr(sys, 'argv', ['exposure', '--run-id', 'test-round', '--resume'])
    assert exposure.main() == 0
    assert len(consumers) == 1
    monkeypatch.setattr(exposure.harness, 'file_hash', lambda path: 'changed-hash')
    with pytest.raises(ValueError, match='frozen sources'):
        exposure.main()


def test_fallback_never_exposes_consumer(exposure, monkeypatch):
    monkeypatch.setattr(exposure.harness, 'invoke_feedback', lambda *args: {
        'materialized': {'variant': 'old-parent', 'fallback': True}})

    def consume(*args, **kwargs):
        pytest.fail('fallback must not reach consumer exposure')

    monkeypatch.setattr(exposure.harness, 'invoke_consumer', consume)
    with pytest.raises(RuntimeError, match='refuse fallback'):
        exposure.main()
