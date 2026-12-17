from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def build_swebench_eval_command(
    *,
    predictions_path: Path,
    dataset_name: str,
    run_id: str,
    max_workers: int,
    split: str | None = None,
    instance_ids_from_predictions: bool = True,
    extra_args: tuple[str, ...] = (),
) -> list[str]:
    if not predictions_path.exists():
        raise ValueError(f"Predictions file does not exist: {predictions_path}")
    if max_workers < 1:
        raise ValueError("--max-workers must be >= 1")

    command = [
        sys.executable,
        "-m",
        "swebench.harness.run_evaluation",
        "--dataset_name",
        dataset_name,
        "--predictions_path",
        predictions_path.as_posix(),
        "--max_workers",
        str(max_workers),
        "--run_id",
        run_id,
    ]
    if split is not None:
        command.extend(["--split", split])
    if instance_ids_from_predictions:
        instance_ids = read_prediction_instance_ids(predictions_path)
        if not instance_ids:
            raise ValueError(f"No instance_id values found in predictions file: {predictions_path}")
        command.extend(["--instance_ids", *instance_ids])
    command.extend(extra_args)
    return command


def run_swebench_eval(command: list[str]) -> int:
    return subprocess.run(command).returncode


def read_prediction_instance_ids(path: Path) -> list[str]:
    instance_ids: list[str] = []
    seen: set[str] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                payload = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid prediction JSON at {path}:{line_number}: {exc}") from exc
            instance_id = payload.get("instance_id")
            if not isinstance(instance_id, str) or not instance_id.strip():
                raise ValueError(f"Missing instance_id in prediction at {path}:{line_number}")
            if instance_id not in seen:
                seen.add(instance_id)
                instance_ids.append(instance_id)
    return instance_ids
