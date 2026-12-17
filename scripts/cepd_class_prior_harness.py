#!/usr/bin/env python3
"""Validate and run the CEPD class-prior pilot in an isolated run directory."""
from __future__ import annotations

import argparse
import ast
import contextlib
import copy
import fcntl
import hashlib
import importlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv/bin/python"
TOOL_PROXY = ROOT / ".venv/bin/tool-reuse-model-proxy"
AUTO_SCRIPT = ROOT / "scripts/cepd_auto_pipeline.py"
PRIOR_SCRIPT = ROOT / "scripts/cepd_prior_generalizer.py"
ADAPTIVE_SCRIPT = ROOT / "scripts/cepd_adaptive_feedback.py"
CONSUMER_SCRIPT = ROOT / "scripts/cepd_consumer_pipeline.py"
BLUEPRINT = ROOT / "configs/cepd/class_prior_blueprint.json"
DEV_MANIFEST = ROOT / "runs/cepd-consumer/manifest.json"
DEV_LEDGER = ROOT / "runs/cepd-consumer/validation_ledger.json"
BASELINE_VARIANT = "deepseek-v4-pro-auto"
GENERALIZER_MODEL = os.environ.get("CEPD_GENERALIZER_MODEL", "deepseek-v4-pro")
CONSUMER_MODEL = os.environ.get("CEPD_CONSUMER_MODEL", "openai/deepseek-flash")
UPSTREAM_BASE_URL = os.environ.get("CEPD_UPSTREAM_BASE_URL", "https://api.deepseek.com/v1")
PROXY_API_KEY_ENV = os.environ.get("CEPD_PROXY_API_KEY_ENV", "DEEPSEEK_API_KEY")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def event(run_dir: Path, message: str, **fields: Any) -> None:
    row = {"time": now(), "message": message, **fields}
    path = run_dir / "events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps(row, ensure_ascii=False), flush=True)


def run_command(run_dir: Path, name: str, args: list[str], *, env: dict[str, str] | None = None,
                timeout: int | None = None) -> int:
    log_path = run_dir / "logs" / f"{name}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    command_for_log = " ".join(args)
    event(run_dir, "command_started", name=name, command=command_for_log)
    with log_path.open("a", encoding="utf-8") as log:
        log.write(command_for_log + "\n")
        log.flush()
        completed = subprocess.run(args, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                   timeout=timeout, check=False)
    event(run_dir, "command_finished", name=name, returncode=completed.returncode, log=str(log_path.relative_to(ROOT)))
    return completed.returncode


def api_models(api_base: str) -> set[str]:
    with urllib.request.urlopen(api_base.rstrip("/") + "/models", timeout=20) as response:
        payload = json.load(response)
    return {str(item.get("id")) for item in payload.get("data", []) if isinstance(item, dict)}


def api_smoke(api_base: str, model: str) -> dict[str, Any]:
    body = json.dumps({
        "model": model,
        "temperature": 0,
        "max_tokens": 128,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": "Return exactly JSON with key ok and boolean value true."}],
    }).encode()
    request = urllib.request.Request(
        api_base.rstrip("/") + "/chat/completions",
        data=body,
        headers={"Authorization": "Bearer sk-local", "Content-Type": "application/json"},
    )
    started = time.monotonic()
    with urllib.request.urlopen(request, timeout=120) as response:
        payload = json.load(response)
    content = payload["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    if parsed != {"ok": True}:
        raise ValueError("model smoke returned an unexpected JSON object")
    return {"model": model, "usage": payload.get("usage", {}), "latency_s": round(time.monotonic() - started, 3)}


def ensure_proxy(run_dir: Path, api_base: str, port: int, keep_proxy: bool) -> subprocess.Popen[bytes] | None:
    try:
        models = api_models(api_base)
        required_models = {GENERALIZER_MODEL.split("/", 1)[-1], CONSUMER_MODEL.split("/", 1)[-1]}
        if required_models <= models:
            event(run_dir, "existing_proxy_reused", api_base=api_base, models=sorted(models))
            return None
    except Exception:
        pass
    upstream_key = os.environ.get(PROXY_API_KEY_ENV) or os.environ.get("CEPD_UPSTREAM_API_KEY")
    if not upstream_key:
        raise RuntimeError("DeepSeek proxy is unavailable and no environment key is present")
    proxy_env = os.environ.copy()
    proxy_env[PROXY_API_KEY_ENV] = upstream_key
    log_path = run_dir / "logs" / "model_proxy.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handle = log_path.open("ab")
    process = subprocess.Popen(
        [str(TOOL_PROXY), "--host", "127.0.0.1", "--port", str(port),
         "--target-base-url", UPSTREAM_BASE_URL,
         "--allow-model", GENERALIZER_MODEL.split("/", 1)[-1],
         "--allow-model", CONSUMER_MODEL.split("/", 1)[-1],
         "--upstream-api-key-env", PROXY_API_KEY_ENV, "--disable-thinking"],
        cwd=ROOT, env=proxy_env, stdout=handle, stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    handle.close()
    for _ in range(60):
        if process.poll() is not None:
            raise RuntimeError("dedicated model proxy exited during startup")
        try:
            models = api_models(api_base)
            required_models = {GENERALIZER_MODEL.split("/", 1)[-1], CONSUMER_MODEL.split("/", 1)[-1]}
            if required_models <= models:
                event(run_dir, "dedicated_proxy_ready", pid=process.pid, api_base=api_base, models=sorted(models))
                return process
        except Exception:
            time.sleep(1)
            continue
    process.terminate()
    raise RuntimeError("dedicated model proxy did not become ready")


def validate_blueprint(path: Path) -> dict[str, Any]:
    blueprint = read_json(path)
    if blueprint.get("schema") != "cepd-class-contract-blueprint-v1":
        raise ValueError("blueprint schema mismatch")
    policy = blueprint.get("source_policy", {})
    if policy.get("uses_confirmation_oracles") or policy.get("uses_train_task_ids"):
        raise ValueError("blueprint source policy is not isolated")
    capabilities = blueprint.get("capabilities")
    if set(capabilities or {}) != {"django_orm", "sympy_printer"}:
        raise ValueError("blueprint capability set mismatch")
    for source in blueprint.get("sources", []):
        if not str(source.get("locator", "")).startswith("https://"):
            raise ValueError("blueprint source is not an HTTPS reference")
    serialized = path.read_text(encoding="utf-8")
    if "sk-" in serialized.lower() or "expected_patch" in serialized.lower():
        raise ValueError("blueprint contains a secret or patch oracle")
    for capability, entry in capabilities.items():
        nodes = entry.get("nodes", [])
        if len(nodes) < 3:
            raise ValueError(f"blueprint has too few nodes: {capability}")
        ids = [node.get("node_id") for node in nodes]
        if len(ids) != len(set(ids)) or any(not node_id for node_id in ids):
            raise ValueError(f"blueprint node IDs are not unique: {capability}")
    return blueprint


def load_auto_module():
    sys.path.insert(0, str(ROOT / "scripts"))
    return importlib.import_module("cepd_auto_pipeline")


def unwrap_runtime_script(script: str, candidate: dict[str, Any], base: Any) -> tuple[str, bool]:
    prior = importlib.import_module('cepd_prior_generalizer')
    accepted = False
    for _ in range(4):
        tree = ast.parse(script)
        source = next((node.value.value for node in tree.body
                       if isinstance(node, ast.Assign) and len(node.targets) == 1
                       and isinstance(node.targets[0], ast.Name) and node.targets[0].id == '_source'
                       and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)), None)
        if source is None:
            break
        expected = [base.normalize_runtime_script(source), prior.normalize_runtime_script(source, candidate)]
        allowed_node = next((node.value for node in tree.body if isinstance(node, ast.Assign)
                             and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                             and node.targets[0].id == '_allowed'), None)
        if allowed_node is not None:
            allowed = ast.literal_eval(allowed_node)
            if not isinstance(allowed, dict) or not all(
                    isinstance(probe_id, str) and isinstance(keys, list)
                    and len(keys) <= 4 and all(isinstance(key, str) for key in keys)
                    for probe_id, keys in allowed.items()):
                raise ValueError('invalid trusted serializer facts map')
            original_contract = {'atomic_probes': [
                {'probe_id': probe_id, 'observation_schema': {'facts': dict.fromkeys(keys)}}
                for probe_id, keys in allowed.items()]}
            expected.append(prior.normalize_runtime_script(source, original_contract))
        if not any(ast.dump(tree) == ast.dump(ast.parse(wrapper)) for wrapper in expected):
            raise ValueError('runtime wrapper is not an exact trusted serializer')
        script, accepted = source, True
    return script, accepted


def validate_candidate(variant: str) -> dict[str, Any]:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,159}', variant):
        raise ValueError('invalid candidate variant')
    base = load_auto_module()
    summary: dict[str, Any] = {"variant": variant, "capabilities": {}}
    for capability in base.CAPABILITIES:
        path = ROOT / "data/cepd/generalized" / variant / f"{capability}.json"
        artifact = read_json(path)
        if artifact.get("schema") != "cepd-auto-passed-training-gate-v1":
            raise ValueError(f"candidate gate schema mismatch: {variant}/{capability}")
        candidate = artifact.get("result")
        if not isinstance(candidate, dict):
            raise ValueError('candidate result must be an object')
        checked = copy.deepcopy(candidate)
        accepted_wrapper = False
        for suite in checked.get('micro_suites', []):
            suite['script'], unwrapped = unwrap_runtime_script(suite['script'], candidate, base)
            accepted_wrapper |= unwrapped
        scope = None
        if any(probe.get('origin') == 'V' for probe in candidate.get('atomic_probes', [])):
            adaptive = importlib.import_module('cepd_adaptive_feedback')
            feedback = adaptive.load_feedback(DEV_MANIFEST, DEV_LEDGER, set(base.CAPABILITIES))
            allowed_ids = {pair['task_id'] for pair in feedback['paired_development_traces'][capability]}
            source = (ROOT / artifact.get('adaptive_output', '') / capability / 'adaptive_candidate.json').resolve()
            if not source.is_relative_to((ROOT / 'runs').resolve()):
                raise ValueError('adaptive source escapes runs directory')
            adaptive_artifact = read_json(source)
            if (adaptive_artifact.get('status') != 'training_regression_passed'
                    or adaptive_artifact.get('result') != candidate
                    or not set(adaptive_artifact.get('development_task_ids', [])) <= allowed_ids):
                raise ValueError('adaptive candidate lacks verified development provenance')
            scope = {'A': set(base.TRAIN_IDS[capability]), 'B': set(base.TRAIN_IDS[capability]), 'V': allowed_ids}
        errors = base.static_gate(checked, capability, allowed_evidence=scope)
        replay_rows = artifact.get('train_replay_rows')
        if errors or type(replay_rows) is not int or replay_rows <= 0:
            raise ValueError(f"candidate static gate failed: {variant}/{capability}: {errors[:3]}")
        summary["capabilities"][capability] = {
            "path": str(path.relative_to(ROOT)),
            "sha256": file_hash(path),
            "suite_count": len(candidate.get("micro_suites", [])),
            "train_replay_rows": artifact.get("train_replay_rows"),
            "producer_arm": artifact.get("producer_arm"),
            "accepted_runtime_wrapper": accepted_wrapper,
        }
    return summary


def validate_feedback_source() -> dict[str, Any]:
    sys.path.insert(0, str(ROOT / "scripts"))
    adaptive = importlib.import_module("cepd_adaptive_feedback")
    feedback = adaptive.load_feedback(DEV_MANIFEST, DEV_LEDGER, {"django_orm", "sympy_printer"})
    return {
        "manifest_id": feedback["manifest_id"],
        "manifest_sha256": feedback["manifest_sha256"],
        "ledger_sha256": feedback["ledger_sha256"],
        "paired_tasks": {key: len(value) for key, value in feedback["paired_development_traces"].items()},
    }


def invoke_prior(run_dir: Path, blueprint: Path, variant: str, run_id: str, api_base: str) -> dict[str, Any]:
    module = importlib.import_module("cepd_prior_generalizer")
    module.base.API = api_base.rstrip("/") + "/chat/completions"
    module.base.MODEL = GENERALIZER_MODEL
    argv = [str(PRIOR_SCRIPT), "--blueprint", str(blueprint), "--variant", variant, "--run-id", run_id, "--max-attempts", "3"]
    old_argv = sys.argv
    sys.argv = argv
    try:
        code = module.main()
    finally:
        sys.argv = old_argv
    summary_path = ROOT / "runs/cepd-class-prior" / run_id / "prior" / "summary.json"
    summary = read_json(summary_path)
    summary["returncode"] = code
    write_json(run_dir / "producer" / "prior-summary.json", summary)
    if code != 0 or summary.get("status") != "passed":
        raise RuntimeError("prior candidate did not pass its bounded generation and replay gate")
    return summary


def materialize_adaptive_variant(parent_variant: str, output_dir: Path, target_variant: str,
                                 producer_arm: str, feedback_status: dict[str, Any]) -> dict[str, Any]:
    base = load_auto_module()
    target_dir = ROOT / "data/cepd/generalized" / target_variant
    target_dir.mkdir(parents=True, exist_ok=False)
    used_fallback = False
    capabilities: dict[str, Any] = {}
    for capability in base.CAPABILITIES:
        candidate_path = output_dir / capability / "adaptive_candidate.json"
        parent_path = ROOT / "data/cepd/generalized" / parent_variant / f"{capability}.json"
        parent_artifact = read_json(parent_path)
        artifact = None
        if candidate_path.exists():
            candidate_artifact = read_json(candidate_path)
            if candidate_artifact.get("status") == "training_regression_passed":
                candidate = candidate_artifact.get("result")
                if isinstance(candidate, dict) and candidate.get("capability") == capability:
                    artifact = {
                        "schema": "cepd-auto-passed-training-gate-v1",
                        "producer_arm": producer_arm,
                        "parent_variant": parent_variant,
                        "adaptive_output": str(output_dir.relative_to(ROOT)),
                        "adaptive_status": candidate_artifact.get("status"),
                        "feedback_status": feedback_status,
                        "train_replay_rows": candidate_artifact.get("regression_replay", {}).get("rows", []).__len__(),
                        "result": candidate,
                    }
        if artifact is None:
            attempt_path = output_dir / capability / 'candidate_attempt.json'
            no_gap = attempt_path.exists() and read_json(attempt_path).get('status') == 'no_gap_identified'
            used_fallback |= not no_gap
            artifact = copy.deepcopy(parent_artifact)
            artifact["producer_arm"] = producer_arm + (':inherited_parent_no_gap' if no_gap else ':inherited_parent_fallback')
            artifact["parent_variant"] = parent_variant
            artifact["adaptive_output"] = str(output_dir.relative_to(ROOT))
            artifact["adaptive_status"] = 'no_gap_identified_parent_unchanged' if no_gap else 'fallback_parent_after_adaptive_gate'
            artifact["feedback_status"] = feedback_status
        write_json(target_dir / f"{capability}.json", artifact)
        capabilities[capability] = {
            "status": artifact.get("adaptive_status", "inherited"),
            "sha256": file_hash(target_dir / f"{capability}.json"),
            "fallback": artifact.get("producer_arm", "").endswith("inherited_parent_fallback"),
        }
    return {"variant": target_variant, "producer_arm": producer_arm, "fallback": used_fallback, "capabilities": capabilities}


def invoke_feedback(run_dir: Path, parent_variant: str, target_variant: str, arm: str,
                    api_base: str, run_id: str) -> dict[str, Any]:
    adaptive = importlib.import_module("cepd_adaptive_feedback")
    adaptive.base.API = api_base.rstrip("/") + "/chat/completions"
    adaptive.base.MODEL = GENERALIZER_MODEL
    adaptive.ADAPTIVE_ROOT = run_dir / "adaptive" / arm
    adaptive.ADAPTIVE_ROOT.mkdir(parents=True, exist_ok=True)
    old_argv = sys.argv
    sys.argv = [str(ADAPTIVE_SCRIPT), "--manifest", str(DEV_MANIFEST), "--ledger", str(DEV_LEDGER),
                "--candidate-variant", parent_variant, "--run-tag", f"{run_id}-{arm}", "--train-replay"]
    try:
        adaptive.main()
    finally:
        sys.argv = old_argv
    output_dirs = sorted((adaptive.ADAPTIVE_ROOT).glob("*/"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not output_dirs:
        raise RuntimeError(f"adaptive feedback produced no output: {arm}")
    output_dir = output_dirs[0]
    summary = read_json(output_dir / "summary.json") if (output_dir / "summary.json").exists() else {"status": "missing_summary"}
    feedback_status = {"run_id": output_dir.name, "summary_status": summary.get("status"), "source_manifest": str(DEV_MANIFEST.relative_to(ROOT)), "source_ledger": str(DEV_LEDGER.relative_to(ROOT))}
    materialized = materialize_adaptive_variant(parent_variant, output_dir, target_variant, arm, feedback_status)
    result = {"output_dir": str(output_dir.relative_to(ROOT)), "summary": summary, "materialized": materialized}
    write_json(run_dir / "producer" / f"{arm}-summary.json", result)
    return result


def invoke_consumer(run_dir: Path, variant: str, api_base: str, label: str,
                    resume: bool = False, step_limit: int | None = None,
                    smoke_steps: int = 0) -> dict[str, Any]:
    consumer = importlib.import_module("cepd_consumer_pipeline")
    consumer.RUN = run_dir / "consumer" / label
    consumer.CANDIDATE_VARIANT = variant
    consumer.API = api_base.rstrip("/")
    consumer.MODEL = CONSUMER_MODEL
    consumer.HALT = False
    consumer.EXPERIMENT_CONTEXT = {
        'experiment': 'cepd-class-prior-pilot', 'harness_run': run_dir.name,
        'candidate_variant': variant, 'producer_arm': label,
        'baseline': 'fresh paired empty control for this frozen candidate; no historical substitution',
        'validation': 'previously exposed development tasks; not independent confirmation',
        'consumer_scope': f'{label} paired development consumer; not a complete four-arm or map ablation',
    }
    old_argv = sys.argv
    log_path = run_dir / "consumer" / f"{label}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    sys.argv = [str(CONSUMER_SCRIPT), "--validation-only", '--exposure-smoke-steps', str(smoke_steps)]
    if step_limit is not None:
        sys.argv.extend(['--step-limit', str(step_limit)])
    if resume:
        sys.argv.append('--resume-billing')
    try:
        with log_path.open("w", encoding="utf-8") as handle, contextlib.redirect_stdout(handle), contextlib.redirect_stderr(handle):
            returncode = consumer.main()
    finally:
        sys.argv = old_argv
    state_path = consumer.RUN / "state.json"
    state = read_json(state_path) if state_path.exists() else {}
    selection_path = consumer.RUN / "selection.json"
    selection = read_json(selection_path) if selection_path.exists() else {}
    ledger_path = consumer.RUN / "validation_ledger.json"
    ledger = read_json(ledger_path) if ledger_path.exists() else {}
    result = {
        "label": label,
        "variant": variant,
        "returncode": returncode,
        "run_root": str(consumer.RUN.relative_to(ROOT)),
        "state": state,
        "selection": selection,
        'exposure_smoke': read_json(consumer.RUN / 'exposure_smoke.json') if (consumer.RUN / 'exposure_smoke.json').exists() else {},
        "ledger": {
            "manifest_id": ledger.get("manifest_id"),
            "rows": len(ledger.get("rows", [])),
            "all_attempts_input_tokens": ledger.get("all_attempts_input_tokens"),
        },
    }
    write_json(run_dir / "consumer" / f"{label}-summary.json", result)
    if returncode != 0 or state.get('status') != 'validation_complete':
        if state.get('status') == 'exposure_smoke_failed':
            return result
        if state.get('status') == 'waiting_for_balance':
            raise urllib.error.HTTPError(api_base, 402, 'consumer waiting for balance', {}, None)
        raise RuntimeError(f"consumer {label} did not complete: returncode={returncode}, status={state.get('status')}")
    return result


def preflight(run_dir: Path, blueprint: Path, api_base: str, offline: bool = False) -> dict[str, Any]:
    blueprint_data = validate_blueprint(blueprint)
    tests = [
        "tests/test_cepd_adaptive_feedback.py",
        "tests/test_cepd_consumer_pipeline.py",
        "tests/test_model_proxy.py",
        "tests/test_cepd_class_prior_harness.py",
        "tests/test_cepd_class_prior_watch.py",
        'tests/test_cepd_probe_templates.py',
        'tests/test_cepd_feedback_exposure.py',
    ]
    test_code = run_command(run_dir, "preflight-pytest", [str(PYTHON), "-m", "pytest", "-q", *tests], timeout=900)
    if test_code != 0:
        raise RuntimeError("targeted harness tests failed")
    compile_code = run_command(run_dir, "preflight-pycompile", [str(PYTHON), "-m", "py_compile", str(AUTO_SCRIPT), str(PRIOR_SCRIPT), str(ADAPTIVE_SCRIPT), str(CONSUMER_SCRIPT), str(Path(__file__)), str(ROOT / 'scripts/cepd_class_prior_watch.py'), str(ROOT / 'scripts/cepd_probe_templates.py')], timeout=120)
    if compile_code != 0:
        raise RuntimeError("CEPD scripts failed syntax validation")
    baseline = validate_candidate(BASELINE_VARIANT)
    feedback = validate_feedback_source()
    models, smoke = set(), {}
    if not offline:
        models = api_models(api_base)
        required_models = {GENERALIZER_MODEL.split('/', 1)[-1], CONSUMER_MODEL.split('/', 1)[-1]}
        if not required_models <= models:
            raise RuntimeError(f'required models are unavailable: {sorted(required_models - models)}')
        for model in sorted(required_models):
            smoke[model] = api_smoke(api_base, model)
    result = {"blueprint_sha256": file_hash(blueprint), "blueprint_capabilities": sorted(blueprint_data["capabilities"]), "models": sorted(models), "api_smoke": smoke, "baseline": baseline, "feedback_source": feedback, 'validation_scope': 'offline_only' if offline else 'offline_and_live_models'}
    write_json(run_dir / "preflight.json", result)
    event(run_dir, "preflight_passed", **result)
    return result


def execute_pilot(run_dir: Path, args: argparse.Namespace, api_base: str) -> dict[str, Any]:
    checkpoint_path = run_dir / 'checkpoint.json'
    checkpoint = read_json(checkpoint_path) if checkpoint_path.exists() else {
        'producer': {}, 'consumer': {}, 'variants': {'baseline': BASELINE_VARIANT}, 'generation_attempts': {}}
    producer, variants = checkpoint['producer'], checkpoint['variants']

    def save_checkpoint() -> None:
        checkpoint['updated_at'] = now()
        write_json(checkpoint_path, checkpoint)
        write_json(run_dir / 'producer-summary.json', producer)

    def next_attempt(arm: str) -> int:
        attempt = checkpoint['generation_attempts'].get(arm, 0) + 1
        if attempt > 3:
            raise RuntimeError(f'{arm} exhausted three generation sessions; preserved for review')
        checkpoint['generation_attempts'][arm] = attempt
        save_checkpoint()
        return attempt

    producer['baseline'] = validate_candidate(BASELINE_VARIANT)
    if 'prior_only' not in producer:
        if args.prior_variant:
            check = validate_candidate(args.prior_variant)
            for entry in check['capabilities'].values():
                artifact = read_json(ROOT / entry['path'])
                if artifact.get('prior_blueprint_sha256') != file_hash(args.blueprint.resolve()):
                    raise ValueError('reused prior was generated from a different blueprint')
            variants['prior'] = args.prior_variant
            producer['prior_only'] = {'status': 'reused_passed_training_gate', 'variant': args.prior_variant,
                                      'source_candidate_checks': check, 'prior_generation_cost_not_zero': True}
        else:
            attempt = next_attempt('prior_only')
            variants['prior'] = f'deepseek-v4-pro-prior-{args.run_id}-g{attempt}'
            producer['prior_only'] = invoke_prior(run_dir, args.blueprint.resolve(), variants['prior'],
                                                   f'{args.run_id}-prior-g{attempt}', api_base)
        save_checkpoint()
    if args.skip_feedback:
        variants['primary'] = variants['prior']
        producer['feedback_only'] = {'status': 'skipped'}
        producer['prior_feedback'] = {'status': 'skipped'}
        save_checkpoint()
    else:
        for arm, parent, output_key in [('feedback_only', BASELINE_VARIANT, 'feedback'),
                                        ('prior_feedback', variants['prior'], 'primary')]:
            if arm in producer:
                continue
            attempt = next_attempt(arm)
            target = f'deepseek-v4-pro-{arm.replace("_", "-")}-{args.run_id}-g{attempt}'
            producer[arm] = invoke_feedback(run_dir, parent, target, arm, api_base,
                                            f'{args.run_id}-g{attempt}')
            variants[output_key] = target
            save_checkpoint()
    candidate_checks = {label: validate_candidate(variant) for label, variant in variants.items()}
    checks_path = run_dir / 'candidate-checks.json'
    if checks_path.exists() and read_json(checks_path) != candidate_checks:
        raise ValueError('frozen candidate artifacts changed; refusing to resume consumers')
    write_json(run_dir / 'candidate-checks.json', candidate_checks)
    consumers = checkpoint['consumer']
    if not args.skip_consumer:
        for label in ('baseline', 'primary'):
            if label not in consumers:
                consumers[label] = invoke_consumer(run_dir, variants[label], api_base, label, resume=args.resume)
                save_checkpoint()
    degraded = any(value.get('materialized', {}).get('fallback') for value in producer.values())
    status = 'producers_completed' if args.skip_consumer else (
        'pilot_completed_with_fallback' if degraded else 'pilot_completed')
    return {'status': status, 'run_id': args.run_id, 'producer': producer,
            'candidate_checks': candidate_checks, 'consumer': consumers,
            'development_only': True, 'independent_confirmation_opened': False,
            'consumer_scope': 'baseline and primary pilot, not full factorial or map ablation'}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=datetime.now().strftime("%Y%m%dT%H%M%S"))
    parser.add_argument("--blueprint", type=Path, default=BLUEPRINT)
    parser.add_argument("--proxy-port", type=int, default=4153)
    parser.add_argument("--validation-only", action="store_true")
    parser.add_argument('--offline-validation', action='store_true')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--prior-variant', default='')
    parser.add_argument("--skip-feedback", action="store_true")
    parser.add_argument("--skip-consumer", action="store_true")
    parser.add_argument("--keep-proxy", action="store_true")
    args = parser.parse_args()
    for name in ('HF_DATASETS_OFFLINE', 'HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE'):
        os.environ.setdefault(name, '1')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', args.run_id):
        raise SystemExit('invalid run ID')
    if args.prior_variant and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,159}', args.prior_variant):
        raise SystemExit('invalid prior variant')
    run_dir = ROOT / "runs/cepd-class-prior" / args.run_id
    if run_dir.exists() and any(run_dir.iterdir()) and not args.resume:
        raise SystemExit(f"refusing to reuse non-empty run directory: {run_dir}")
    if args.resume and not (run_dir / 'run_manifest.json').exists():
        raise SystemExit('resume requires an existing frozen run manifest')
    run_dir.mkdir(parents=True, exist_ok=True)
    lock = (run_dir / 'harness.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        raise SystemExit('harness already owns this run')
    api_base = f"http://127.0.0.1:{args.proxy_port}/v1"
    manifest = {
        "schema": "cepd-class-prior-harness-run-v1",
        "run_id": args.run_id,
        "created_at": now(),
        "blueprint": str(args.blueprint.resolve().relative_to(ROOT)),
        "blueprint_sha256": file_hash(args.blueprint.resolve()),
        "api_base": api_base,
        "generalizer_model": GENERALIZER_MODEL,
        "consumer_model": CONSUMER_MODEL,
        "upstream_base_url": UPSTREAM_BASE_URL,
        "baseline_variant": BASELINE_VARIANT,
        'prior_variant': args.prior_variant,
        'protocol': {'skip_feedback': args.skip_feedback, 'skip_consumer': args.skip_consumer,
                     'validation_only': args.validation_only, 'offline_validation': args.offline_validation,
                     'consumer_arms': ['baseline', 'primary'], 'confirmation_enabled': False},
        'source_hashes': {str(path.relative_to(ROOT)): file_hash(path)
                          for path in [Path(__file__), AUTO_SCRIPT, PRIOR_SCRIPT, ADAPTIVE_SCRIPT, CONSUMER_SCRIPT,
                                       ROOT / 'scripts/cepd_class_prior_watch.py']},
        "development_source": {"manifest": str(DEV_MANIFEST.relative_to(ROOT)), "ledger": str(DEV_LEDGER.relative_to(ROOT)),
                               'manifest_sha256': file_hash(DEV_MANIFEST), 'ledger_sha256': file_hash(DEV_LEDGER),
                               "status": "development_only_exploratory_feedback"},
        'baseline_candidate_hashes': {capability: file_hash(ROOT / 'data/cepd/generalized' / BASELINE_VARIANT / f'{capability}.json')
                                      for capability in load_auto_module().CAPABILITIES},
        "secret_policy": {"raw_api_key_persisted": False, "raw_api_key_logged": False, "environment_key_present": bool(os.environ.get(PROXY_API_KEY_ENV) or os.environ.get("CEPD_UPSTREAM_API_KEY"))},
    }
    signature_fields = {key: value for key, value in manifest.items() if key not in {'created_at', 'secret_policy'}}
    manifest['frozen_signature'] = digest(signature_fields)
    if args.resume:
        previous = read_json(run_dir / 'run_manifest.json')
        if previous.get('frozen_signature') != manifest['frozen_signature']:
            lock.close()
            raise SystemExit('resume refused: frozen sources or experimental protocol changed')
        manifest = previous
    write_json(run_dir / "run_manifest.json", manifest)
    proxy = None
    try:
        if not args.offline_validation:
            proxy = ensure_proxy(run_dir, api_base, args.proxy_port, args.keep_proxy)
        preflight(run_dir, args.blueprint.resolve(), api_base, offline=args.offline_validation)
        if args.validation_only or args.offline_validation:
            status = 'offline_validation_passed' if args.offline_validation else 'preflight_passed'
            write_json(run_dir / "summary.json", {"status": status, "run_id": args.run_id})
            return 0
        summary = execute_pilot(run_dir, args, api_base)
        write_json(run_dir / "summary.json", summary)
        event(run_dir, "harness_completed", status=summary['status'], run_id=args.run_id)
        return 0
    except Exception as error:
        status = 'waiting_for_balance' if getattr(error, 'code', None) == 402 else 'failed'
        message = re.sub(r'(?i)sk-[A-Za-z0-9_-]{8,}', '[REDACTED]', str(error)[:500])
        failure = {"status": status, "run_id": args.run_id, "error_type": type(error).__name__, "error": message}
        write_json(run_dir / "summary.json", failure)
        event(run_dir, "harness_failed", **failure)
        return 3
    finally:
        if proxy is not None and not args.keep_proxy:
            try:
                os.killpg(proxy.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        lock.close()


if __name__ == "__main__":
    raise SystemExit(main())
