#!/usr/bin/env python3
"""Build a per-run CEPD resource ledger from mini-swe-agent artifacts."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable


def read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def iter_model_responses(messages: Iterable[dict[str, Any]]) -> Iterable[dict[str, Any]]:
    for message in messages:
        extra = message.get("extra")
        if not isinstance(extra, dict):
            continue
        response = extra.get("response")
        if isinstance(response, dict) and isinstance(response.get("usage"), dict):
            yield response


def timestamp(message: dict[str, Any]) -> float | None:
    extra = message.get("extra")
    if not isinstance(extra, dict):
        return None
    value = extra.get("timestamp")
    return float(value) if isinstance(value, (int, float)) else None


def listing_bytes(messages: Iterable[dict[str, Any]]) -> int:
    total = 0
    for message in messages:
        extra = message.get("extra")
        if not isinstance(extra, dict):
            continue
        metadata = extra.get("tool_reuse")
        if not isinstance(metadata, dict) or not metadata.get("listed_reusable_tools"):
            continue
        raw = extra.get("raw_output")
        if isinstance(raw, str):
            total += len(raw.encode("utf-8"))
    return total


def summarize_run(run_dir: Path) -> dict[str, Any]:
    run = read_json(run_dir / "run.json")
    trajectory = read_json(run_dir / "trajectory.json")
    messages = trajectory.get("messages") if isinstance(trajectory.get("messages"), list) else []
    responses = list(iter_model_responses(messages))
    invocations = read_jsonl(run_dir / "tool_invocations.jsonl")
    prompt_tokens = completion_tokens = cached_tokens = 0
    for response in responses:
        usage = response.get("usage", {})
        prompt_tokens += int(usage.get("prompt_tokens") or 0)
        completion_tokens += int(usage.get("completion_tokens") or 0)
        details = usage.get("prompt_tokens_details")
        cached_tokens += int(details.get("cached_tokens") or 0) if isinstance(details, dict) else int(usage.get("prompt_cache_hit_tokens") or 0)
    times = [item for item in (timestamp(message) for message in messages) if item is not None]
    info = trajectory.get("info") if isinstance(trajectory.get("info"), dict) else {}
    model_stats = info.get("model_stats") if isinstance(info.get("model_stats"), dict) else {}
    return {
        "run_id": str(run.get("run_id") or run_dir.name),
        "instance": str(run.get("instance") or run_dir.name),
        "status": str(run.get("status") or ("trajectory_only" if trajectory else "missing")),
        "exit_status": str(run.get("agent_exit_status") or info.get("exit_status") or ""),
        "submitted": bool(run.get("has_submission") or info.get("submission")),
        "input_tokens": prompt_tokens,
        "output_tokens": completion_tokens,
        "cached_input_tokens": cached_tokens,
        "uncached_input_tokens": max(0, prompt_tokens - cached_tokens),
        "api_calls": int(model_stats.get("api_calls") or len(responses)),
        "conversation_rounds": len(responses),
        "model_request_span_s": round(max(times) - min(times), 3) if len(times) >= 2 else 0.0,
        "listing_bytes": listing_bytes(messages),
        "tool_invocations": len(invocations),
        "tool_output_summary_bytes": sum(len(str(item.get("output_summary") or "").encode("utf-8")) for item in invocations),
        "tool_nonzero_returns": sum(item.get("returncode") not in (None, 0) for item in invocations),
    }


def summarize_prefix(root: Path, prefix: str) -> dict[str, Any]:
    rows = [summarize_run(path) for path in sorted(root.glob(prefix + "-*")) if path.is_dir()]
    additive = ["input_tokens", "output_tokens", "cached_input_tokens", "uncached_input_tokens", "api_calls", "conversation_rounds", "model_request_span_s", "listing_bytes", "tool_invocations", "tool_output_summary_bytes", "tool_nonzero_returns"]
    totals: dict[str, Any] = {key: sum(float(row[key]) for row in rows) for key in additive}
    for key in additive:
        totals[key] = round(totals[key], 3) if key == "model_request_span_s" else int(totals[key])
    totals.update({
        "runs": len(rows),
        "submitted": sum(bool(row["submitted"]) for row in rows),
        "invoked_runs": sum(int(row["tool_invocations"]) > 0 for row in rows),
        "status_counts": dict(Counter(str(row["status"]) for row in rows)),
        "exit_counts": dict(Counter(str(row["exit_status"]) for row in rows)),
    })
    return {"prefix": prefix, "totals": totals, "rows": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("prefixes", nargs="+")
    parser.add_argument("--runs-dir", type=Path, default=Path("runs"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = {"schema": "cepd-resource-ledger-v1", "arms": [summarize_prefix(args.runs_dir, prefix) for prefix in args.prefixes]}
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        rows = [dict(prefix=arm["prefix"], **row) for arm in report["arms"] for row in arm["rows"]]
        if rows:
            with args.output.with_suffix(".csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
