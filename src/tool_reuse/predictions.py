from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from tool_reuse.run_artifacts import (
    infer_instance_id,
    iter_matching_run_dirs,
    load_json_object_if_exists,
    trajectory_status,
    write_json,
    write_jsonl,
)


def extract_swebench_predictions(
    *,
    runs_dir: Path,
    run_id_prefix: str,
    model_name: str,
    output_path: Path,
    summary_path: Path | None = None,
) -> dict[str, Any]:
    run_dirs = iter_matching_run_dirs(runs_dir, run_id_prefix)
    predictions: list[dict[str, Any]] = []
    runs: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()

    for run_dir in run_dirs:
        metadata, metadata_error = load_json_object_if_exists(run_dir / "run.json")
        status = trajectory_status(run_dir / "trajectory.json")
        instance_id = infer_instance_id(
            run_dir=run_dir,
            run_id_prefix=run_id_prefix,
            metadata=metadata,
        )

        category = _prediction_category(status)
        counts[category] += 1
        run_summary = {
            "run_id": run_dir.name,
            "run_dir": run_dir.as_posix(),
            "instance_id": instance_id,
            "run_status": metadata.get("status"),
            "agent_exit_status": status["agent_exit_status"],
            "has_submission": status["has_submission"],
            "included": category == "predicted",
            "category": category,
        }
        if metadata_error is not None:
            run_summary["metadata_error"] = metadata_error
        if status["trajectory_error"] is not None:
            run_summary["trajectory_error"] = status["trajectory_error"]
        runs.append(run_summary)

        if category != "predicted":
            continue
        predictions.append(
            {
                "instance_id": instance_id,
                "model_name_or_path": model_name,
                "model_patch": status["submission"],
            }
        )

    write_jsonl(output_path, predictions)
    summary = {
        "run_id_prefix": run_id_prefix,
        "runs_dir": runs_dir.as_posix(),
        "model_name_or_path": model_name,
        "predictions_path": output_path.as_posix(),
        "prediction_count": len(predictions),
        "total_runs": len(run_dirs),
        "counts": dict(sorted(counts.items())),
        "runs": runs,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if summary_path is not None:
        write_json(summary_path, summary)
    return summary


def _prediction_category(status: dict[str, Any]) -> str:
    if status["trajectory_error"] is not None:
        return "trajectory_error"
    if status["agent_exit_status"] == "Submitted" and status["has_submission"]:
        return "predicted"
    if status["agent_exit_status"] == "Submitted":
        return "missing_submission"
    if status["agent_exit_status"] == "LimitsExceeded":
        return "limits_exceeded"
    return "not_submitted"
