#!/usr/bin/env python3
"""Resumable CEPD experiment daemon.

Runs fixed experiment stages with tmux-friendly logging, a process lock,
existing-run skipping, bounded retries, and periodic health snapshots.
Secrets are loaded by the project CLI from .env and are never printed.
"""
from __future__ import annotations

import fcntl
import json
import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
LOG_DIR = RUNS / "cepd-daemon"
LOCK_PATH = RUNS / "cepd-daemon.lock"
STOP = False

@dataclass(frozen=True)
class Stage:
    name: str
    instances: str
    prefix: str
    tools: str | None
    workers: int = 10
    model: str = "deepseek-flash"
    api_base: str = "http://127.0.0.1:4152/v1"
    config: str = "configs/mini_swe_agent/swebench_tool_reuse.yaml"
    step_limit: int = 50

# The first stage is the current 4-task development comparison. Existing run
# directories are preserved; only missing run IDs are created.
STAGES = [
    Stage("microdev-empty", "experiments/cepd_dsflash_microdev4.txt", "cepd-dsflash-microdev-empty-r1", None),
    Stage("microdev-monolith", "experiments/cepd_dsflash_microdev4.txt", "cepd-dsflash-microdev-monolith-r1", "data/cepd/pilot/microdev_monolith_exposures.jsonl"),
    Stage("microdev-micro", "experiments/cepd_dsflash_microdev4.txt", "cepd-dsflash-microdev-micro-r1", "data/cepd/pilot/microdev_pro_exposures.jsonl"),
    # Failed runs are retried under fresh prefixes, so --skip-existing does
    # not turn a transient Docker/API failure into a permanent omission.
    Stage("retry-empty-sympy", "experiments/cepd_dsflash_retry_empty.txt", "cepd-dsflash-microdev-empty-retry-r2", None),
    Stage("retry-monolith-sympy", "experiments/cepd_dsflash_retry_monolith.txt", "cepd-dsflash-microdev-monolith-retry-r2", "data/cepd/pilot/microdev_monolith_exposures.jsonl"),
    Stage("retry-micro-sympy", "experiments/cepd_dsflash_retry_micro.txt", "cepd-dsflash-microdev-micro-retry-r2", "data/cepd/pilot/microdev_pro_exposures.jsonl"),
]


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(message: str) -> None:
    print(f"[{now()}] {message}", flush=True)


def handle_signal(signum: int, _frame: object) -> None:
    global STOP
    STOP = True
    log(f"received signal {signum}; will stop after current stage")


def run_dir_completed(path: Path) -> bool:
    run_json = path / "run.json"
    if not run_json.exists():
        return False
    try:
        data = json.loads(run_json.read_text())
    except (OSError, json.JSONDecodeError):
        return False
    status = str(data.get("status", "")).lower()
    if status in {"completed", "success", "failed", "error"}:
        return True
    # A trajectory plus a terminal run.json is also considered finished by
    # the batch harness; do not relaunch it merely because the agent failed.
    return data.get("finished_at") is not None or data.get("ended_at") is not None


def completed_for_prefix(prefix: str) -> int:
    return sum(1 for path in RUNS.glob(prefix + "-*-") if run_dir_completed(path))


def health_snapshot() -> None:
    snapshot = {
        "time": now(),
        "daemon_pid": os.getpid(),
        "stages": {},
    }
    for stage in STAGES:
        batch = RUNS / f"{stage.prefix}-batch.json"
        info: dict[str, object] = {"batch_exists": batch.exists()}
        if batch.exists():
            try:
                data = json.loads(batch.read_text())
                info["counts"] = data.get("counts", {})
                info["updated_at"] = data.get("updated_at")
            except (OSError, json.JSONDecodeError):
                info["batch_parse_error"] = True
        snapshot["stages"][stage.name] = info
    (LOG_DIR / "health.json").write_text(json.dumps(snapshot, indent=2) + "\n")


def command_for(stage: Stage) -> list[str]:
    command = [
        str(ROOT / ".venv/bin/tool-reuse"), "run-swebench-batch",
        "--instances-file", stage.instances,
        "--subset", "verified", "--split", "test",
        "--runs-dir", "runs", "--run-id-prefix", stage.prefix,
        "--model", stage.model, "--api-base", stage.api_base,
        "--api-key", "dummy",
        "--config", stage.config,
        "--run-workers", str(stage.workers), "--prepull-workers", "4",
        "--step-limit", str(stage.step_limit),
        "--no-prepull", "--skip-existing", "--continue-on-error",
    ]
    if stage.tools:
        command += ["--reusable-tools", stage.tools]
    return command


def run_stage(stage: Stage) -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stage_log = LOG_DIR / f"{stage.name}.log"
    log(f"starting {stage.name}: workers={stage.workers}, prefix={stage.prefix}")
    with stage_log.open("a", encoding="utf-8") as stream:
        stream.write(f"\n[{now()}] START {' '.join(command_for(stage))}\n")
        stream.flush()
        result = subprocess.run(
            command_for(stage), cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONUNBUFFERED": "1"}, check=False,
        )
        stream.write(f"[{now()}] EXIT {result.returncode}\n")
        stream.flush()
    log(f"finished {stage.name}: exit={result.returncode}")
    return result.returncode


def main() -> int:
    RUNS.mkdir(exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    lock_stream = LOCK_PATH.open("w", encoding="utf-8")
    try:
        fcntl.flock(lock_stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another cepd daemon already holds the lock", file=sys.stderr)
        return 2
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    log(f"daemon started pid={os.getpid()} root={ROOT}")
    max_retries = 3
    for stage in STAGES:
        if STOP:
            break
        attempt = 0
        while attempt < max_retries and not STOP:
            attempt += 1
            code = run_stage(stage)
            health_snapshot()
            if code == 0:
                break
            wait = min(300, 30 * attempt)
            log(f"{stage.name} failed; retry {attempt}/{max_retries} in {wait}s")
            time.sleep(wait)
        if code != 0 and not STOP:
            log(f"{stage.name} exhausted retries; continuing to next stage")
    health_snapshot()
    log("daemon finished configured stages")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())