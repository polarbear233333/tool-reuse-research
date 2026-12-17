from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from tool_reuse.run_artifacts import trajectory_status


DEFAULT_SWEBENCH_CONFIG = "swebench.yaml"
DEFAULT_TOOL_REUSE_CONFIG = "configs/mini_swe_agent/tool_reuse_environment.yaml"
DEFAULT_TERMINALBENCH_CONFIG = "configs/mini_swe_agent/terminalbench_tool_reuse.yaml"
DEFAULT_MODEL = "openai/gpt-5-mini"
DEFAULT_API_BASE = "http://localhost:4141/v1"
DEFAULT_API_KEY = "dummy"
DEFAULT_COST_LIMIT = "0"
DEFAULT_COST_TRACKING = "ignore_errors"
DEFAULT_PULL_TIMEOUT = 600
INTERRUPTED_RETURN_CODE = 130


@dataclass(frozen=True)
class SwebenchSingleRunConfig:
    subset: str = "lite"
    split: str = "dev"
    instance: str = "0"
    swebench_config: str = DEFAULT_SWEBENCH_CONFIG
    tool_reuse_config: str = DEFAULT_TOOL_REUSE_CONFIG
    model: str = DEFAULT_MODEL
    api_base: str = DEFAULT_API_BASE
    api_key: str = DEFAULT_API_KEY
    cost_tracking: str = DEFAULT_COST_TRACKING
    cost_limit: str = DEFAULT_COST_LIMIT
    step_limit: int | None = None
    pull_timeout: int | None = DEFAULT_PULL_TIMEOUT
    reusable_tools: Path | None = None
    yolo: bool = True
    exit_immediately: bool = True
    extra_configs: tuple[str, ...] = ()
    instances_catalog: Path | None = None


@dataclass(frozen=True)
class PreparedSwebenchSingleRun:
    run_id: str
    run_dir: Path
    trajectory_path: Path
    tools_path: Path
    skips_path: Path
    tool_invocations_path: Path
    metadata_path: Path
    command: list[str]
    config: SwebenchSingleRunConfig


def make_run_id(config: SwebenchSingleRunConfig, *, now: datetime | None = None) -> str:
    timestamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%d-%H%M%S")
    return "-".join(
        [
            "swebench",
            _slug(config.subset),
            _slug(config.split),
            _slug(config.instance),
            timestamp,
        ]
    )


def prepare_swebench_single_run(
    config: SwebenchSingleRunConfig,
    *,
    runs_dir: Path = Path("runs"),
    run_id: str | None = None,
) -> PreparedSwebenchSingleRun:
    resolved_run_id = run_id or make_run_id(config)
    run_dir = runs_dir / resolved_run_id
    trajectory_path = run_dir / "trajectory.json"
    tools_path = run_dir / "tools.jsonl"
    skips_path = run_dir / "tool_registration_skips.jsonl"
    tool_invocations_path = run_dir / "tool_invocations.jsonl"
    metadata_path = run_dir / "run.json"

    if config.instances_catalog is not None:
        command = build_terminalbench_single_command(
            config,
            trajectory_path=trajectory_path,
            tools_path=tools_path,
            skips_path=skips_path,
            tool_invocations_path=tool_invocations_path,
        )
    else:
        command = build_swebench_single_command(
            config,
            trajectory_path=trajectory_path,
            tools_path=tools_path,
            skips_path=skips_path,
            tool_invocations_path=tool_invocations_path,
        )

    return PreparedSwebenchSingleRun(
        run_id=resolved_run_id,
        run_dir=run_dir,
        trajectory_path=trajectory_path,
        tools_path=tools_path,
        skips_path=skips_path,
        tool_invocations_path=tool_invocations_path,
        metadata_path=metadata_path,
        command=command,
        config=config,
    )


def build_swebench_single_command(
    config: SwebenchSingleRunConfig,
    *,
    trajectory_path: Path,
    tools_path: Path,
    skips_path: Path,
    tool_invocations_path: Path,
) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "tool_reuse.mini_swe_agent.swebench_single",
        "--subset",
        config.subset,
        "--split",
        config.split,
        "--instance",
        config.instance,
        "--config",
        config.swebench_config,
        "--config",
        config.tool_reuse_config,
        "--config",
        f"environment.tool_reuse_output_path={_config_path(tools_path)}",
        "--config",
        f"environment.tool_reuse_skip_output_path={_config_path(skips_path)}",
        "--config",
        f"environment.tool_reuse_invocation_log_path={_config_path(tool_invocations_path)}",
        "--config",
        f"model.model_name={config.model}",
        "--config",
        f"model.model_kwargs.api_base={config.api_base}",
        "--config",
        f"model.model_kwargs.api_key={config.api_key}",
        "--config",
        f"model.cost_tracking={config.cost_tracking}",
    ]

    if config.step_limit is not None:
        command.extend(["--config", f"agent.step_limit={config.step_limit}"])
    if config.pull_timeout is not None:
        command.extend(["--config", f"environment.pull_timeout={config.pull_timeout}"])
    if config.reusable_tools is not None:
        command.extend(
            [
                "--config",
                f"environment.tool_reuse_exposure_path={_config_path(config.reusable_tools)}",
            ]
        )
    for extra_config in config.extra_configs:
        command.extend(["--config", extra_config])

    command.extend(
        [
            "--cost-limit",
            config.cost_limit,
        ]
    )
    if config.yolo:
        command.append("--yolo")
    if config.exit_immediately:
        command.append("--exit-immediately")
    command.extend(["--output", _config_path(trajectory_path)])

    return command


def build_terminalbench_single_command(
    config: SwebenchSingleRunConfig,
    *,
    trajectory_path: Path,
    tools_path: Path,
    skips_path: Path,
    tool_invocations_path: Path,
) -> list[str]:
    if config.instances_catalog is None:
        raise ValueError("Terminal-Bench runs require instances_catalog")
    command = [
        sys.executable,
        "-m",
        "tool_reuse.mini_swe_agent.terminalbench_single",
        "--instances-file",
        _config_path(config.instances_catalog),
        "--instance",
        config.instance,
        "--config",
        config.swebench_config,
        "--config",
        config.tool_reuse_config,
        "--config",
        f"environment.tool_reuse_output_path={_config_path(tools_path)}",
        "--config",
        f"environment.tool_reuse_skip_output_path={_config_path(skips_path)}",
        "--config",
        f"environment.tool_reuse_invocation_log_path={_config_path(tool_invocations_path)}",
        "--config",
        "environment.tool_reuse_docker_image_prefix=",
        "--config",
        f"model.model_name={config.model}",
        "--config",
        f"model.model_kwargs.api_base={config.api_base}",
        "--config",
        f"model.model_kwargs.api_key={config.api_key}",
        "--config",
        f"model.cost_tracking={config.cost_tracking}",
    ]
    if config.step_limit is not None:
        command.extend(["--config", f"agent.step_limit={config.step_limit}"])
    if config.pull_timeout is not None:
        command.extend(["--config", f"environment.pull_timeout={config.pull_timeout}"])
    if config.reusable_tools is not None:
        command.extend(
            [
                "--config",
                f"environment.tool_reuse_exposure_path={_config_path(config.reusable_tools)}",
            ]
        )
    for extra_config in config.extra_configs:
        command.extend(["--config", extra_config])
    command.extend(["--cost-limit", config.cost_limit])
    if config.yolo:
        command.append("--yolo")
    if config.exit_immediately:
        command.append("--exit-immediately")
    command.extend(["--output", _config_path(trajectory_path)])
    return command


def run_prepared_swebench_single(prepared: PreparedSwebenchSingleRun) -> int:
    prepared.run_dir.mkdir(parents=True, exist_ok=False)
    prepared.tools_path.touch()
    prepared.skips_path.touch()
    prepared.tool_invocations_path.touch()
    _write_metadata(prepared, status="running")

    try:
        process = subprocess.Popen(prepared.command, env=os.environ.copy())
    except Exception as exc:
        _write_metadata(prepared, status="failed", error=_format_error(exc))
        raise

    try:
        returncode = process.wait()
    except KeyboardInterrupt:
        _terminate_process(process)
        _write_metadata(
            prepared,
            status="interrupted",
            returncode=INTERRUPTED_RETURN_CODE,
            error="keyboard interrupt",
        )
        return INTERRUPTED_RETURN_CODE
    except Exception as exc:
        _terminate_process(process)
        _write_metadata(prepared, status="failed", error=_format_error(exc))
        raise

    status = "completed" if returncode == 0 else "failed"
    _write_metadata(prepared, status=status, returncode=returncode)
    return returncode


def mark_prepared_swebench_single_skipped(
    prepared: PreparedSwebenchSingleRun,
    *,
    error: str,
) -> None:
    prepared.run_dir.mkdir(parents=True, exist_ok=False)
    prepared.tools_path.touch()
    prepared.skips_path.touch()
    prepared.tool_invocations_path.touch()
    _write_metadata(prepared, status="skipped", error=error)


def dry_run_plan(prepared: PreparedSwebenchSingleRun) -> dict[str, Any]:
    return _metadata_payload(prepared, status="dry_run")


def redacted_command(command: list[str]) -> list[str]:
    redacted = []
    for item in command:
        if item.startswith("model.model_kwargs.api_key="):
            redacted.append("model.model_kwargs.api_key=<redacted>")
        else:
            redacted.append(item)
    return redacted


def _write_metadata(
    prepared: PreparedSwebenchSingleRun,
    *,
    status: str,
    returncode: int | None = None,
    error: str | None = None,
) -> None:
    payload = _metadata_payload(prepared, status=status, returncode=returncode, error=error)
    prepared.metadata_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _metadata_payload(
    prepared: PreparedSwebenchSingleRun,
    *,
    status: str,
    returncode: int | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    tool_record_count = _count_tool_records(prepared.tools_path)
    tool_skip_count = _count_tool_records(prepared.skips_path)
    tool_invocation_count = _count_tool_records(prepared.tool_invocations_path)
    trajectory = trajectory_status(prepared.trajectory_path)
    payload: dict[str, Any] = {
        "run_id": prepared.run_id,
        "status": status,
        "agent_exit_status": trajectory["agent_exit_status"],
        "has_submission": trajectory["has_submission"],
        "subset": prepared.config.subset,
        "split": prepared.config.split,
        "instance": prepared.config.instance,
        "run_dir": _config_path(prepared.run_dir),
        "trajectory_path": _config_path(prepared.trajectory_path),
        "tools_path": _config_path(prepared.tools_path),
        "tool_registration_skips_path": _config_path(prepared.skips_path),
        "reusable_tools_path": _config_path(prepared.config.reusable_tools) if prepared.config.reusable_tools else None,
        "tool_invocations_path": _config_path(prepared.tool_invocations_path),
        "tool_record_count": tool_record_count,
        "tool_skip_count": tool_skip_count,
        "tool_invocation_count": tool_invocation_count,
        "has_tool_records": tool_record_count > 0,
        "has_tool_skip": tool_skip_count > 0,
        "command": redacted_command(prepared.command),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if returncode is not None:
        payload["returncode"] = returncode
    if error is not None:
        payload["error"] = error
    return payload


def _terminate_process(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return

    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _format_error(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"


def _count_tool_records(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def _slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-")
    return slug or "unknown"


def _config_path(path: Path) -> str:
    return path.as_posix()
