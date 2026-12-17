#!/usr/bin/env python3
"""Replay generated CEPD suites across every frozen training checkout."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import subprocess
import time
from pathlib import Path
from typing import Any

from datasets import load_dataset


ROOT = Path(__file__).resolve().parents[1]


def training_splits() -> dict[str, list[str]]:
    django = json.loads((ROOT / "data/verified_gpt55/class_r1_summary.json").read_text())
    printer = json.loads((ROOT / "data/verified_gpt55/class_sympy_printer_summary.json").read_text())
    evalf = json.loads((ROOT / "data/verified_gpt55/class_sympy_evalf_summary.json").read_text())
    return {
        "django_url": django["classes"]["django_url"]["train"],
        "django_orm": django["classes"]["django_orm"]["train"],
        "sympy_printer": printer["train"],
        "sympy_evalf": evalf["train"],
    }


def replay(script: str, image: str, capability: str, suite_id: str, task_id: str, timeout: int) -> dict[str, Any]:
    command = [
        "docker", "run", "--rm", "-i", image,
        "bash", "-lc", f"cd /testbed && timeout {timeout} python -",
    ]
    started = time.monotonic()
    try:
        result = subprocess.run(command, input=script, text=True, capture_output=True, timeout=timeout + 30, check=False)
        elapsed = time.monotonic() - started
        output = result.stdout.strip()
        json_valid = False
        contract_valid = False
        try:
            parsed = json.loads(output)
            json_valid = isinstance(parsed, dict)
            observations = parsed.get("observations") if isinstance(parsed, dict) else None
            contract_valid = isinstance(observations, list) and all(
                isinstance(row, dict)
                and set(row).issubset({"probe", "status", "error_type", "shape", "enum", "length"})
                for row in observations
            )
        except json.JSONDecodeError:
            pass
        return {
            "capability": capability,
            "suite_id": suite_id,
            "task_id": task_id,
            "image": image,
            "returncode": result.returncode,
            "runtime_s": round(elapsed, 3),
            "stdout_bytes": len(result.stdout.encode("utf-8")),
            "stderr_bytes": len(result.stderr.encode("utf-8")),
            "json_valid": json_valid,
            "contract_valid": contract_valid,
            "stdout": result.stdout[:2000],
            "stderr": result.stderr[:2000],
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "capability": capability, "suite_id": suite_id, "task_id": task_id, "image": image,
            "returncode": 124, "runtime_s": round(time.monotonic() - started, 3),
            "stdout_bytes": 0, "stderr_bytes": 0, "json_valid": False, "contract_valid": False,
            "stdout": "", "stderr": f"TimeoutExpired: {exc}",
        }


def local_image(image: str) -> str | None:
    candidates = [image, f"docker.1ms.run/{image}"]
    for candidate in candidates:
        result = subprocess.run(["docker", "image", "inspect", candidate], capture_output=True, check=False)
        if result.returncode == 0:
            return candidate
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="deepseek-v4-pro")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--local-only", action="store_true")
    args = parser.parse_args()
    generated = ROOT / "data/cepd/generalized" / args.model
    output = ROOT / "data/cepd/replay" / args.model
    output.mkdir(parents=True, exist_ok=True)
    dataset = load_dataset("SWE-bench/SWE-bench_Verified", split="test")
    catalog = {row["instance_id"]: row for row in dataset}
    jobs = []
    for capability, task_ids in training_splits().items():
        artifact = json.loads((generated / f"{capability}.json").read_text(encoding="utf-8"))
        for suite in artifact["result"]["micro_suites"]:
            for task_id in task_ids:
                image = catalog[task_id]["image"]
                if args.local_only:
                    image = local_image(image)
                    if image is None:
                        continue
                jobs.append((suite["script"], image, capability, suite["suite_id"], task_id, args.timeout))
    rows = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = [executor.submit(replay, *job) for job in jobs]
        for future in as_completed(futures):
            row = future.result()
            rows.append(row)
            print(row["capability"], row["suite_id"], row["task_id"], row["returncode"], row["contract_valid"], flush=True)
    rows.sort(key=lambda row: (row["capability"], row["suite_id"], row["task_id"]))
    (output / "rows.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    summary: dict[str, Any] = {"schema": "cepd-replay-v1", "model": args.model, "suites": {}}
    for row in rows:
        key = f"{row['capability']}::{row['suite_id']}"
        bucket = summary["suites"].setdefault(key, {"runs": 0, "returncode_zero": 0, "json_valid": 0, "contract_valid": 0, "max_runtime_s": 0.0, "max_stdout_bytes": 0, "failed_tasks": []})
        bucket["runs"] += 1
        bucket["returncode_zero"] += row["returncode"] == 0
        bucket["json_valid"] += row["json_valid"]
        bucket["contract_valid"] += row["contract_valid"]
        bucket["max_runtime_s"] = max(bucket["max_runtime_s"], row["runtime_s"])
        bucket["max_stdout_bytes"] = max(bucket["max_stdout_bytes"], row["stdout_bytes"])
        if row["returncode"] != 0 or not row["contract_valid"]:
            bucket["failed_tasks"].append(row["task_id"])
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
