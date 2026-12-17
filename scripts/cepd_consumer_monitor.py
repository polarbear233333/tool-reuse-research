#!/usr/bin/env python3
"""Independent bounded CEPD artifact watchdog and live status reporter."""
from __future__ import annotations

import argparse
from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import signal
import time

import cepd_consumer_pipeline as pipeline


FINISHED = {"completed", "validation_no_candidate", "validation_complete", "stopped", "needs_attention"}
HALT = False


def handle_signal(signum, frame):
    global HALT
    HALT = True


def snapshot() -> dict:
    state = pipeline.read_json(pipeline.RUN / "state.json")
    manifest = pipeline.read_json(pipeline.RUN / "manifest.json")
    rows, alerts = [], []
    for key, entry in state.get("jobs", {}).items():
        if not entry.get("attempts"):
            continue
        capability, phase, arm, task = key.split(".")
        attempt = entry["attempts"][-1]
        directory = pipeline.ROOT / attempt["run_dir"]
        trajectory = pipeline.read_json(directory / "trajectory.json")
        resource = pipeline.summarize_run(directory)
        expected = 0 if arm == "empty" else manifest["candidates"][capability]["suite_count"]
        protocol = pipeline.inspect_protocol(pipeline.Job(capability, phase, arm, task), directory, expected, final=entry.get("status") == "outcome")
        if protocol["errors"]:
            alerts.append({"job": key, "reason": "protocol violation", "errors": protocol["errors"]})
        evaluation = entry.get("evaluation", {})
        report = pipeline.read_json(pipeline.ROOT / evaluation.get("report", "__missing_report__")).get(task, {})
        if report.get("infra_failure"):
            alerts.append({"job": key, "reason": "official evaluator reports infrastructure failure", "report": evaluation.get("report")})
        rows.append({"job": key, "status": entry.get("status"), "run_dir": attempt["run_dir"], "attempts": len(entry["attempts"]), "messages": len(trajectory.get("messages", [])), "exit_status": resource["exit_status"], "input_tokens": resource["input_tokens"], "output_tokens": resource["output_tokens"], "cached_input_tokens": resource["cached_input_tokens"], "tool_invocations": resource["tool_invocations"], "listed_tool_counts": protocol["listings"], "probe_calls": protocol["calls"], "evaluation": evaluation})
    heartbeat = pipeline.RUN / "heartbeat.json"
    age = time.time() - heartbeat.stat().st_mtime if heartbeat.exists() else None
    if age is not None and age > 180 and state.get("status") not in FINISHED:
        alerts.append({"reason": "pipeline heartbeat stale", "age_seconds": round(age, 1)})
    return {"time": pipeline.now(), "pid": os.getpid(), "manifest_id": manifest.get("manifest_id"), "pipeline_status": state.get("status"), "pipeline_heartbeat_age_seconds": round(age, 1) if age is not None else None, "counts": dict(Counter(row["status"] for row in rows)), "assigned_input_tokens_so_far": sum(row["input_tokens"] for row in rows), "tool_invocations": sum(row["tool_invocations"] for row in rows), "rows": rows, "alerts": alerts}


def render(report: dict) -> None:
    pipeline.atomic_json(pipeline.RUN / "live_status.json", report)
    lines = ["# CEPD live status", "", f"Updated: {report['time']}", f"Manifest: {report['manifest_id']}", f"Pipeline: {report['pipeline_status']}", f"Watchdog PID: {report['pid']}", "", "| Assignment | State | Calls | Input tokens | Exit |", "|---|---|---:|---:|---|"]
    for row in report["rows"]:
        lines.append(f"| {row['job']} | {row['status']} | {row['tool_invocations']} | {row['input_tokens']} | {row['exit_status']} |")
    if report["alerts"]:
        lines += ["", "## Alerts", "", "```json", json.dumps(report["alerts"], ensure_ascii=False, indent=2), "```"]
    lines += ["", "Submitted is not resolved. LimitsExceeded remains an unsuccessful ITT outcome, not a replay trigger.", "live counters describe latest assignment attempts; final ledger separately accounts for failed infrastructure attempts."]
    path = pipeline.RUN / "live_status.md"
    temporary = path.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    pipeline.RUN.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    with (pipeline.RUN / "monitor.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        (pipeline.RUN / "monitor.pid").write_text(str(os.getpid()) + "\n")
        previous = None
        while not HALT:
            report = snapshot()
            render(report)
            signature = json.dumps({"status": report["pipeline_status"], "counts": report["counts"], "alerts": report["alerts"]}, sort_keys=True)
            if signature != previous:
                print(json.dumps(report, ensure_ascii=False), flush=True)
                previous = signature
            if report["alerts"]:
                with (pipeline.RUN / "monitor_alerts.jsonl").open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps({"time": report["time"], "alerts": report["alerts"]}) + "\n")
                (pipeline.RUN / "STOP").touch()
            if args.once or report["pipeline_status"] in FINISHED:
                return 0
            time.sleep(10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
