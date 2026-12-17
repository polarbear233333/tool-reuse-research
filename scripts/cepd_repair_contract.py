#!/usr/bin/env python3
"""Repair generated CEPD suites using only frozen contract-gate feedback."""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/cepd/generalized/deepseek-v4-pro"
OUTPUT = ROOT / "data/cepd/generalized/deepseek-v4-pro-repaired"
CAPABILITIES = ("django_url", "django_orm", "sympy_printer", "sympy_evalf")
SYSTEM = """You are repairing CEPD executable probe suites after a frozen contract gate.
Do not add APIs, probes, task evidence, or capabilities. Do not read validation/test evidence.
You may only regroup existing atomic probes and rewrite scripts/listings.

Hard requirements:
- Every micro suite contains 2-6 existing probe_ids and one uncertainty_family.
- Print exactly one JSON object: {skill, version, summary, observations}.
- observations is a list. Each row may only contain probe, status, error_type, shape, enum, length.
- status is only ok or error. Never pass/fail/accepted/expected/correct.
- No comparisons against ticket expected behavior. Calling succeeds => ok; exception => error.
- Never emit full SQL, full rendered strings, reprs, paths, traceback, booleans about correctness,
  or raw result values. Convert observations to bounded enums, lengths, type names, and coarse shapes.
- Each probe catches its own exceptions. Total output <=250 tokens and runtime <=10 seconds.
- Return one valid JSON object and no markdown with keys capability, atomic_probes,
  rejected_fragments, micro_suites, risks."""


def request(payload: dict) -> tuple[dict, dict, float]:
    body = json.dumps({
        "model": "deepseek-v4-pro", "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
    }).encode()
    req = urllib.request.Request("http://127.0.0.1:4152/v1/chat/completions", data=body, headers={"Authorization": "Bearer sk-local", "Content-Type": "application/json"})
    started = time.monotonic()
    with urllib.request.urlopen(req, timeout=600) as response:
        envelope = json.load(response)
    return json.loads(envelope["choices"][0]["message"]["content"]), envelope.get("usage", {}), time.monotonic() - started


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for capability in CAPABILITIES:
        source = json.loads((SOURCE / f"{capability}.json").read_text(encoding="utf-8"))
        result, usage, latency = request({
            "capability": capability,
            "atomic_probes": source["result"]["atomic_probes"],
            "generated_micro_suites": source["result"]["micro_suites"],
            "gate_failures": [
                "some suites contain one probe",
                "top-level output is list or one observation instead of contract object",
                "status uses pass/fail",
                "observations contain correctness booleans or complete values",
            ],
        })
        artifact = {
            "schema": "cepd-generalization-v1-repaired",
            "model": "deepseek-v4-pro",
            "capability": capability,
            "latency_s": round(latency, 3),
            "usage": usage,
            "evidence_summary": source["evidence_summary"],
            "repair_source": str((SOURCE / f"{capability}.json").relative_to(ROOT)),
            "result": result,
        }
        (OUTPUT / f"{capability}.json").write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(capability, usage, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
