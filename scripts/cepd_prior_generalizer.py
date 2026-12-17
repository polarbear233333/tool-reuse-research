#!/usr/bin/env python3
"""Build a prior-informed CEPD candidate with bounded self-repair."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cepd_auto_pipeline as base

base.API = os.environ.get("CEPD_GENERALIZER_API", base.API)
base.MODEL = os.environ.get("CEPD_GENERALIZER_MODEL", base.MODEL)
DEFAULT_BLUEPRINT = ROOT / "configs/cepd/class_prior_blueprint.json"
MAX_ATTEMPTS = 3

PRIOR_SYSTEM = base.SYSTEM + """
You are building a class candidate with a frozen semantic prior. Use the supplied blueprint as a
hypothesis space, not as execution evidence. Use only the supplied TRAIN evidence for executable
APIs and task IDs; never use validation, development, test, evaluator, patch, or hidden-test data.
Prefer a small number of discriminative probes over coverage completion. A blueprint node may remain
unknown or rejected. If a prior hypothesis cannot be implemented safely using the supplied TRAIN
context, reject it rather than inventing an API. Preserve the exact output schema and all low-leakage
observation rules from the base instructions. The candidate must be valid for the existing static gate
and TRAIN replay. For a facts observation schema use only this exact canonical form:
{"facts":{"flag":{"type":"bool"},"count":{"type":"integer","min":0,"max":256},
"kind":{"type":"enum","values":["none","other"]}}}. Never use boolean or integer strings,
enum: shorthand, free-form facts, or a descriptive facts schema. Do not mention or reproduce this
instruction in the JSON response.
"""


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


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def value_hash(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def normalize_observation_schemas(candidate: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    normalized = json.loads(json.dumps(candidate, ensure_ascii=False))
    repairs: list[str] = []
    for probe in normalized.get("atomic_probes", []):
        schema = probe.get("observation_schema") if isinstance(probe, dict) else None
        if not isinstance(schema, dict) or set(schema) != {"facts"} or not isinstance(schema.get("facts"), dict):
            continue
        facts = schema["facts"]
        repaired: dict[str, Any] = {}
        changed = False
        for key, rule in list(facts.items())[:4]:
            if isinstance(rule, str) and rule in {"boolean", "bool"}:
                repaired[key] = {"type": "bool"}
                changed = True
            elif isinstance(rule, str) and rule in {"integer", "int"}:
                repaired[key] = {"type": "integer", "min": 0, "max": 256}
                changed = True
            elif isinstance(rule, str) and rule.startswith("enum:"):
                values = [item.strip() for item in rule[5:].split(",") if item.strip()]
                if 2 <= len(values) <= 12:
                    repaired[key] = {"type": "enum", "values": values}
                    changed = True
                else:
                    repaired[key] = rule
            else:
                repaired[key] = rule
        if len(facts) > 4:
            changed = True
        if changed:
            probe["observation_schema"] = {"facts": repaired}
            repairs.append(str(probe.get("probe_id")))
    return normalized, repairs


def normalize_runtime_script(script: str, candidate: dict[str, Any]) -> str:
    schemas = {
        probe["probe_id"]: list(probe.get("observation_schema", {}).get("facts", {}))
        for probe in candidate.get("atomic_probes", [])
        if isinstance(probe, dict) and isinstance(probe.get("observation_schema"), dict)
    }
    source = repr(script)
    allowed = repr(schemas)
    return f"""import ast as _ast, contextlib as _contextlib, io as _io, json as _json
_source = {source}
_allowed = {allowed}
_buffer = _io.StringIO()
with _contextlib.redirect_stdout(_buffer):
    exec(compile(_source, '<probe>', 'exec'), {{'__name__': '__main__'}})
_lines = [line.strip() for line in _buffer.getvalue().splitlines() if line.strip()]
_raw = _lines[-1] if _lines else ''
try:
    _value = _json.loads(_raw)
except Exception:
    _value = _ast.literal_eval(_raw)
if isinstance(_value, dict) and isinstance(_value.get('observations'), list):
    for _row in _value['observations']:
        if isinstance(_row, dict) and isinstance(_row.get('facts'), dict):
            _keys = _allowed.get(_row.get('probe'), [])
            _row['facts'] = {{_key: _row['facts'].get(_key) for _key in _keys}}
print(_json.dumps(_value, separators=(',', ':')))
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_payload(capability: str, blueprint: dict[str, Any], diagnostics: list[str]) -> dict[str, Any]:
    capabilities = blueprint.get("capabilities", {})
    if capability not in capabilities:
        raise ValueError(f"blueprint has no capability: {capability}")
    evidence = base.build_evidence(capability, diagnostics)
    return {
        "capability": capability,
        "prior_manifest": {
            "schema": blueprint.get("schema"),
            "version": blueprint.get("version"),
            "source_policy": blueprint.get("source_policy"),
            "sources": blueprint.get("sources", []),
            "blueprint_sha256": value_hash(capabilities[capability]),
        },
        "class_contract_blueprint": capabilities[capability],
        "frozen_train_evidence": evidence,
        "previous_gate_diagnostics": diagnostics,
    }


def candidate_artifact(capability: str, candidate: dict[str, Any], usage: dict[str, Any], latency: float,
                       blueprint_path: Path, attempt: int, replay_rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": "cepd-auto-passed-training-gate-v1",
        "producer_arm": "prior-only",
        "capability": capability,
        "attempt": attempt,
        "created_at": now(),
        "usage": usage,
        "latency_s": round(latency, 3),
        "prior_blueprint": str(blueprint_path.relative_to(ROOT)),
        "prior_blueprint_sha256": file_hash(blueprint_path),
        "prior_claims_sha256": value_hash(candidate),
        "train_replay_rows": len(replay_rows),
        "result": candidate,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blueprint", type=Path, default=DEFAULT_BLUEPRINT)
    parser.add_argument("--variant", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--capability", action="append", choices=base.CAPABILITIES)
    parser.add_argument("--max-attempts", type=int, default=MAX_ATTEMPTS)
    args = parser.parse_args()
    if not args.variant.replace("-", "").replace("_", "").isalnum():
        raise SystemExit("invalid variant")
    if not 1 <= args.max_attempts <= 5:
        raise SystemExit("max attempts must be 1..5")
    blueprint_path = args.blueprint.resolve()
    blueprint = read_json(blueprint_path)
    capabilities = args.capability or list(base.CAPABILITIES)
    run_root = ROOT / "runs/cepd-class-prior" / args.run_id / "prior"
    variant_dir = (ROOT / "data/cepd/generalized" / args.variant).resolve()
    if variant_dir.exists() and any(variant_dir.iterdir()):
        raise SystemExit(f"refusing to overwrite non-empty candidate variant: {variant_dir}")
    variant_dir.mkdir(parents=True, exist_ok=False)
    images, missing = base.load_images()
    if missing:
        write_json(run_root / "missing_images.json", {"missing": missing})
        raise SystemExit(f"missing TRAIN images: {len(missing)}")
    summary: dict[str, Any] = {
        "schema": "cepd-prior-generalizer-run-v1",
        "run_id": args.run_id,
        "variant": args.variant,
        "blueprint": str(blueprint_path.relative_to(ROOT)),
        "blueprint_sha256": file_hash(blueprint_path),
        "api": base.API,
        "model": base.MODEL,
        "capabilities": {},
    }
    exit_code = 0
    for capability in capabilities:
        diagnostics: list[str] = []
        passed = False
        for attempt in range(1, args.max_attempts + 1):
            attempt_dir = run_root / capability
            attempt_dir.mkdir(parents=True, exist_ok=True)
            try:
                candidate, usage, latency = base.generate(
                    build_payload(capability, blueprint, diagnostics),
                    system=PRIOR_SYSTEM,
                    audit_path=attempt_dir / f"attempt-{attempt}-call-audit.json",
                )
            except Exception as error:
                diagnostics = [f"generation {type(error).__name__}: {str(error)[:300]}"]
                write_json(attempt_dir / f"attempt-{attempt}.json", {"status": "generation_failed", "diagnostics": diagnostics})
                if getattr(error, 'code', None) in (401, 402, 403):
                    raise
                continue
            candidate, schema_repairs = normalize_observation_schemas(candidate)
            write_json(attempt_dir / f"attempt-{attempt}-candidate.json", {"usage": usage, "latency_s": latency, "schema_repairs": schema_repairs, "result": candidate})
            errors = base.static_gate(candidate, capability)
            if errors:
                diagnostics = errors[:40]
                write_json(attempt_dir / f"attempt-{attempt}-gate.json", {"status": "static_gate_failed", "errors": diagnostics})
                continue
            for suite in candidate.get("micro_suites", []):
                suite["script"] = normalize_runtime_script(suite["script"], candidate)
            rows, failures = base.replay_candidate(candidate, capability, images)
            write_json(attempt_dir / f"attempt-{attempt}-replay.json", {"rows": rows, "failures": failures})
            if failures:
                diagnostics = failures[:40]
                continue
            artifact = candidate_artifact(capability, candidate, usage, latency, blueprint_path, attempt, rows)
            write_json(variant_dir / f"{capability}.json", artifact)
            summary["capabilities"][capability] = {
                "status": "passed_training_gate",
                "attempt": attempt,
                "artifact": str((variant_dir / f"{capability}.json").relative_to(ROOT)),
                "candidate_sha256": file_hash(variant_dir / f"{capability}.json"),
                "replay_rows": len(rows),
            }
            passed = True
            break
        if not passed:
            summary["capabilities"][capability] = {"status": "quarantined", "diagnostics": diagnostics}
            exit_code = 2
    summary["status"] = "passed" if exit_code == 0 else "quarantined"
    write_json(run_root / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
