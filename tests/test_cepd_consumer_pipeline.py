import importlib.util
import json
from pathlib import Path
import sys

import pytest

from tool_reuse.mini_swe_agent import batch


@pytest.fixture
def pipeline():
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location("cepd_consumer_test", scripts / "cepd_consumer_pipeline.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    yield module
    sys.path.remove(str(scripts))


def artifacts(path, status="completed", exit_status="LimitsExceeded", messages=None):
    path.mkdir(parents=True, exist_ok=True)
    (path / "run.json").write_text(json.dumps({"status": status, "agent_exit_status": exit_status}))
    (path / "trajectory.json").write_text(json.dumps({"info": {"exit_status": exit_status}, "messages": messages or []}))


def test_batch_retries_incomplete_and_skipped_without_overwrite(tmp_path):
    original = tmp_path / "pilot"
    artifacts(original, status="skipped")
    assert not batch._run_artifacts_complete(original)
    assert batch._retry_run_id(tmp_path, "pilot") == "pilot-retry2"
    artifacts(tmp_path / "pilot-retry2")
    assert batch._existing_completed_run(tmp_path, "pilot").name == "pilot-retry2"
    assert (original / "run.json").exists()


def test_expanded_manifest_changes_audit_not_selection_gates(pipeline, monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, 'ROOT', tmp_path)
    monkeypatch.setattr(pipeline, 'RUN', tmp_path / 'control')
    monkeypatch.setattr(pipeline, 'CANDIDATE_VARIANT', 'synthetic-candidate')
    monkeypatch.setattr(pipeline, 'CAPABILITIES', {'django_orm': {'repo': 'django/django',
        'train': ['synthetic-train'], 'validation': ['synthetic-dev'], 'test': ['synthetic-reserved']}})
    monkeypatch.setattr(pipeline, 'environment_snapshot', lambda: {})
    monkeypatch.setattr(pipeline, 'file_hash', lambda path: 'synthetic-hash')
    context = {'split_audit': {'scope': 'synthetic-expanded'}, 'limitations': ['exploratory only']}
    monkeypatch.setattr(pipeline, 'EXPERIMENT_CONTEXT', context)
    pipeline.atomic_json(tmp_path / 'data/cepd/generalized/synthetic-candidate/django_orm.json', {
        'schema': 'cepd-auto-passed-training-gate-v1', 'result': {'capability': 'django_orm',
        'micro_suites': [{'suite_id': 'synthetic-suite', 'script': 'print(1)'}]}})
    manifest = pipeline.build_manifest()
    assert manifest['split_audit'] == context['split_audit']
    assert manifest['limitations'] == context['limitations']
    assert manifest['selection']['real_invocations_required']
    assert manifest['selection']['resolved_count_no_decrease']
    assert manifest['selection']['invoked_paired_input_max_ratio'] == 1.1


def test_batch_rejects_corrupt_trajectory(tmp_path):
    artifacts(tmp_path)
    (tmp_path / "trajectory.json").write_text("{")
    assert not batch._run_artifacts_complete(tmp_path)


def test_batch_refuses_duplicate_running_owner(tmp_path):
    artifacts(tmp_path / "pilot", status="running")
    with pytest.raises(RuntimeError, match="still be active"):
        batch._existing_completed_run(tmp_path, "pilot")


def test_limits_exceeded_is_final_not_resampled(pipeline, tmp_path):
    artifacts(tmp_path)
    assert pipeline.classify_artifacts(tmp_path) == ("outcome", "LimitsExceeded")
    assert batch._run_artifacts_complete(tmp_path)


@pytest.mark.parametrize('called,errors,passed', [(True, [], True), (False, [], False),
                                               (True, ['invalid observation'], False)])
def test_smoke_requires_real_valid_invocation_per_capability(pipeline, monkeypatch, tmp_path, called, errors, passed):
    monkeypatch.setattr(pipeline, 'ROOT', tmp_path)
    monkeypatch.setattr(pipeline, 'RUN', tmp_path / 'control')
    monkeypatch.setattr(pipeline, 'CAPABILITIES', {'domain': {'validation': ['dev-task']}})
    monkeypatch.setattr(pipeline, 'EXPOSURE_SMOKE_STEPS', 8)
    state = {'jobs': {'domain.smoke.auto.dev-task': {'assigned_run': 'runs/smoke', 'attempts': [
        {'run_dir': 'runs/smoke'}]}}}
    monkeypatch.setattr(pipeline, 'run_jobs', lambda *args: True)
    monkeypatch.setattr(pipeline, 'inspect_protocol', lambda *args, **kwargs: {
        'calls': [{'tool_id': 'real'}] if called else [], 'errors': errors})
    monkeypatch.setattr(pipeline, 'summarize_run', lambda directory: {'input_tokens': 123, 'tool_invocations': int(called)})
    manifest = {'manifest_id': 'frozen', 'candidates': {'domain': {'suite_count': 1}}}
    assert pipeline.exposure_smoke(manifest, state) is passed
    report = pipeline.read_json(pipeline.RUN / 'exposure_smoke.json')
    assert report['status'] == ('passed' if passed else 'failed')
    assert not report['correctness_evaluated']
    assert report['all_attempts_input_tokens'] == 123
    assert state['status'] == ('exposure_smoke_passed' if passed else 'exposure_smoke_failed')


def test_billing_is_distinct_from_infrastructure_retry(pipeline, tmp_path):
    artifacts(tmp_path, status='interrupted')
    pipeline.atomic_json(tmp_path / 'run.json', {'status': 'interrupted', 'error': 'Insufficient Balance'})
    assert pipeline.classify_artifacts(tmp_path) == ('billing_blocked', 'upstream insufficient balance')


def test_live_billing_error_detects_retrying_worker(pipeline, tmp_path):
    log = tmp_path / 'worker.log'
    log.write_text('model call retries: HTTP Error 402: Payment Required')
    assert pipeline.log_billing_error(log)
    log.write_text('normal model usage 402 input tokens')
    assert not pipeline.log_billing_error(log)


def test_billing_finalization_does_not_become_protocol_failure(pipeline, monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, 'ROOT', tmp_path)
    monkeypatch.setattr(pipeline, 'RUN', tmp_path / 'control')
    directory = tmp_path / 'episode'
    artifacts(directory, status='interrupted')
    job = pipeline.Job('django_orm', 'validation', 'auto', 'task')
    attempt = {'run_dir': 'episode', 'status': 'running'}
    state = {'jobs': {job.key: {'status': 'running', 'attempts': [attempt]}}}
    manifest = {'candidates': {'django_orm': {'suite_count': 8}}}
    pipeline.finalize_job(job, manifest, state, attempt, 'upstream insufficient balance')
    assert state['jobs'][job.key]['status'] == 'billing_blocked'


def test_billing_stops_queue_before_more_jobs_launch(pipeline, monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, 'ROOT', tmp_path)
    monkeypatch.setattr(pipeline, 'RUN', tmp_path / 'control')
    job = pipeline.Job('django_orm', 'validation', 'auto', 'task')
    state = {'jobs': {job.key: {'status': 'billing_blocked', 'attempts': []}}}
    monkeypatch.setattr(pipeline, 'start_job', lambda *args: pytest.fail('launched while balance blocked'))
    assert pipeline.run_jobs([job], {}, state) is False
    assert state['status'] == 'waiting_for_balance'


def test_probe_contract_rejects_stdout_pollution_and_bool_lengths(pipeline):
    valid = {"observations": [{"probe": "bounded", "status": "ok", "error_type": None, "shape": "record", "enum": "nonempty", "length": 1}]}
    assert pipeline.observation_error(json.dumps(valid)) is None
    assert pipeline.observation_error("debug\n" + json.dumps(valid))
    valid["observations"][0]["length"] = True
    assert pipeline.observation_error(json.dumps(valid)) == "probe length"


def test_probe_contract_allows_only_bounded_categorical_facts(pipeline):
    valid = {"observations": [{"probe": "bounded", "status": "ok", "error_type": None,
                               "shape": "record", "enum": "nonempty", "length": 1,
                               "facts": {"result_kind": "scalar", "has_default": True, "branch_count": 2}}]}
    assert pipeline.observation_error(json.dumps(valid)) is None
    valid["observations"][0]["facts"]["result_kind"] = "expected-user-value"
    assert pipeline.observation_error(json.dumps(valid)) == "probe fact value"


def test_protocol_requires_listing_and_correct_exposure_count(pipeline, tmp_path):
    job = pipeline.Job("django_orm", "validation", "auto", "task")
    artifacts(tmp_path, messages=[{"role": "tool", "extra": {"tool_reuse": {"listed_reusable_tools": True, "tool_count": 8}}}])
    assert pipeline.inspect_protocol(job, tmp_path, 8, final=True)["errors"] == []
    assert pipeline.inspect_protocol(job, tmp_path, 0, final=True)["errors"]
    artifacts(tmp_path, messages=[])
    assert pipeline.inspect_protocol(job, tmp_path, 8, final=True)["errors"]


def test_protocol_rejects_wrong_first_command_early(pipeline, tmp_path):
    messages = [{"role": "assistant", "tool_calls": [{"function": {"arguments": json.dumps({"command": "ls"})}}]}]
    artifacts(tmp_path, status="running", messages=messages)
    job = pipeline.Job("django_orm", "validation", "auto", "task")
    assert "first command violated listing protocol" in pipeline.inspect_protocol(job, tmp_path, 8)["errors"]


def test_matching_prompt_and_config_order(pipeline, tmp_path):
    manifest = {"empty_exposure": "empty.jsonl", "exposures": {"django_orm": {"path": "auto.jsonl"}}}
    configs = [pipeline.config_for(pipeline.Job("django_orm", "validation", arm, "task"), manifest) for arm in ("empty", "auto")]
    assert configs[0].swebench_config == configs[1].swebench_config == pipeline.PROMPT
    for config in configs:
        prepared = pipeline.prepare_swebench_single_run(config, runs_dir=tmp_path, run_id="check")
        values = [prepared.command[index + 1] for index, part in enumerate(prepared.command[:-1]) if part == "--config"]
        assert values[:2] == [pipeline.PROMPT, pipeline.ENVIRONMENT]


def test_completed_job_stays_complete_after_attempt_limit(pipeline, monkeypatch):
    job = pipeline.Job("django_orm", "validation", "auto", "task")
    state = {"jobs": {job.key: {"status": "outcome", "attempts": [{}] * 3}}}
    pipeline.reconcile_job(job, {}, state)
    assert state["jobs"][job.key]["status"] == "outcome"


def test_no_correctness_report_never_opens_test(pipeline):
    rows = []
    for capability, spec in pipeline.CAPABILITIES.items():
        for task in spec["validation"]:
            for arm in ("empty", "auto"):
                rows.append({"capability": capability, "arm": arm, "task": task, "evaluation": {"status": "infrastructure", "resolved": None}, "input_tokens": 100 if arm == "empty" else 50, "tool_invocations": int(arm == "auto")})
    decision = pipeline.select_validation({"rows": rows}, {"manifest_id": "frozen", "selection": {}})
    assert decision["selected_capabilities"] == []


def test_train_validation_test_disjoint(pipeline):
    for spec in pipeline.CAPABILITIES.values():
        assert not set(spec["train"]) & set(spec["validation"] + spec["test"])
        assert not set(spec["validation"]) & set(spec["test"])


def test_monitor_flags_official_infrastructure_even_if_resolved_false(pipeline, monkeypatch, tmp_path):
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location("cepd_monitor_test", scripts / "cepd_consumer_monitor.py")
    monitor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(monitor)
    monkeypatch.setattr(monitor, "pipeline", pipeline)
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    monkeypatch.setattr(pipeline, "RUN", tmp_path / "control")
    pipeline.RUN.mkdir()
    job = pipeline.Job("django_orm", "validation", "auto", "task")
    directory = tmp_path / "episode"
    artifacts(directory, messages=[{"role": "tool", "extra": {"tool_reuse": {"listed_reusable_tools": True, "tool_count": 8}}}])
    pipeline.atomic_json(tmp_path / "official.json", {"task": {"resolved": False, "infra_failure": True}})
    pipeline.atomic_json(pipeline.RUN / "manifest.json", {"manifest_id": "frozen", "candidates": {"django_orm": {"suite_count": 8}}})
    pipeline.atomic_json(pipeline.RUN / "state.json", {"status": "validation_evaluating", "jobs": {job.key: {"status": "outcome", "attempts": [{"run_dir": "episode"}], "evaluation": {"status": "complete", "report": "official.json"}}}})
    report = monitor.snapshot()
    assert report["alerts"][0]["reason"] == "official evaluator reports infrastructure failure"
    monitor.render(report)
    assert "infrastructure" in (pipeline.RUN / "live_status.md").read_text()
    sys.path.remove(str(scripts))


def test_selection_rejects_zero_actual_invocations_even_with_savings(pipeline):
    rows = []
    for capability, spec in pipeline.CAPABILITIES.items():
        for task in spec["validation"]:
            for arm in ("empty", "auto"):
                rows.append({"capability": capability, "arm": arm, "task": task, "evaluation": {"status": "complete", "resolved": True}, "input_tokens": 100 if arm == "empty" else 50, "tool_invocations": 0})
    decision = pipeline.select_validation({"rows": rows}, {"manifest_id": "frozen", "selection": {}})
    assert decision["selected_capabilities"] == []


def test_selection_rejects_correctness_regression(pipeline):
    rows = []
    for capability, spec in pipeline.CAPABILITIES.items():
        for task in spec["validation"]:
            for arm in ("empty", "auto"):
                rows.append({"capability": capability, "arm": arm, "task": task, "evaluation": {"status": "complete", "resolved": arm == "empty"}, "input_tokens": 100 if arm == "empty" else 50, "tool_invocations": int(arm == "auto")})
    decision = pipeline.select_validation({"rows": rows}, {"manifest_id": "frozen", "selection": {}})
    assert decision["selected_capabilities"] == []


def test_grouping_composes_observations_in_order_without_added_probes(pipeline):
    import subprocess
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location("cepd_group_test", scripts / "cepd_group_train_probes.py")
    grouping = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grouping)
    sources = ['print(\'{"observations":[{"probe":"first"}]}\')', 'print(\'{"observations":[{"probe":"second"}]}\')']
    result = subprocess.run([sys.executable, "-c", grouping.compose(sources)], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == {"observations": [{"probe": "first"}, {"probe": "second"}]}
    assert "universal_newlines=True" in grouping.compose(sources)
    assert "text=True" not in grouping.compose(sources)
    sys.path.remove(str(scripts))


def test_interrupted_assignment_cleans_only_owned_container_and_metadata(pipeline, monkeypatch, tmp_path):
    from types import SimpleNamespace
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    directory = tmp_path / "episode"
    artifacts(directory, status="running")
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[1] == "ps":
            return SimpleNamespace(returncode=0, stdout="owned-id\n")
        if command[1] == "inspect":
            return SimpleNamespace(returncode=0, stdout=json.dumps([{"Config": {"Labels": {"tool_reuse.run_id": "episode"}}}]))
        assert command == ["docker", "rm", "-f", "owned-id"]
        return SimpleNamespace(returncode=0, stdout="owned-id\n")

    monkeypatch.setattr(pipeline.subprocess, "run", fake_run)
    pipeline.cleanup_attempt({"run_dir": "episode"}, "operator STOP")
    metadata = json.loads((directory / "run.json").read_text())
    assert metadata["status"] == "interrupted"
    assert metadata["returncode"] == 143
    assert calls[0][-1] == "label=tool_reuse.run_id=episode"


def test_cleanup_refuses_mismatched_container_owner(pipeline, monkeypatch, tmp_path):
    from types import SimpleNamespace
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[1] == "ps":
            return SimpleNamespace(returncode=0, stdout="foreign-id\n")
        return SimpleNamespace(returncode=0, stdout=json.dumps([{"Config": {"Labels": {"tool_reuse.run_id": "different-experiment"}}}]))

    monkeypatch.setattr(pipeline.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="ownership changed"):
        pipeline.cleanup_attempt({"run_dir": "episode"}, "STOP")
    assert not any(command[1] == "rm" for command in calls)


def test_terminal_run_is_not_reopened_after_postrun_harness_repairs(pipeline, monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "RUN", tmp_path)
    monkeypatch.setattr(sys, "argv", ["pipeline"])
    pipeline.atomic_json(tmp_path / "state.json", {"status": "validation_no_candidate", "manifest_id": "old-frozen"})
    pipeline.atomic_json(tmp_path / "manifest.json", {"manifest_id": "old-frozen"})
    monkeypatch.setattr(pipeline, "build_manifest", lambda: pytest.fail("terminal results must not be rebuilt"))
    assert pipeline.main() == 0
    assert pipeline.read_json(tmp_path / "state.json")["status"] == "validation_no_candidate"
