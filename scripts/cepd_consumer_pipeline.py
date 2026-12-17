#!/usr/bin/env python3
"""Frozen paired consumers with infrastructure-only recovery and selection gates."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import importlib.metadata
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cepd_resource_ledger import summarize_run
from tool_reuse.mini_swe_agent.runs import SwebenchSingleRunConfig, prepare_swebench_single_run
from tool_reuse.schema import ReusableToolExposure, ReuseMode, Scope
from tool_reuse.transfer_exposures import _python_heredoc

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/cepd-consumer"
API = "http://127.0.0.1:4152/v1"
MODEL = "openai/deepseek-flash"
CANDIDATE_VARIANT = "deepseek-v4-pro-grouped-v1"
EXPERIMENT_CONTEXT: dict[str, Any] | None = None
PROMPT = "configs/mini_swe_agent/swebench_transfer_tool_reuse.yaml"
ENVIRONMENT = "configs/mini_swe_agent/tool_reuse_environment.yaml"
WORKERS, STEP_LIMIT, MAX_ATTEMPTS = 2, 80, 3
EXPOSURE_SMOKE_STEPS = 0
WALL_SECONDS, STALL_SECONDS = 3600, 600
TERMINAL = {"Submitted", "LimitsExceeded", "FormatError", "RepeatedFormatError", "TimeExceeded"}
HALT = False
CAPABILITIES = {
    "django_orm": {
        "repo": "django/django",
        "train": ["django__django-10554", "django__django-11603", "django__django-10880", "django__django-11490", "django__django-11299", "django__django-11265", "django__django-11734", "django__django-13569"],
        "validation": ["django__django-12663", "django__django-14351", "django__django-15375", "django__django-15554"],
        "test": ["django__django-15957", "django__django-16032", "django__django-16263", "django__django-12774", "django__django-13158", "django__django-13406", "django__django-14017", "django__django-14140", "django__django-15128", "django__django-15382"],
    },
    "sympy_printer": {
        "repo": "sympy/sympy",
        "train": ["sympy__sympy-13798", "sympy__sympy-14248", "sympy__sympy-14531", "sympy__sympy-15345"],
        "validation": ["sympy__sympy-15976", "sympy__sympy-18763"],
        "test": ["sympy__sympy-16766", "sympy__sympy-19346", "sympy__sympy-20916", "sympy__sympy-21930", "sympy__sympy-22080", "sympy__sympy-22914", "sympy__sympy-23262"],
    },
}


@dataclass(frozen=True)
class Job:
    capability: str
    phase: str
    arm: str
    task: str

    @property
    def key(self) -> str:
        return f"{self.capability}.{self.phase}.{self.arm}.{self.task}"


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def event(message: str, **fields: Any) -> None:
    row = {"time": now(), "message": message, **fields}
    RUN.mkdir(parents=True, exist_ok=True)
    with (RUN / "events.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps(row, ensure_ascii=False), flush=True)


def save(state: dict[str, Any]) -> None:
    state["updated_at"] = now()
    atomic_json(RUN / "state.json", state)


def heartbeat(state: dict[str, Any], active: list[str]) -> None:
    atomic_json(RUN / "heartbeat.json", {"time": now(), "pid": os.getpid(), "status": state.get("status"), "active": active})


def stopped() -> bool:
    return HALT or (RUN / "STOP").exists()


def signal_stop(signum: int, frame: Any) -> None:
    global HALT
    HALT = True


def build_manifest() -> dict[str, Any]:
    candidates = {}
    for capability, spec in CAPABILITIES.items():
        groups = [set(spec[phase]) for phase in ("train", "validation", "test")]
        if any(groups[left] & groups[right] for left, right in ((0, 1), (0, 2), (1, 2))):
            raise ValueError(f"split overlap: {capability}")
        path = ROOT / "data/cepd/generalized" / CANDIDATE_VARIANT / f"{capability}.json"
        artifact = read_json(path)
        result = artifact.get("result", {})
        if artifact.get("schema") != "cepd-auto-passed-training-gate-v1" or result.get("capability") != capability:
            raise ValueError(f"candidate gate/capability mismatch: {capability}")
        suites = result.get("micro_suites", [])
        if not suites or len({suite["suite_id"] for suite in suites}) != len(suites):
            raise ValueError(f"missing or duplicate suites: {capability}")
        candidates[capability] = {"path": str(path.relative_to(ROOT)), "sha256": file_hash(path), "suite_count": len(suites)}
    source_paths = [PROMPT, ENVIRONMENT, "scripts/cepd_consumer_pipeline.py", "scripts/cepd_group_train_probes.py", "scripts/cepd_resource_ledger.py", "src/tool_reuse/mini_swe_agent/runs.py", "src/tool_reuse/mini_swe_agent/environment.py", "src/tool_reuse/mini_swe_agent/agent.py", "src/tool_reuse/reusable_tools.py", "src/tool_reuse/schema.py"]
    base = {
        "schema": "cepd-paired-consumer-v2", "model": MODEL, "api_base": API,
        "round": EXPERIMENT_CONTEXT or {"candidate_variant": CANDIDATE_VARIANT, "change": "frozen candidate evaluated against fresh paired empty controls", "baseline": "new empty assignments in this run; no historical outcome substitution", "validation": "adaptive development validation, not independent confirmation"},
        "dataset": "princeton-nlp/SWE-Bench_Verified", "evaluation_dataset": "SWE-bench/SWE-bench_Verified", "dataset_split": "test",
        "environment_snapshot": environment_snapshot(),
        "capabilities": CAPABILITIES, "candidates": candidates,
        "protocol": {"prompt": PROMPT, "environment": ENVIRONMENT, "arms": ["empty", "auto"], "same_prompt_both_arms": True, "seeds": 1, "workers": WORKERS, "steps": STEP_LIMIT, "exposure_smoke_steps": EXPOSURE_SMOKE_STEPS, "exposure_smoke_scope": "first development task per capability; auto-only; not correctness evidence", "wall_seconds": WALL_SECONDS, "stall_seconds": STALL_SECONDS, "attempts_infrastructure_only": MAX_ATTEMPTS, "container_owner_label": "tool_reuse.run_id", "stderr_adapter": "probe stdout only; complete stderr retained in per-run tool_stderr.jsonl; exit codes unchanged"},
        "selection": {"resolved_count_no_decrease": True, "real_invocations_required": True, "itt_input_strictly_lower": True, "invoked_paired_input_max_ratio": 1.10, "observation_output_max_bytes": 1200, "per_suite_runtime_max_seconds": 10, "test_only_after_persisted_selection": True},
        "split_audit": {"printer_excluded": {"sympy__sympy-13852": "polylog evaluation, not printing", "sympy__sympy-13878": "CDF integration, not printing", "sympy__sympy-13974": "TensorProduct evaluation, not printing", "sympy__sympy-14711": "vector addition, not printing"}, "printer_validation_basis": "first two chronological non-train true-printer tasks in legacy printer pool; metadata only, no historical scores consulted", "printer_extra_test": "23262 explicitly concerns Python code printing; legacy evalf assignment is invalid", "orm_assignment_continuation": "fresh paired assignments; historical directories preserved without reuse"},
        "limitations": ["small corrected capability splits; printer 4/2/7 and ORM 8/4/10, not full-scale 8/6/12", "legacy pools and validation-to-test role corrections have prior exposure; none claimed pristine", "single seed; no statistical noninferiority claim", "sympy__sympy-22080 retained despite known historical image issue", "no history-compression arm", "ORM adopted candidate contains singleton micro-suites; not the original proposed 2-6 probes per suite"],
        "sources": {path: file_hash(ROOT / path) for path in source_paths},
        "packages": {name: importlib.metadata.version(name) for name in ("mini-swe-agent", "swebench", "datasets", "litellm")},
    }
    if EXPERIMENT_CONTEXT:
        for field in ('split_audit', 'limitations'):
            if field in EXPERIMENT_CONTEXT:
                base[field] = EXPERIMENT_CONTEXT[field]
    manifest_id = digest(base)[:12]
    base.update(manifest_id=manifest_id, exposures={})
    for capability, candidate in candidates.items():
        result = read_json(ROOT / candidate["path"])["result"]
        rows = []
        for target in CAPABILITIES[capability]["validation"] + CAPABILITIES[capability]["test"]:
            for suite in result["micro_suites"]:
                exposure = ReusableToolExposure(
                    tool_id=f"cepd_auto_{capability}_{suite['suite_id']}", name=f"cepd_auto_{capability}_{suite['suite_id']}",
                    what_it_does=f"Frozen {capability} diagnostic: {suite.get('listing') or suite.get('uncertainty_family') or suite['suite_id']}",
                    args=[], expected_output="One JSON object: observations only; bounded base fields and optional declared low-leak categorical facts; not correctness.",
                    command_template=_python_heredoc(suite["script"]), timeout_seconds=15,
                    expose_to_task_id=target, source_task_id=f"cepd_auto_generalized_{capability}", source_repo=CAPABILITIES[capability]["repo"],
                    source_self_labeled_scope=Scope.REPO, reference_scope=Scope.REPO, reuse_mode=ReuseMode.LIGHT_PARAMETERIZATION,
                    notes=f"Frozen train-gated candidate {candidate['sha256']}; manifest {manifest_id}",
                )
                rows.append(exposure.model_dump(mode="json"))
        path = ROOT / "data/cepd/consumer" / manifest_id / f"{capability}.jsonl"
        text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        if path.exists() and path.read_text(encoding="utf-8") != text:
            raise ValueError(f"frozen exposure changed: {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        base["exposures"][capability] = {"path": str(path.relative_to(ROOT)), "sha256": file_hash(path)}
    path = ROOT / "data/cepd/consumer" / manifest_id / "empty.jsonl"
    if path.exists() and path.stat().st_size:
        raise ValueError("empty exposure is not empty")
    path.write_text("", encoding="utf-8")
    base["empty_exposure"] = str(path.relative_to(ROOT))
    existing = read_json(RUN / "manifest.json")
    if existing and existing != base:
        raise ValueError("frozen manifest changed; archive state and explicitly start a new experiment")
    atomic_json(RUN / "manifest.json", base)
    return base


def environment_snapshot() -> dict[str, Any]:
    from datasets import load_dataset
    agent_data = load_dataset("princeton-nlp/SWE-Bench_Verified", split="test")
    eval_data = load_dataset("SWE-bench/SWE-bench_Verified", split="test")
    agent_rows = {row["instance_id"]: row for row in agent_data}
    eval_rows = {row["instance_id"]: row for row in eval_data}
    images = {}
    for spec in CAPABILITIES.values():
        for task in spec["validation"] + spec["test"]:
            agent_row, eval_row = agent_rows[task], eval_rows[task]
            if any(agent_row.get(field) != eval_row.get(field) for field in ("base_commit", "problem_statement", "patch", "test_patch")):
                raise ValueError(f"consumer/evaluation dataset mismatch: {task}")
            image = str(eval_row["image"])
            image = image.removeprefix("docker.io/")
            mirror = "docker.1ms.run/" + image
            check = subprocess.run(["docker", "image", "inspect", mirror, "--format", "{{.Id}}"], capture_output=True, text=True, timeout=20)
            title = agent_row["problem_statement"].splitlines()[0]
            if spec["repo"] == "sympy/sympy" and not any(word in title.lower() for word in ("print", "parenthes", "srepr", "lambdify")):
                raise ValueError(f"printer capability metadata mismatch: {task}: {title}")
            images[task] = {"image": mirror, "id": check.stdout.strip() if check.returncode == 0 else None, "base_commit": agent_row["base_commit"], "title": title}
    missing_validation = [task for spec in CAPABILITIES.values() for task in spec["validation"] if images[task]["id"] is None]
    if missing_validation:
        raise ValueError(f"missing cached validation images: {missing_validation}")
    return {"consumer_fingerprint": agent_data._fingerprint, "evaluation_fingerprint": eval_data._fingerprint, "images": images}


def jobs_for(phase: str, selected: list[str] | None = None) -> list[Job]:
    return [Job(capability, phase, arm, task) for capability in (selected if selected is not None else CAPABILITIES) for task in CAPABILITIES[capability][phase] for arm in ("empty", "auto")]


def config_for(job: Job, manifest: dict[str, Any]) -> SwebenchSingleRunConfig:
    exposure = manifest["empty_exposure"] if job.arm == "empty" else manifest["exposures"][job.capability]["path"]
    steps = EXPOSURE_SMOKE_STEPS if job.phase == 'smoke' else STEP_LIMIT
    return SwebenchSingleRunConfig(instance=job.task, subset="verified", split="test", swebench_config=PROMPT, tool_reuse_config=ENVIRONMENT, model=MODEL, api_base=API, api_key="local-proxy", cost_tracking="ignore_errors", cost_limit="0", step_limit=steps, reusable_tools=Path(exposure), extra_configs=("environment.timeout=120", "environment.tool_reuse_docker_image_prefix=docker.1ms.run", "environment.tool_reuse_separate_stderr=true"), yolo=True, exit_immediately=True)


def observation_error(output: str) -> str | None:
    try:
        payload = json.loads(output)
    except ValueError:
        return "non-JSON probe stdout"
    if not isinstance(payload, dict) or set(payload) != {"observations"} or not isinstance(payload["observations"], list) or not payload["observations"]:
        return "probe top-level observation contract"
    if len(output.encode()) > 1200:
        return "probe output exceeds 1200 bytes"
    base_keys = {"probe", "status", "error_type", "shape", "enum", "length"}
    for observation in payload["observations"]:
        if not isinstance(observation, dict) or set(observation) not in (base_keys, base_keys | {"facts"}):
            return "probe observation keys"
        if not isinstance(observation["probe"], str) or observation["status"] not in ("ok", "error"):
            return "probe identity/status"
        if observation["error_type"] is not None and (not isinstance(observation["error_type"], str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]{0,63}", observation["error_type"])):
            return "probe error_type"
        if observation["shape"] not in ("none", "scalar", "sequence", "mapping", "record") or observation["enum"] not in ("none", "empty", "nonempty", "exception", "other"):
            return "probe shape/enum"
        if type(observation["length"]) is not int or not 0 <= observation["length"] <= 256:
            return "probe length"
        if "facts" in observation:
            facts = observation["facts"]
            if not isinstance(facts, dict) or not 1 <= len(facts) <= 4:
                return "probe facts shape"
            for key, value in facts.items():
                if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}", key):
                    return "probe fact key"
                if type(value) is bool:
                    continue
                if type(value) is int and -256 <= value <= 256:
                    continue
                if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", value) and not re.search(r"(?:^|[_:.-])(?:pass|fail|correct|incorrect|expected|unexpected|accepted|rejected)(?:$|[_:.-])", value, re.IGNORECASE):
                    continue
                return "probe fact value"
    return None


def inspect_protocol(job: Job, directory: Path, expected_count: int, final: bool = False) -> dict[str, Any]:
    messages = read_json(directory / "trajectory.json").get("messages", [])
    errors, listings, calls, commands = [], [], [], []
    for message in messages:
        if not isinstance(message, dict):
            continue
        extra = message.get("extra") or {}
        if message.get("role") == "assistant":
            for call in message.get("tool_calls", []):
                try:
                    arguments = call.get("function", {}).get("arguments", {})
                    arguments = json.loads(arguments) if isinstance(arguments, str) else arguments
                    if isinstance(arguments, dict) and "command" in arguments:
                        commands.append(arguments["command"])
                except ValueError:
                    pass
        reuse = extra.get("tool_reuse") or {}
        if reuse.get("listed_reusable_tools"):
            listings.append(reuse.get("tool_count"))
            if reuse.get("tool_count") != expected_count:
                errors.append("exposure listing count mismatch")
        raw = extra.get("raw_output")
        if raw is None:
            raw = message.get("content", "")
        if isinstance(raw, str) and message.get("role") != "assistant" and any(text in raw for text in ("list_reusable_tools: command not found", "run_reusable_tool: command not found", "list_reusable_tools failed:", "run_reusable_tool failed:")):
            errors.append("reusable command unavailable or malformed invocation")
        if reuse.get("ran_reusable_tool"):
            if job.arm == "empty":
                errors.append("empty arm invoked a reusable tool")
            output = str(raw)
            header = output.split("\n", 1)[0]
            if output.startswith("reusable tool "):
                output = output.partition("\n")[2]
            contract_error = observation_error(output.strip())
            duration = reuse.get("runtime_seconds")
            calls.append({"tool_id": reuse.get("tool_id"), "bytes": len(output.encode()), "contract_error": contract_error, "seconds": duration})
            if contract_error:
                errors.append(contract_error)
            if "returncode=" in header and "returncode=0" not in header:
                errors.append("reusable suite nonzero return")
            if isinstance(duration, (int, float)) and duration > 10:
                errors.append("suite runtime exceeds 10 seconds")
    if commands and str(commands[0]).strip() != "list_reusable_tools":
        errors.append("first command violated listing protocol")
    if final and not listings:
        errors.append("required initial tool listing missing")
    return {"errors": sorted(set(errors)), "listings": listings, "calls": calls, "assistant_commands": len(commands)}


def billing_error(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in (
        'insufficient_balance', 'insufficient balance', 'payment required',
        '"status_code": 402', '"status_code":402', 'http error 402'))


def log_billing_error(path: Path) -> bool:
    if not path.exists():
        return False
    with path.open('rb') as handle:
        handle.seek(max(0, path.stat().st_size - 65536))
        return billing_error(handle.read().decode('utf-8', errors='replace'))


def classify_artifacts(directory: Path) -> tuple[str, str]:
    metadata = read_json(directory / "run.json")
    trajectory = read_json(directory / "trajectory.json")
    exit_status = metadata.get("agent_exit_status") or trajectory.get("info", {}).get("exit_status")
    if metadata.get("status") == "completed" and exit_status in TERMINAL and isinstance(trajectory.get("messages"), list):
        return "outcome", str(exit_status)
    text = json.dumps(trajectory.get("info", {})) + str(metadata.get("error", ""))
    if billing_error(text):
        return "billing_blocked", "upstream insufficient balance"
    if any(marker in text.lower() for marker in ("authentication", "unauthorized", "invalid api key", "permission denied")):
        return "fatal", "credentials or permissions require operator action"
    return "infrastructure", str(exit_status or metadata.get("status") or "missing artifacts")


def terminate_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=15)


def cleanup_attempt(attempt: dict[str, Any], reason: str) -> None:
    directory = ROOT / attempt["run_dir"]
    run_id = directory.name
    found = subprocess.run(["docker", "ps", "-aq", "--filter", f"label=tool_reuse.run_id={run_id}"], capture_output=True, text=True, timeout=20, check=False)
    if found.returncode != 0:
        raise RuntimeError("cannot audit owned containers after interruption")
    for container_id in found.stdout.split():
        inspected = subprocess.run(["docker", "inspect", container_id], capture_output=True, text=True, timeout=20, check=False)
        if inspected.returncode != 0:
            continue
        records = json.loads(inspected.stdout)
        if len(records) != 1 or records[0].get("Config", {}).get("Labels", {}).get("tool_reuse.run_id") != run_id:
            raise RuntimeError("container ownership changed during cleanup")
        removed = subprocess.run(["docker", "rm", "-f", container_id], capture_output=True, text=True, timeout=60, check=False)
        if removed.returncode != 0:
            raise RuntimeError(f"owned container cleanup failed: {container_id}")
    metadata = read_json(directory / "run.json")
    if metadata.get("status") == "running":
        metadata.update(status="interrupted", returncode=143, error=reason, updated_at=now())
        atomic_json(directory / "run.json", metadata)


def start_job(job: Job, manifest: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    entry = state["jobs"].setdefault(job.key, {"attempts": []})
    number = len(entry["attempts"]) + 1
    run_id = f"cepd-c2-{manifest['manifest_id']}-{job.phase}-{job.arm}-{job.task}-a{number}"
    directory = ROOT / "runs" / run_id
    if directory.exists():
        raise ValueError(f"refusing to overwrite assigned run: {directory}")
    log_path = RUN / "logs" / f"{run_id}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    attempt = {"run_dir": str(directory.relative_to(ROOT)), "started_at": now(), "status": "launching", "log": str(log_path.relative_to(ROOT))}
    entry["attempts"].append(attempt)
    entry["status"] = "running"
    save(state)
    args = [str(ROOT / ".venv/bin/tool-reuse"), "run-swebench-single", "--instance", job.task, "--subset", "verified", "--split", "test", "--runs-dir", "runs", "--run-id", run_id, "--swebench-config", PROMPT, "--tool-reuse-config", ENVIRONMENT, "--model", MODEL, "--api-base", API, "--api-key", "local-proxy", "--cost-tracking", "ignore_errors", "--cost-limit", "0", "--step-limit", str(config_for(job, manifest).step_limit), "--reusable-tools", str(config_for(job, manifest).reusable_tools), "--yolo", "--exit-immediately"]
    for override in config_for(job, manifest).extra_configs:
        args.extend(["--config", override])
    args.extend(["--config", "environment.run_args=" + json.dumps(["--rm", "--label", f"tool_reuse.run_id={run_id}"])])
    env = os.environ.copy()
    env.update(HF_DATASETS_OFFLINE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONUNBUFFERED="1", MSWEA_COST_TRACKING="ignore_errors")
    handle = log_path.open("ab")
    try:
        process = subprocess.Popen(args, cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
    finally:
        handle.close()
    attempt.update(status="running", pid=process.pid)
    save(state)
    event("started task", job=job.key, attempt=number, pid=process.pid)
    return {"job": job, "process": process, "attempt": attempt, "directory": directory, "log": log_path, "start": time.monotonic(), "progress": time.monotonic(), "size": -1}


def finalize_job(job: Job, manifest: dict[str, Any], state: dict[str, Any], attempt: dict[str, Any], reason: str | None = None) -> None:
    entry = state["jobs"][job.key]
    directory = ROOT / attempt["run_dir"]
    category, detail = classify_artifacts(directory)
    if reason == 'upstream insufficient balance':
        category, detail = 'billing_blocked', reason
    expected = 0 if job.arm == "empty" else manifest["candidates"][job.capability]["suite_count"]
    protocol = inspect_protocol(job, directory, expected, final=category == "outcome")
    attempt.update(finished_at=now(), status=category, detail=reason or detail, protocol=protocol)
    if protocol["errors"] and category != 'billing_blocked':
        attempt["status"] = "protocol_error"
    entry["status"] = attempt["status"]
    if attempt["status"] == "outcome":
        entry["assigned_run"] = attempt["run_dir"]
    elif attempt["status"] == "infrastructure":
        infrastructure_attempts = sum(item['status'] == 'infrastructure' for item in entry['attempts'])
        entry["status"] = "exhausted" if infrastructure_attempts >= MAX_ATTEMPTS else "pending"
    save(state)
    event("finished task", job=job.key, status=entry["status"], detail=attempt["detail"], protocol=protocol)


def reconcile_job(job: Job, manifest: dict[str, Any], state: dict[str, Any]) -> None:
    entry = state["jobs"].setdefault(job.key, {"attempts": []})
    if entry.get("status") in ("outcome", "protocol_error", "exhausted", "fatal"):
        return
    if entry["attempts"] and entry["attempts"][-1]["status"] in ("running", "launching"):
        attempt = entry["attempts"][-1]
        pid = attempt.get("pid")
        if pid:
            try:
                command = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace")
            except OSError:
                command = ""
            if Path(attempt["run_dir"]).name in command:
                if os.getpgid(pid) != pid:
                    raise RuntimeError(f"orphan process is not its own group leader: {pid}")
                os.killpg(pid, signal.SIGTERM)
                deadline = time.monotonic() + 15
                while Path(f"/proc/{pid}").exists() and time.monotonic() < deadline:
                    time.sleep(1)
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        cleanup_attempt(attempt, "reconciled interrupted pipeline owner")
        finalize_job(job, manifest, state, attempt)


def run_jobs(jobs: list[Job], manifest: dict[str, Any], state: dict[str, Any]) -> bool:
    for job in jobs:
        reconcile_job(job, manifest, state)
    active: dict[str, dict[str, Any]] = {}
    try:
        while not stopped():
            failed = [job.key for job in jobs if state["jobs"][job.key].get("status") in ("protocol_error", "exhausted", "fatal")]
            if failed:
                state.update(status="needs_attention", failed_jobs=failed)
                save(state)
                return False
            billing = [job.key for job in jobs if state['jobs'][job.key].get('status') == 'billing_blocked']
            if billing:
                state.update(status='waiting_for_balance', billing_jobs=billing)
                save(state)
                return False
            for job in jobs:
                if len(active) >= WORKERS:
                    break
                if any(log_billing_error(running['log']) for running in active.values()):
                    break
                entry = state["jobs"][job.key]
                if entry.get("status") not in ("outcome", "running"):
                    active[job.key] = start_job(job, manifest, state)
            for key, running in list(active.items()):
                process, job = running["process"], running["job"]
                paths = [running["log"], running["directory"] / "trajectory.json", running["directory"] / "tool_invocations.jsonl"]
                size = sum(path.stat().st_size for path in paths if path.exists())
                if size != running["size"]:
                    running.update(size=size, progress=time.monotonic())
                expected = 0 if job.arm == "empty" else manifest["candidates"][job.capability]["suite_count"]
                protocol = inspect_protocol(job, running["directory"], expected)
                reason = None
                if log_billing_error(running['log']):
                    reason = 'upstream insufficient balance'
                elif protocol["errors"]:
                    reason = "; ".join(protocol["errors"])
                elif time.monotonic() - running["start"] > WALL_SECONDS:
                    reason = "task wall timeout"
                elif time.monotonic() - running["progress"] > STALL_SECONDS:
                    reason = "task stalled without artifact/log progress"
                if reason:
                    terminate_group(process)
                    cleanup_attempt(running["attempt"], reason)
                if process.poll() is not None:
                    finalize_job(job, manifest, state, running["attempt"], reason)
                    del active[key]
            heartbeat(state, list(active))
            if all(state["jobs"][job.key].get("status") == "outcome" for job in jobs):
                return True
            time.sleep(5)
        state["status"] = "stopped"
        save(state)
        return False
    finally:
        for running in active.values():
            terminate_group(running["process"])
            cleanup_attempt(running["attempt"], "supervisor stop or peer failure")
            finalize_job(running["job"], manifest, state, running["attempt"], "supervisor stop or peer failure")


def run_checked(args: list[str], log_path: Path, state: dict[str, Any], timeout: int = 3600) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update(HF_DATASETS_OFFLINE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONUNBUFFERED="1")
    with log_path.open("ab") as handle:
        process = subprocess.Popen(args, cwd=ROOT, env=env, stdout=handle, stderr=subprocess.STDOUT, start_new_session=True)
        started = time.monotonic()
        try:
            while process.poll() is None:
                heartbeat(state, [f"evaluation:{process.pid}"])
                if stopped() or time.monotonic() - started > timeout:
                    terminate_group(process)
                    return 124
                time.sleep(5)
            return process.returncode
        finally:
            if process.poll() is None:
                terminate_group(process)


def evaluate(job: Job, state: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    entry = state["jobs"][job.key]
    cached = entry.get("evaluation", {})
    if cached.get("status") == "complete":
        return cached
    directory = ROOT / entry["assigned_run"]
    info = read_json(directory / "trajectory.json").get("info", {})
    submission = info.get("submission")
    if info.get("exit_status") != "Submitted" or not isinstance(submission, str) or not submission.strip():
        result = {"status": "complete", "resolved": False, "reason": "no submitted patch; valid unsuccessful ITT outcome"}
    else:
        root = RUN / "evaluation" / manifest["manifest_id"] / job.key
        root.mkdir(parents=True, exist_ok=True)
        predictions = root / "predictions.jsonl"
        predictions.write_text(json.dumps({"instance_id": job.task, "model_name_or_path": MODEL, "model_patch": submission}) + "\n", encoding="utf-8")
        from datasets import load_dataset
        eval_row = next(row for row in load_dataset(manifest["evaluation_dataset"], split="test") if row["instance_id"] == job.task)
        eval_row["image"] = manifest["environment_snapshot"]["images"][job.task]["image"]
        dataset_path = root / "evaluation_instance.json"
        dataset_path.write_text(json.dumps([eval_row]) + "\n", encoding="utf-8")
        run_id = f"cepd-c2-{manifest['manifest_id']}-{job.phase}-{job.arm}"
        report = ROOT / "logs/run_evaluation" / run_id / MODEL.replace("/", "__") / job.task / "report.json"
        result = {"status": "infrastructure", "resolved": None, "report": str(report.relative_to(ROOT))}
        for attempt in range(1, 3):
            if stopped():
                return result
            if not report.exists():
                args = [sys.executable, "-m", "swebench.harness.run_evaluation", "--dataset_name", str(dataset_path), "--split", "test", "--predictions_path", str(predictions), "--max_workers", "1", "--run_id", run_id, "--instance_ids", job.task, "--timeout", "600", "--report_dir", str(root)]
                returncode = run_checked(args, root / "evaluation.log", state, timeout=1800)
                result.update(returncode=returncode, attempts=attempt)
            report_data = read_json(report).get(job.task, {})
            if report_data.get("infra_failure"):
                result.update(status="infrastructure", resolved=None, reason=report_data.get("infra_failure_reason", "official evaluator flagged infrastructure"))
                break
            if isinstance(report_data.get("resolved"), bool):
                result.update(status="complete", resolved=report_data["resolved"])
                break
        if result["status"] != "complete":
            event("official evaluation infrastructure failure", job=job.key, result=result)
    entry["evaluation"] = result
    save(state)
    return result


def summarize(jobs: list[Job], state: dict[str, Any], manifest: dict[str, Any], phase: str) -> dict[str, Any]:
    rows, failed_attempts = [], []
    for job in jobs:
        entry = state["jobs"][job.key]
        evaluation = evaluate(job, state, manifest)
        directory = ROOT / entry["assigned_run"]
        row = {**summarize_run(directory), "capability": job.capability, "phase": phase, "arm": job.arm, "task": job.task, "evaluation": evaluation, "attempt_count": len(entry["attempts"])}
        first, last = entry["attempts"][-1]["started_at"], entry["attempts"][-1]["finished_at"]
        row["episode_wall_seconds"] = (datetime.fromisoformat(last) - datetime.fromisoformat(first)).total_seconds()
        rows.append(row)
        for attempt in entry["attempts"]:
            if attempt["run_dir"] != entry["assigned_run"]:
                failed_attempts.append({**summarize_run(ROOT / attempt["run_dir"]), "job": job.key, "attempt": attempt})
    report = {"schema": "cepd-paired-ledger-v2", "manifest_id": manifest["manifest_id"], "phase": phase, "rows": rows, "failed_infrastructure_attempts": failed_attempts, "all_attempts_input_tokens": sum(row["input_tokens"] for row in rows + failed_attempts), "latency_note": "episode_wall_seconds is measured wall time; model_request_span_s is only message timestamp span", "limitations": manifest["limitations"]}
    atomic_json(RUN / f"{phase}_ledger.json", report)
    return report


def select_validation(report: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    decisions = {}
    for capability in CAPABILITIES:
        empty = [row for row in report["rows"] if row["capability"] == capability and row["arm"] == "empty"]
        treatment = [row for row in report["rows"] if row["capability"] == capability and row["arm"] == "auto"]
        evaluations_complete = all(row["evaluation"]["status"] == "complete" for row in empty + treatment)
        expected = len(CAPABILITIES[capability]["validation"])
        invoked = [row for row in treatment if row["tool_invocations"] > 0]
        baseline = {row["task"]: row for row in empty}
        checks = {
            "paired_assignment_complete": len(empty) == len(treatment) == expected,
            "official_correctness_complete": evaluations_complete,
            "resolved_count_no_decrease": evaluations_complete and sum(row["evaluation"].get("resolved") is True for row in treatment) >= sum(row["evaluation"].get("resolved") is True for row in empty),
            "real_invocations": bool(invoked),
            "usage_available": all(row["input_tokens"] > 0 for row in empty + treatment),
            "itt_input_lower": sum(row["input_tokens"] for row in treatment) < sum(row["input_tokens"] for row in empty),
            "invoked_subset_budget": bool(invoked) and all(row["task"] in baseline for row in invoked) and sum(row["input_tokens"] for row in invoked) <= 1.10 * sum(baseline[row["task"]]["input_tokens"] for row in invoked),
        }
        decisions[capability] = {"selected": all(checks.values()), "checks": checks, "empty_input": sum(row["input_tokens"] for row in empty), "auto_input": sum(row["input_tokens"] for row in treatment), "empty_resolved": sum(row["evaluation"].get("resolved") is True for row in empty), "auto_resolved": sum(row["evaluation"].get("resolved") is True for row in treatment)}
    return {"manifest_id": manifest["manifest_id"], "validation_ledger_sha256": digest(report), "decisions": decisions, "selected_capabilities": [capability for capability, decision in decisions.items() if decision["selected"]], "rule": manifest["selection"]}


def preflight(manifest: dict[str, Any]) -> None:
    with urllib.request.urlopen(API + "/models", timeout=15) as response:
        models = {item["id"] for item in json.load(response).get("data", [])}
    if MODEL.split('/', 1)[-1] not in models:
        raise ValueError("configured consumer model unavailable")
    for job in jobs_for("validation"):
        prepared = prepare_swebench_single_run(config_for(job, manifest), runs_dir=ROOT / "runs", run_id="config-check")
        values = [prepared.command[index + 1] for index, part in enumerate(prepared.command[:-1]) if part == "--config"]
        if values[:2] != [PROMPT, ENVIRONMENT]:
            raise ValueError(f"unsafe config merge order: {values[:2]}")
    event("preflight passed", manifest_id=manifest["manifest_id"])


def exposure_smoke(manifest: dict[str, Any], state: dict[str, Any]) -> bool:
    jobs = [Job(capability, 'smoke', 'auto', spec['validation'][0])
            for capability, spec in CAPABILITIES.items()]
    state['status'] = 'exposure_smoke_running'
    save(state)
    if not run_jobs(jobs, manifest, state):
        return False
    rows = []
    decisions = {}
    for job in jobs:
        entry = state['jobs'][job.key]
        directory = ROOT / entry['assigned_run']
        protocol = inspect_protocol(job, directory, manifest['candidates'][job.capability]['suite_count'], final=True)
        row = {**summarize_run(directory), 'capability': job.capability, 'phase': 'smoke',
               'task': job.task, 'protocol': protocol}
        rows.append(row)
        decisions[job.capability] = bool(protocol['calls']) and not protocol['errors']
    passed = bool(decisions) and all(decisions.values())
    atomic_json(RUN / 'exposure_smoke.json', {
        'schema': 'cepd-exposure-smoke-v1', 'manifest_id': manifest['manifest_id'],
        'status': 'passed' if passed else 'failed', 'decisions': decisions, 'rows': rows,
        'all_attempts_input_tokens': sum(summarize_run(ROOT / attempt['run_dir'])['input_tokens']
            for job in jobs for attempt in state['jobs'][job.key]['attempts']),
        'steps': EXPOSURE_SMOKE_STEPS, 'correctness_evaluated': False,
        'development_only': True, 'reason': 'each capability requires a real valid invocation; no forced-use prompt',
    })
    state['status'] = 'exposure_smoke_passed' if passed else 'exposure_smoke_failed'
    save(state)
    event('exposure smoke completed', passed=passed, decisions=decisions)
    return passed


def main() -> int:
    global STEP_LIMIT, EXPOSURE_SMOKE_STEPS
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--validation-only", action="store_true")
    parser.add_argument("--resume-billing", action="store_true")
    parser.add_argument('--step-limit', type=int, default=STEP_LIMIT)
    parser.add_argument('--exposure-smoke-steps', type=int, default=EXPOSURE_SMOKE_STEPS)
    args = parser.parse_args()
    if not 1 <= args.step_limit <= 240 or not 0 <= args.exposure_smoke_steps <= 12:
        raise ValueError('step limit must be 1-240 and exposure smoke 0-12')
    STEP_LIMIT, EXPOSURE_SMOKE_STEPS = args.step_limit, args.exposure_smoke_steps
    RUN.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, signal_stop)
    signal.signal(signal.SIGINT, signal_stop)
    with (RUN / "pipeline.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("consumer pipeline already active", flush=True)
            return 0
        state = read_json(RUN / "state.json") or {"schema": "cepd-consumer-v2", "jobs": {}}
        if state.get('status') == 'exposure_smoke_failed':
            print('previous smoke failed; preserve this frozen negative result and use a new round', flush=True)
            return 4
        if args.resume_billing and state.get('status') == 'waiting_for_balance':
            for entry in state['jobs'].values():
                if entry.get('status') == 'billing_blocked':
                    entry['status'] = 'pending'
            state['status'] = 'resuming_after_balance_check'
            save(state)
        if not args.prepare_only and state.get("status") in ("completed", "validation_no_candidate", "needs_attention"):
            frozen = read_json(RUN / "manifest.json")
            if frozen.get("manifest_id") != state.get("manifest_id"):
                raise ValueError("terminal state and frozen manifest disagree")
            print(json.dumps({"status": state["status"], "manifest_id": state.get("manifest_id"), "message": "existing terminal experiment preserved; explicit new control directory required for a new round"}), flush=True)
            return 0
        try:
            manifest = build_manifest()
            if state.get("manifest_id") not in (None, manifest["manifest_id"]):
                raise ValueError("state belongs to a different frozen manifest")
            state.update(manifest_id=manifest["manifest_id"], pid=os.getpid())
            preflight(manifest)
            if args.prepare_only:
                state["status"] = "prepared"
                save(state)
                return 0
            if state.get("status") in ("completed", "validation_no_candidate", "needs_attention"):
                return 0
            validation = jobs_for("validation")
            if EXPOSURE_SMOKE_STEPS and not exposure_smoke(manifest, state):
                return 4
            state["status"] = "validation_running"
            save(state)
            if not run_jobs(validation, manifest, state):
                return 3
            state["status"] = "validation_evaluating"
            save(state)
            report = summarize(validation, state, manifest, "validation")
            if stopped():
                state["status"] = "stopped"
                save(state)
                return 0
            if any(row["evaluation"]["status"] != "complete" for row in report["rows"]):
                state.update(status="needs_attention", last_error="official validation evaluation incomplete; test not opened")
                save(state)
                return 3
            decision = select_validation(report, manifest)
            old_decision = read_json(RUN / "selection.json")
            if old_decision and old_decision != decision:
                raise ValueError("frozen selection changed")
            atomic_json(RUN / "selection.json", decision)
            event("validation selection frozen", decision=decision)
            if args.validation_only or not decision["selected_capabilities"]:
                state["status"] = "validation_complete" if args.validation_only else "validation_no_candidate"
                save(state)
                return 0
            state["status"] = "test_running"
            save(state)
            test_jobs = jobs_for("test", decision["selected_capabilities"])
            if not run_jobs(test_jobs, manifest, state):
                return 3
            state["status"] = "test_evaluating"
            save(state)
            report = summarize(test_jobs, state, manifest, "test")
            state["status"] = "completed" if all(row["evaluation"]["status"] == "complete" for row in report["rows"]) else "needs_attention"
            save(state)
            return 0
        except Exception as exc:
            state.update(status="needs_attention", last_error=f"{type(exc).__name__}: {str(exc)[:500]}")
            save(state)
            event("pipeline requires attention", error=state["last_error"])
            return 3
        finally:
            heartbeat(state, [])


if __name__ == "__main__":
    raise SystemExit(main())
