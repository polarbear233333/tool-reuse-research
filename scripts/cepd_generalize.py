#!/usr/bin/env python3
"""Run auditable CEPD generalization from frozen producer evidence packs."""

from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAPABILITIES = ("django_url", "django_orm", "sympy_printer", "sympy_evalf")
SYSTEM = """You are implementing Contract-Guided Executable Probe Distillation (CEPD).
You receive only frozen training evidence. Never infer validation/test tasks or gold patches.
The unit is a behavioral probe: one uncertainty, one public/internal API path, an input partition,
and a bounded observation. Remove ticket-specific oracles. Do not preserve exact expected values.

Origins are strict:
A = an API/call actually present in a producer script.
B = directly required by a supplied training issue whose producer script is missing or failed.
Do not add documentation neighbors or free hypotheses.

Return one valid JSON object and no markdown. It must contain:
capability, atomic_probes, rejected_fragments, micro_suites, and risks.
Each atomic probe contains probe_id, uncertainty, api, input_partition, observation_schema,
origin (A or B), evidence_task_ids, evidence_quote, estimated_runtime_ms,
estimated_output_tokens, keep_reason, and rejection_condition.
Each micro suite contains suite_id, uncertainty_family, probes (2-6 probe_ids), rationale,
listing, output_budget_tokens, runtime_budget_ms, and script.

Code constraints: each script is standalone Python, runs in the checked-out target repository,
uses only project/runtime dependencies, performs no network or persistent writes, catches each
probe exception independently, and prints exactly one compact JSON object. Observations may only
contain probe, status, error_type, and bounded shape/enum/length fields. Never print full SQL,
tracebacks, paths, object reprs, or ticket expected strings. Keep each suite under 250 output tokens
and 10 seconds. Prefer multiple mechanism-tight suites over one class-wide monolith."""


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def request_json(base_url: str, model: str, payload: dict[str, Any], timeout: int) -> tuple[dict[str, Any], dict[str, Any], float]:
    body = json.dumps({
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    }).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=body,
        headers={"Authorization": "Bearer sk-local", "Content-Type": "application/json"},
    )
    started = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as response:
        envelope = json.load(response)
    latency = time.monotonic() - started
    content = envelope["choices"][0]["message"]["content"]
    return json.loads(content), envelope.get("usage", {}), latency


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("capabilities", nargs="*", default=list(DEFAULT_CAPABILITIES))
    parser.add_argument("--model", default="deepseek-v4-pro")
    parser.add_argument("--base-url", default="http://127.0.0.1:4152/v1")
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    evidence_root = ROOT / "data" / "cepd" / "production" / "weak"
    evidence_summary = json.loads((evidence_root / "summary.json").read_text(encoding="utf-8"))
    output_root = ROOT / "data" / "cepd" / "generalized" / args.model
    output_root.mkdir(parents=True, exist_ok=True)

    for capability in args.capabilities:
        output = output_root / f"{capability}.json"
        if output.exists() and not args.force:
            print(f"skip existing {output}", flush=True)
            continue
        scripts = load_jsonl(evidence_root / f"{capability}.jsonl")
        metadata = evidence_summary["capabilities"][capability]
        payload = {
            "capability": capability,
            "producer_scripts": scripts,
            "task_implied_evidence": metadata["task_implied_evidence"],
            "budgets": {"probes_per_suite": [2, 6], "output_tokens": 250, "runtime_ms": 10000},
        }
        print(f"generalizing {capability}: A={len(scripts)} B_tasks={len(metadata['task_implied_evidence'])}", flush=True)
        result, usage, latency = request_json(args.base_url, args.model, payload, args.timeout)
        artifact = {
            "schema": "cepd-generalization-v1",
            "model": args.model,
            "capability": capability,
            "latency_s": round(latency, 3),
            "usage": usage,
            "evidence_summary": {
                "producer_scripts": len(scripts),
                "task_implied_tasks": len(metadata["task_implied_evidence"]),
            },
            "result": result,
        }
        output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {output} usage={usage}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
