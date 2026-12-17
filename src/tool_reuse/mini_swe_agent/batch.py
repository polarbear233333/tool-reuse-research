from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
from typing import Any

from tool_reuse.mini_swe_agent.docker_image import DOCKER_IMAGE_PREFIX_ENV, rewrite_docker_image
from tool_reuse.mini_swe_agent.runs import (
    DEFAULT_API_BASE,
    DEFAULT_API_KEY,
    DEFAULT_COST_LIMIT,
    DEFAULT_COST_TRACKING,
    DEFAULT_MODEL,
    DEFAULT_PULL_TIMEOUT,
    DEFAULT_SWEBENCH_CONFIG,
    DEFAULT_TOOL_REUSE_CONFIG,
    PreparedSwebenchSingleRun,
    SwebenchSingleRunConfig,
    _config_path,
    _slug,
    mark_prepared_swebench_single_skipped,
    prepare_swebench_single_run,
    run_prepared_swebench_single,
)


@dataclass(frozen=True)
class SwebenchBatchRunConfig:
    instances_file: Path = Path("experiments/lite_pilot_20.txt")
    subset: str = "lite"
    split: str = "dev"
    runs_dir: Path = Path("runs")
    run_id_prefix: str | None = None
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
    extra_configs: tuple[str, ...] = ()
    yolo: bool = True
    exit_immediately: bool = True
    pre_pull: bool = True
    pre_pull_only: bool = False
    pre_pull_workers: int = 4
    run_workers: int = 1
    docker_image_prefix: str | None = None
    skip_existing: bool = True
    continue_on_error: bool = True
    dry_run: bool = False
    instances_catalog: Path | None = None


@dataclass(frozen=True)
class DockerPullResult:
    image: str
    status: str
    returncode: int | None = None
    output: str = ""


def read_instance_ids(path: Path) -> list[str]:
    ids: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        item = line.split("#", 1)[0].strip()
        if item:
            ids.append(item)
    if not ids:
        raise ValueError(f"No instance IDs found in {path}")
    return ids


def make_batch_id(*, subset: str, split: str, now: datetime | None = None) -> str:
    timestamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%d-%H%M%S")
    return "-".join(["swebench", _slug(subset), _slug(split), "batch", timestamp])


def make_batch_run_id(prefix: str, index: int, instance_id: str) -> str:
    return f"{prefix}-{index:03d}-{_slug(instance_id)}"


def _run_artifacts_complete(run_dir: Path) -> bool:
    """Return whether an existing run can safely be skipped.

    A batch can be interrupted after creating a run directory but before the
    agent writes its final trajectory and metadata.  Treating every existing
    directory as complete makes ``--skip-existing`` silently lose those
    tasks on resume.
    """
    metadata_path = run_dir / "run.json"
    if not metadata_path.exists():
        return False
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(metadata, dict):
        return False
    try:
        trajectory = json.loads((run_dir / "trajectory.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (
        metadata.get("status") == "completed"
        and isinstance(trajectory, dict)
        and isinstance(trajectory.get("messages"), list)
        and trajectory.get("info", {}).get("exit_status") in {"Submitted", "LimitsExceeded", "FormatError", "RepeatedFormatError", "TimeExceeded"}
    )


def _retry_run_id(runs_dir: Path, base_run_id: str) -> str:
    """Allocate a fresh run ID while retaining an incomplete run directory."""
    for attempt in range(2, 1000):
        candidate = f"{base_run_id}-retry{attempt}"
        if not (runs_dir / candidate).exists():
            return candidate
    raise RuntimeError(f"Could not allocate a retry run ID for {base_run_id}")


def _existing_completed_run(runs_dir: Path, base_run_id: str) -> Path | None:
    candidates = [runs_dir / base_run_id]
    candidates.extend(sorted(runs_dir.glob(f"{base_run_id}-retry*")))
    for candidate in candidates:
        if _run_artifacts_complete(candidate):
            return candidate
    for candidate in candidates:
        try:
            metadata = json.loads((candidate / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(metadata, dict) and metadata.get("status") == "running":
            raise RuntimeError(f"Run may still be active: {candidate}; reconcile its owner before replay")
    return None


def run_swebench_batch(config: SwebenchBatchRunConfig) -> dict[str, Any]:
    if config.pre_pull_only and not config.pre_pull:
        raise ValueError("--prepull-only requires --prepull")
    if config.pre_pull_workers < 1:
        raise ValueError("--prepull-workers must be >= 1")
    if config.run_workers < 1:
        raise ValueError("--run-workers must be >= 1")

    instance_ids = read_instance_ids(config.instances_file)
    if config.instances_catalog is not None:
        instances = load_local_instances_by_id(config.instances_catalog, instance_ids)
    else:
        instances = load_swebench_instances_by_id(config.subset, config.split, instance_ids)
    run_id_prefix = config.run_id_prefix or make_batch_id(subset=config.subset, split=config.split)

    results: list[dict[str, Any]] = []
    planned: list[tuple[PreparedSwebenchSingleRun, dict[str, Any]]] = []
    for index, instance_id in enumerate(instance_ids, start=1):
        instance = instances[instance_id]
        if config.instances_catalog is not None:
            image = str(instance.get("image_name") or instance.get("docker_image") or "")
            if not image:
                raise ValueError(f"Local instance {instance_id} is missing image_name")
        else:
            image = get_swebench_image(instance, docker_image_prefix=config.docker_image_prefix)
        base_run_id = make_batch_run_id(run_id_prefix, index, instance_id)
        run_id = base_run_id
        existing_run_dir = config.runs_dir / base_run_id
        completed_run_dir = _existing_completed_run(config.runs_dir, base_run_id)
        if completed_run_dir is not None and config.skip_existing:
            run_id = completed_run_dir.name
        elif existing_run_dir.exists():
            run_id = _retry_run_id(config.runs_dir, base_run_id)
        prepared = prepare_swebench_single_run(
            _single_run_config(config, instance_id),
            runs_dir=config.runs_dir,
            run_id=run_id,
        )
        result: dict[str, Any] = {
            "instance": instance_id,
            "run_id": prepared.run_id,
            "run_dir": _config_path(prepared.run_dir),
            "image": image,
            "status": "planned",
        }
        if run_id != base_run_id:
            result["recovered_from"] = _config_path(existing_run_dir)
        planned.append((prepared, result))
        results.append(result)

    if config.dry_run:
        return _batch_summary(config, run_id_prefix=run_id_prefix, results=results)

    active: list[tuple[PreparedSwebenchSingleRun, dict[str, Any]]] = []
    for prepared, result in planned:
        if prepared.run_dir.exists() and config.skip_existing:
            result["status"] = "skipped_existing"
            continue
        active.append((prepared, result))

    if config.pre_pull and active:
        pull_results = prepull_docker_images(
            [result for _, result in active],
            timeout=config.pull_timeout,
            workers=config.pre_pull_workers,
        )
        for prepared, result in active:
            pull = pull_results[str(result["image"])]
            result["pull"] = asdict(pull)
            if pull.status == "failed":
                result["status"] = "pull_failed"
                result["error"] = pull.output
                _record_skipped_run(prepared, result["error"])

    stopped = False
    runnable: list[tuple[PreparedSwebenchSingleRun, dict[str, Any]]] = []
    for prepared, result in active:
        if result["status"] == "pull_failed":
            if not config.continue_on_error:
                stopped = True
            continue
        if config.pre_pull_only:
            pull_status = result.get("pull", {}).get("status", "not_requested")
            result["status"] = f"prepull_{pull_status}"
            continue
        if stopped:
            result["status"] = "not_started_after_error"
            continue
        runnable.append((prepared, result))

    if runnable:
        max_workers = min(config.run_workers, len(runnable))
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(run_prepared_swebench_single, prepared): result
                for prepared, result in runnable
            }
            for future in as_completed(futures):
                result = futures[future]
                try:
                    returncode = future.result()
                except Exception as exc:
                    result["status"] = "failed"
                    result["error"] = f"{type(exc).__name__}: {exc}"
                    if not config.continue_on_error:
                        stopped = True
                    continue
                result["returncode"] = returncode
                result["status"] = "completed" if returncode == 0 else "failed"
                if returncode != 0 and not config.continue_on_error:
                    stopped = True

    summary = _batch_summary(config, run_id_prefix=run_id_prefix, results=results)
    if not config.dry_run:
        config.runs_dir.mkdir(parents=True, exist_ok=True)
        Path(summary["summary_path"]).write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return summary


def load_local_instances_by_id(catalog: Path, instance_ids: list[str]) -> dict[str, dict[str, Any]]:
    wanted = list(dict.fromkeys(instance_ids))
    instances: dict[str, dict[str, Any]] = {}
    for line in catalog.read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if not item or item.startswith("#"):
            continue
        row = json.loads(item)
        instance_id = str(row.get("instance_id", "")).strip()
        if instance_id in wanted:
            instances[instance_id] = row
    missing = [instance_id for instance_id in wanted if instance_id not in instances]
    if missing:
        raise ValueError(f"Instance IDs not found in {catalog}: {', '.join(missing)}")
    return {instance_id: instances[instance_id] for instance_id in wanted}


def load_swebench_instances_by_id(subset: str, split: str, instance_ids: list[str]) -> dict[str, dict[str, Any]]:
    try:
        from datasets import load_dataset
        from minisweagent.run.benchmarks import swebench as upstream_swebench
    except ImportError as exc:
        raise RuntimeError(
            "Loading SWE-bench instances requires mini-swe-agent and datasets. "
            "Run this command with: uv run --with mini-swe-agent tool-reuse ..."
        ) from exc

    dataset_path = upstream_swebench.DATASET_MAPPING.get(subset, subset)
    wanted = set(instance_ids)
    instances: dict[str, dict[str, Any]] = {}
    for row in load_dataset(dataset_path, split=split):
        instance_id = str(row.get("instance_id", ""))
        if instance_id in wanted:
            instances[instance_id] = dict(row)
    missing = [instance_id for instance_id in instance_ids if instance_id not in instances]
    if missing:
        raise ValueError(f"Instance IDs not found in {dataset_path} split {split}: {', '.join(missing)}")
    return instances


def get_swebench_image(instance: dict[str, Any], *, docker_image_prefix: str | None = None) -> str:
    try:
        from minisweagent.run.benchmarks import swebench as upstream_swebench
    except ImportError as exc:
        raise RuntimeError(
            "Computing SWE-bench Docker images requires mini-swe-agent. "
            "Run this command with: uv run --with mini-swe-agent tool-reuse ..."
        ) from exc

    image = upstream_swebench.get_swebench_docker_image_name(instance)
    prefix = docker_image_prefix
    if prefix is None:
        prefix = os.getenv(DOCKER_IMAGE_PREFIX_ENV, "")
    return rewrite_docker_image(image, prefix)


def prepull_docker_image(image: str, *, timeout: int | None = DEFAULT_PULL_TIMEOUT) -> DockerPullResult:
    inspect = _run_docker_command(["docker", "image", "inspect", image], timeout=30)
    if inspect.returncode == 0:
        return DockerPullResult(image=image, status="cached")
    if inspect.returncode is None:
        return DockerPullResult(image=image, status="failed", output=inspect.output)

    pull = _run_docker_command(["docker", "pull", image], timeout=timeout)
    if pull.returncode == 0:
        return DockerPullResult(image=image, status="pulled", returncode=0, output=pull.output)
    return DockerPullResult(image=image, status="failed", returncode=pull.returncode, output=pull.output)


def prepull_docker_images(
    results: list[dict[str, Any]],
    *,
    timeout: int | None = DEFAULT_PULL_TIMEOUT,
    workers: int = 4,
) -> dict[str, DockerPullResult]:
    if workers < 1:
        raise ValueError("--prepull-workers must be >= 1")

    images = list(dict.fromkeys(str(result["image"]) for result in results))
    if not images:
        return {}

    pull_results: dict[str, DockerPullResult] = {}
    with ThreadPoolExecutor(max_workers=min(workers, len(images))) as executor:
        futures = {
            executor.submit(prepull_docker_image, image, timeout=timeout): image
            for image in images
        }
        for future in as_completed(futures):
            image = futures[future]
            try:
                pull_results[image] = future.result()
            except Exception as exc:
                pull_results[image] = DockerPullResult(
                    image=image,
                    status="failed",
                    output=f"{type(exc).__name__}: {exc}",
                )

    return pull_results


def _single_run_config(config: SwebenchBatchRunConfig, instance_id: str) -> SwebenchSingleRunConfig:
    extra_configs = config.extra_configs
    if config.docker_image_prefix:
        extra_configs = (
            *extra_configs,
            f"environment.tool_reuse_docker_image_prefix={config.docker_image_prefix}",
        )

    return SwebenchSingleRunConfig(
        subset=config.subset,
        split=config.split,
        instance=instance_id,
        swebench_config=config.swebench_config,
        tool_reuse_config=config.tool_reuse_config,
        instances_catalog=config.instances_catalog,
        model=config.model,
        api_base=config.api_base,
        api_key=config.api_key,
        cost_tracking=config.cost_tracking,
        cost_limit=config.cost_limit,
        step_limit=config.step_limit,
        pull_timeout=config.pull_timeout,
        reusable_tools=config.reusable_tools,
        yolo=config.yolo,
        exit_immediately=config.exit_immediately,
        extra_configs=extra_configs,
    )


def _record_skipped_run(prepared, error: str) -> None:
    if prepared.run_dir.exists():
        return
    mark_prepared_swebench_single_skipped(prepared, error=error)


@dataclass(frozen=True)
class _CommandResult:
    returncode: int | None
    output: str


def _run_docker_command(command: list[str], *, timeout: int | None) -> _CommandResult:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        return _CommandResult(returncode=None, output=f"{type(exc).__name__}: {exc}")
    except subprocess.TimeoutExpired as exc:
        output = "\n".join(
            part
            for part in [
                _decode_process_output(exc.stdout),
                _decode_process_output(exc.stderr),
            ]
            if part
        ).strip()
        if output:
            output = f"Timed out after {timeout}s\n{output}"
        else:
            output = f"Timed out after {timeout}s"
        return _CommandResult(returncode=None, output=output)
    output = "\n".join(part for part in [result.stdout, result.stderr] if part).strip()
    return _CommandResult(returncode=result.returncode, output=output)


def _decode_process_output(output: str | bytes | None) -> str:
    if output is None:
        return ""
    if isinstance(output, bytes):
        return output.decode(errors="replace")
    return output


def _batch_summary(
    config: SwebenchBatchRunConfig,
    *,
    run_id_prefix: str,
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for result in results:
        status = str(result["status"])
        counts[status] = counts.get(status, 0) + 1

    summary_path = config.runs_dir / f"{run_id_prefix}-batch.json"
    return {
        "batch_id": run_id_prefix,
        "counts": counts,
        "dry_run": config.dry_run,
        "instances_file": _config_path(config.instances_file),
        "pre_pull": config.pre_pull,
        "pre_pull_only": config.pre_pull_only,
        "pre_pull_workers": config.pre_pull_workers,
        "run_workers": config.run_workers,
        "reusable_tools_path": _config_path(config.reusable_tools) if config.reusable_tools else None,
        "results": results,
        "split": config.split,
        "subset": config.subset,
        "summary_path": _config_path(summary_path),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
