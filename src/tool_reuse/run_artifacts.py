from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def iter_matching_run_dirs(runs_dir: Path, run_id_prefix: str) -> list[Path]:
    """Return run directories for either one exact run ID or a batch prefix."""
    if not run_id_prefix:
        raise ValueError("run_id_prefix must not be empty")
    if not runs_dir.exists():
        raise ValueError(f"Runs directory does not exist: {runs_dir}")

    run_dirs = [
        path
        for path in sorted(runs_dir.iterdir())
        if path.is_dir() and (path.name == run_id_prefix or path.name.startswith(f"{run_id_prefix}-"))
    ]
    if not run_dirs:
        raise ValueError(f"No run directories found for prefix {run_id_prefix!r} in {runs_dir}")
    return run_dirs


def load_json_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object at {path}")
    return value


def load_json_object_if_exists(path: Path) -> tuple[dict[str, Any], str | None]:
    if not path.exists():
        return {}, None
    try:
        return load_json_object(path), None
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {}, f"{type(exc).__name__}: {exc}"


def trajectory_status(path: Path) -> dict[str, Any]:
    payload, error = load_json_object_if_exists(path)
    if error is not None:
        return {
            "agent_exit_status": None,
            "has_submission": False,
            "submission": "",
            "trajectory_error": error,
        }
    info = payload.get("info", {})
    if not isinstance(info, dict):
        info = {}
    submission = info.get("submission")
    if not isinstance(submission, str):
        submission = ""
    return {
        "agent_exit_status": info.get("exit_status"),
        "has_submission": bool(submission.strip()),
        "submission": submission,
        "trajectory_error": None,
    }


def infer_instance_id(
    *,
    run_dir: Path,
    run_id_prefix: str,
    metadata: dict[str, Any],
    fallback_task_id: str | None = None,
) -> str:
    instance = metadata.get("instance")
    if isinstance(instance, str) and instance.strip():
        return instance
    if fallback_task_id:
        return fallback_task_id

    name = run_dir.name
    if name == run_id_prefix:
        return name
    if name.startswith(f"{run_id_prefix}-"):
        suffix = name[len(run_id_prefix) + 1 :]
        numbered = re.fullmatch(r"\d{3}-(.+)", suffix)
        if numbered:
            return numbered.group(1)
        if suffix:
            return suffix
    return name


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True))
            handle.write("\n")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
