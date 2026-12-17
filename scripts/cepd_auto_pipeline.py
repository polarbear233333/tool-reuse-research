#!/usr/bin/env python3
"""Resumable CEPD candidate repair and training-replay pipeline."""
from __future__ import annotations

import ast
import fcntl
import hashlib
import json
import os
import re
import subprocess
import threading
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/cepd-auto"
STATE_PATH = RUN / "state.json"
EVENTS_PATH = RUN / "events.jsonl"
HEARTBEAT_PATH = RUN / "heartbeat.json"
LOCK_PATH = ROOT / "runs/cepd-auto.lock"
PRODUCTION = ROOT / "data/cepd/production/weak"
OUTPUT = ROOT / "data/cepd/generalized/deepseek-v4-pro-auto"
REPLAY = ROOT / "data/cepd/replay/deepseek-v4-pro-auto"
API = "http://127.0.0.1:4152/v1/chat/completions"
MODEL = "deepseek-v4-pro"
CAPABILITIES = ("django_orm", "sympy_printer")
TRAIN_IDS = {
    "django_orm": ["django__django-10554", "django__django-11603", "django__django-10880", "django__django-11490", "django__django-11299", "django__django-11265", "django__django-11734", "django__django-13569"],
    "django_url": ["django__django-10097", "django__django-11333", "django__django-11099", "django__django-11477", "django__django-11728", "django__django-13212", "django__django-14155", "django__django-14349"],
    "sympy_printer": ["sympy__sympy-13798", "sympy__sympy-14248", "sympy__sympy-14531", "sympy__sympy-15345"],
    "sympy_evalf": ["sympy__sympy-12096", "sympy__sympy-13372", "sympy__sympy-14976", "sympy__sympy-13615"],
}
OBS_KEYS = {"probe", "status", "error_type", "shape", "enum", "length"}
OBS_SCHEMA = {"probe": "string", "status": "enum[ok,error]", "error_type": "string|null", "shape": "enum[none,scalar,sequence,mapping,record]", "enum": "enum[none,empty,nonempty,exception,other]", "length": "integer[0,256]"}
FACT_KEY = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}\Z")
FACT_VALUE = re.compile(r"[A-Za-z0-9_.:-]{1,32}\Z")
FACT_VERDICT = re.compile(r"(?:^|[_:.-])(?:pass|fail|correct|incorrect|expected|unexpected|accepted|rejected)(?:$|[_:.-])", re.IGNORECASE)
MAX_ATTEMPTS = 3
STOP = threading.Event()
SYSTEM = """Distill executable diagnostic probes from supplied frozen TRAIN evidence only. Never use validation/test.
Do not add unsupported APIs or task IDs. A probe measures current behavior, NOT correctness. Never assert, compare an
observed result to an expected/ticket value, or emit pass/fail/accepted/correct/expected verdicts. status=ok means
only that execution did not raise. Never emit raw values, SQL, rendered strings, ticket constants, reprs, paths, or
tracebacks. No network, persistent writes, or subprocesses. Catch each probe exception independently.
Return exactly one JSON object with capability, atomic_probes, rejected_fragments, micro_suites, risks. Atomic probes
need probe_id, uncertainty, api, input_partition, observation_schema, origin A/B, evidence_task_ids, evidence_quote,
estimated_runtime_ms, estimated_output_tokens, keep_reason, rejection_condition. Suites need suite_id,
uncertainty_family, probes (2-6 IDs), rationale, listing, output_budget_tokens, runtime_budget_ms, script.
Each script prints exactly one compact JSON object with ONLY top-level key observations. Every observation has EXACTLY
the six base fields probe/status/error_type/shape/enum/length, plus optional facts only when declared by that probe's
observation_schema. Facts may contain only declared short categorical enums, booleans, or bounded integers.
Never emit raw values, paths, hashes, SQL fragments, rendered text, or correctness verdicts.
Allowed base values: status exactly ok/error, error_type=null or short exception class, shape one of none/scalar/sequence/mapping/record, enum one of none/empty/nonempty/exception/other, length integer 0..256.
Probe IDs equal suite IDs exactly once. Every suite MUST contain 2-6 probe IDs; group related probes instead of one-probe suites.
No other stdout. Output <=1200 UTF-8 bytes and runtime <=10 sec. Reject unsupported/oracle-bearing probes; never
disguise them. Follow prior gate feedback without weakening any requirement."""


def observation_facts_schema(schema: object) -> dict[str, dict] | None:
    if not isinstance(schema, dict) or set(schema) != {"facts"}:
        return None
    facts = schema["facts"]
    if not isinstance(facts, dict) or not 1 <= len(facts) <= 4:
        return None
    for key, rule in facts.items():
        if not isinstance(key, str) or not FACT_KEY.fullmatch(key) or not isinstance(rule, dict):
            return None
        kind = rule.get("type")
        if kind == "enum":
            values = rule.get("values")
            if set(rule) != {"type", "values"} or not isinstance(values, list) or not 2 <= len(values) <= 12:
                return None
            if not all(isinstance(value, str) and FACT_VALUE.fullmatch(value) and not FACT_VERDICT.search(value) for value in values):
                return None
            if len(values) != len(set(values)):
                return None
        elif kind == "bool":
            if set(rule) != {"type"}:
                return None
        elif kind == "integer":
            if set(rule) != {"type", "min", "max"} or type(rule.get("min")) is not int or type(rule.get("max")) is not int or not -256 <= rule["min"] < rule["max"] <= 256:
                return None
        else:
            return None
    return facts


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(message: str, **fields: object) -> None:
    RUN.mkdir(parents=True, exist_ok=True)
    row = {"time": now(), "message": message, **fields}
    with EVENTS_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"[{row['time']}] {message} {json.dumps(fields, ensure_ascii=False)}", flush=True)


def read_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"schema": "cepd-auto-v1", "capabilities": {}}


def save_state(state: dict) -> None:
    state["updated_at"] = now()
    temp = STATE_PATH.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(STATE_PATH)


def heartbeat() -> None:
    while not STOP.wait(30):
        HEARTBEAT_PATH.write_text(json.dumps({"time": now(), "pid": os.getpid(), "status": read_state().get("status")}, indent=2) + "\n", encoding="utf-8")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_evidence(capability: str, diagnostics: list[str]) -> dict:
    summary = json.loads((PRODUCTION / "summary.json").read_text(encoding="utf-8"))["capabilities"][capability]
    producer_rows = read_jsonl(PRODUCTION / f"{capability}.jsonl")
    producer_ids = {row.get("task_id") for row in producer_rows}
    train_ids = TRAIN_IDS[capability]
    return {
        "capability": capability,
        "allowed_train_task_ids": train_ids,
        "producer_scripts_A": [row for row in producer_rows if row.get("task_id") in train_ids],
        "task_implied_evidence_B": [row for row in summary.get("task_implied_evidence", []) if row.get("task_id") in train_ids and row.get("task_id") not in producer_ids],
        "previous_gate_diagnostics": diagnostics,
    }


def generate(payload: dict, *, system: str | None = None, audit_path: Path | None = None) -> tuple[dict, dict, float]:
    body = json.dumps({"model": MODEL, "temperature": 0, "response_format": {"type": "json_object"}, "messages": [
        {"role": "system", "content": SYSTEM if system is None else system},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]}).encode("utf-8")
    request = urllib.request.Request(API, data=body, headers={"Authorization": "Bearer sk-local", "Content-Type": "application/json"})
    started = time.monotonic()
    envelope = {}
    audit = {"model": MODEL, "request_sha256": hashlib.sha256(body).hexdigest(), "status": "request_started"}
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            envelope = json.load(response)
        audit["status"] = "response_received"
    except Exception as error:
        audit.update(status="request_failed", error_type=type(error).__name__)
        raise
    finally:
        if audit_path is not None:
            response_body = json.dumps(envelope, ensure_ascii=False, sort_keys=True).encode("utf-8")
            audit.update(usage=envelope.get("usage", {}), latency_s=time.monotonic() - started,
                         response_sha256=hashlib.sha256(response_body).hexdigest())
            audit_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    return json.loads(envelope["choices"][0]["message"]["content"]), envelope.get("usage", {}), time.monotonic() - started


def static_gate(candidate: dict, capability: str, *, allowed_evidence: dict[str, set[str]] | None = None) -> list[str]:
    errors: list[str] = []
    if set(candidate) != {"capability", "atomic_probes", "rejected_fragments", "micro_suites", "risks"}:
        return ["wrong top-level generalizer schema"]
    if candidate.get("capability") != capability:
        errors.append("capability mismatch")
    probes, suites = candidate.get("atomic_probes"), candidate.get("micro_suites")
    if not isinstance(probes, list) or not isinstance(suites, list):
        return errors + ["atomic_probes and micro_suites must be lists"]
    probe_ids = [item.get("probe_id") for item in probes if isinstance(item, dict)]
    if len(probe_ids) != len(set(probe_ids)):
        errors.append("atomic probe ids missing or duplicated")
    allowed_by_origin = allowed_evidence if allowed_evidence is not None else {"A": set(TRAIN_IDS[capability]), "B": set(TRAIN_IDS[capability])}
    for probe in probes:
        if not isinstance(probe, dict):
            errors.append("atomic probe is not an object")
            continue
        origin = probe.get("origin")
        if origin not in allowed_by_origin:
            errors.append(f"{probe.get('probe_id')}: origin is not allowed")
        evidence = probe.get("evidence_task_ids")
        if not isinstance(evidence, list) or not evidence or not all(isinstance(task, str) for task in evidence) or not set(evidence) <= allowed_by_origin.get(origin, set()):
            errors.append(f"{probe.get('probe_id')}: evidence outside allowed origin scope")
        schema = probe.get("observation_schema")
        if isinstance(schema, dict):
            if observation_facts_schema(schema) is None:
                errors.append(f"{probe.get('probe_id')}: invalid bounded facts schema")
        elif not isinstance(schema, str):
            errors.append(f"{probe.get('probe_id')}: observation schema must be descriptive")
        schema_words = set(re.findall(r"[a-z]+", str(schema).lower()))
        if schema_words & {"pass", "fail", "accepted", "expected", "correct", "incorrect", "rejected"}:
            errors.append(f"{probe.get('probe_id')}: observation schema contains oracle wording")
    if not suites:
        errors.append("no micro suites")
    seen: set[str] = set()
    for suite in suites:
        if not isinstance(suite, dict):
            errors.append("suite is not an object")
            continue
        suite_id, refs = suite.get("suite_id", ""), suite.get("probes")
        if not suite_id or suite_id in seen:
            errors.append("suite id missing or duplicated")
        seen.add(suite_id)
        if not isinstance(refs, list) or not 1 <= len(refs) <= 6 or len(refs) != len(set(refs)):
            errors.append(f"{suite_id}: suite must have 1-6 unique probes")
        elif not set(refs) <= set(probe_ids):
            errors.append(f"{suite_id}: references unknown probes")
        try:
            tree = ast.parse(suite.get("script", ""))
        except (SyntaxError, TypeError):
            errors.append(f"{suite_id}: script is not valid Python")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                errors.append(f"{suite_id}: assert is forbidden")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"open", "exec", "eval", "compile", "__import__"}:
                errors.append(f"{suite_id}: dynamic execution or file access is forbidden")
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.lower() in {"pass", "fail", "accepted", "rejected", "correct", "incorrect", "expected", "unexpected"}:
                errors.append(f"{suite_id}: answer verdict literal is forbidden")
    return sorted(set(errors))


def local_image(image: str) -> str | None:
    for candidate in (image, f"docker.1ms.run/{image}", image.removeprefix("docker.1ms.run/")):
        result = subprocess.run(["docker", "image", "inspect", candidate], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if result.returncode == 0:
            return candidate
    return None


def load_images() -> tuple[dict[str, str], list[str]]:
    prior = read_jsonl(ROOT / "data/cepd/replay/deepseek-v4-pro-repaired/rows.jsonl")
    raw = {row["task_id"]: row["image"] for row in prior}
    images = {task: local_image(raw[task]) for group in TRAIN_IDS.values() for task in group if task in raw}
    missing = sorted(task for group in TRAIN_IDS.values() for task in group if not images.get(task))
    return {task: image for task, image in images.items() if image}, missing


def validate_stdout(text: str, declared: list[str], schemas: dict[str, object] | None = None) -> tuple[bool, str]:
    if len(text.encode("utf-8")) > 1200:
        return False, "stdout exceeds 1200 bytes"
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return False, "stdout is not a single JSON value"
    if not isinstance(data, dict) or set(data) != {"observations"}:
        return False, "top-level output must contain only observations"
    observations = data["observations"]
    if not isinstance(observations, list) or len(observations) != len(declared):
        return False, "observation count differs from declared probes"
    observed_ids = []
    for row in observations:
        if not isinstance(row, dict) or not isinstance(row.get("probe"), str):
            return False, "observation keys differ from frozen contract"
        facts_schema = observation_facts_schema((schemas or {}).get(row["probe"]))
        expected_keys = OBS_KEYS | ({"facts"} if facts_schema is not None else set())
        if set(row) != expected_keys:
            if facts_schema is not None and "facts" not in row:
                return False, "declared facts are required on every observation, including error branches"
            if facts_schema is None and "facts" in row:
                return False, "facts were emitted without a declared facts schema"
            return False, "observation keys differ from declared probe schema"
        if not isinstance(row["probe"], str) or row["status"] not in {"ok", "error"}:
            return False, "invalid probe/status"
        if row["error_type"] is not None and (not isinstance(row["error_type"], str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.]{0,63}", row["error_type"])):
            return False, "error_type must be string or null"
        if row["shape"] not in {"none", "scalar", "sequence", "mapping", "record"}:
            return False, "shape enum outside contract"
        if row["enum"] not in {"none", "empty", "nonempty", "exception", "other"}:
            return False, "enum outside contract"
        if type(row["length"]) is not int or not 0 <= row["length"] <= 256:
            return False, "length outside [0,256]"
        if facts_schema is not None:
            facts = row["facts"]
            if not isinstance(facts, dict) or set(facts) != set(facts_schema):
                return False, "facts do not match declared schema"
            for key, rule in facts_schema.items():
                value = facts[key]
                if rule["type"] == "enum" and (not isinstance(value, str) or value not in rule["values"]):
                    return False, f"fact {key} outside enum"
                if rule["type"] == "bool" and type(value) is not bool:
                    return False, f"fact {key} must be boolean"
                if rule["type"] == "integer" and (type(value) is not int or not rule["min"] <= value <= rule["max"]):
                    return False, f"fact {key} outside integer range"
        observed_ids.append(row["probe"])
    if Counter(observed_ids) != Counter(declared) or len(set(observed_ids)) != len(observed_ids):
        return False, "observation probe ids do not match suite exactly once"
    return True, "ok"


def normalize_runtime_script(script: str) -> str:
    source = repr(script)
    return f"""import ast as _ast, contextlib as _contextlib, io as _io, json as _json
_source = {source}
_buffer = _io.StringIO()
with _contextlib.redirect_stdout(_buffer):
    exec(compile(_source, '<probe>', 'exec'), {{'__name__': '__main__'}})
_lines = [line.strip() for line in _buffer.getvalue().splitlines() if line.strip()]
_raw = _lines[-1] if _lines else ''
try:
    _value = _json.loads(_raw)
except Exception:
    _value = _ast.literal_eval(_raw)
print(_json.dumps(_value, separators=(',', ':')))
"""


def replay_one(script: str, suite_id: str, declared: list[str], task_id: str, image: str,
               schemas: dict[str, object] | None = None) -> dict:
    started = time.monotonic()
    try:
        result = subprocess.run(["docker", "run", "--rm", "-i", image, "bash", "-lc", "cd /testbed && timeout 10 python -"], input=script, text=True, capture_output=True, timeout=20, check=False)
        valid, reason = validate_stdout(result.stdout.strip(), declared, schemas) if result.returncode == 0 else (False, f"process exit {result.returncode}")
        return {"suite_id": suite_id, "task_id": task_id, "returncode": result.returncode, "runtime_s": round(time.monotonic() - started, 3), "stdout_bytes": len(result.stdout.encode()), "contract_valid": valid, "reason": reason}
    except subprocess.TimeoutExpired:
        return {"suite_id": suite_id, "task_id": task_id, "returncode": 124, "runtime_s": round(time.monotonic() - started, 3), "stdout_bytes": 0, "contract_valid": False, "reason": "replay timeout"}


def replay_candidate(candidate: dict, capability: str, images: dict[str, str]) -> tuple[list[dict], list[str]]:
    schemas = {probe["probe_id"]: probe.get("observation_schema") for probe in candidate["atomic_probes"]}
    jobs = [(suite["script"], suite["suite_id"], suite["probes"], task, images[task], schemas) for suite in candidate["micro_suites"] for task in TRAIN_IDS[capability]]
    rows = []
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = [pool.submit(replay_one, *job) for job in jobs]
        for future in as_completed(futures):
            row = future.result()
            row["capability"] = capability
            rows.append(row)
            if not row["contract_valid"]:
                log("training replay failure", capability=capability, suite=row["suite_id"], task=row["task_id"], reason=row["reason"])
    rows.sort(key=lambda row: (row["suite_id"], row["task_id"]))
    failures = [f"{row['suite_id']} / {row['task_id']}: {row['reason']}" for row in rows if not row["contract_valid"]]
    return rows, failures


def main() -> int:
    RUN.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    REPLAY.mkdir(parents=True, exist_ok=True)
    with LOCK_PATH.open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log("another auto pipeline already owns the lock")
            return 2
        state = read_state()
        state.update(status="running", pid=os.getpid(), started_at=state.get("started_at", now()))
        save_state(state)
        thread = threading.Thread(target=heartbeat, daemon=True)
        thread.start()
        try:
            images, missing = load_images()
            log("preflight complete", local_training_images=len(images), missing_images=missing)
            if missing:
                state.update(status="infra_blocked", missing_training_images=missing)
                save_state(state)
                return 1
            for capability in CAPABILITIES:
                entry = state.setdefault("capabilities", {}).setdefault(capability, {"status": "pending", "attempts": 0, "diagnostics": []})
                if entry.get("status") in {"passed_training_gate", "quarantined"}:
                    log("resume skip terminal capability", capability=capability, status=entry["status"])
                    continue
                while int(entry.get("attempts", 0)) < MAX_ATTEMPTS:
                    attempt = int(entry.get("attempts", 0)) + 1
                    entry.update(status="generating", attempts=attempt)
                    save_state(state)
                    log("generalization started", capability=capability, attempt=attempt)
                    try:
                        candidate, usage, latency = generate(build_evidence(capability, entry.get("diagnostics", [])))
                    except Exception as exc:
                        entry.update(status="retrying", diagnostics=[f"API error {type(exc).__name__}: {str(exc)[:250]}"])
                        save_state(state)
                        log("generation failed; retrying", capability=capability, attempt=attempt, error=entry["diagnostics"][0])
                        time.sleep(10 * attempt)
                        continue
                    artifact = {"schema": "cepd-auto-attempt-v1", "capability": capability, "attempt": attempt, "usage": usage, "latency_s": round(latency, 3), "result": candidate}
                    (OUTPUT / f"{capability}.attempt-{attempt}.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    errors = static_gate(candidate, capability)
                    if errors:
                        entry.update(status="static_gate_failed", diagnostics=errors[:30])
                        save_state(state)
                        log("static gate failed; repair scheduled", capability=capability, attempt=attempt, errors=errors[:8], usage=usage)
                        continue
                    for suite in candidate.get("micro_suites", []):
                        suite["script"] = normalize_runtime_script(suite["script"])
                    entry["status"] = "training_replay"
                    save_state(state)
                    rows, failures = replay_candidate(candidate, capability, images)
                    (REPLAY / f"{capability}.attempt-{attempt}.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
                    if failures:
                        entry.update(status="replay_gate_failed", diagnostics=failures[:30])
                        save_state(state)
                        log("replay gate failed; repair scheduled", capability=capability, attempt=attempt, failures=len(failures), usage=usage)
                        continue
                    destination = OUTPUT / f"{capability}.json"
                    artifact.update(schema="cepd-auto-passed-training-gate-v1", train_replay_rows=len(rows))
                    destination.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                    entry.update(status="passed_training_gate", completed_at=now(), candidate=str(destination.relative_to(ROOT)), train_replay_rows=len(rows), diagnostics=[])
                    save_state(state)
                    log("training gate passed", capability=capability, attempt=attempt, replay_rows=len(rows), usage=usage)
                    break
                if entry.get("status") != "passed_training_gate":
                    entry.update(status="quarantined", completed_at=now())
                    save_state(state)
                    log("capability quarantined after bounded repairs; continuing", capability=capability, attempts=entry.get("attempts"))
            state["status"] = "candidate_gates_complete"
            state["consumer_validation"] = {"status": "not_started", "reason": "Known mismatched validation labels and no corrected frozen capability manifest; avoid invalid split and test leakage."}
            save_state(state)
            log("candidate gates processed", results={key: value["status"] for key, value in state["capabilities"].items()})
            return 0
        except Exception as exc:
            state.update(status="recoverable_error", last_error=f"{type(exc).__name__}: {str(exc)[:400]}")
            save_state(state)
            log("error saved; pipeline can resume", error=state["last_error"])
            return 1
        finally:
            STOP.set()
            HEARTBEAT_PATH.write_text(json.dumps({"time": now(), "pid": os.getpid(), "status": read_state().get("status")}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
