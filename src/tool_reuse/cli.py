from typing import Annotated
import json
from pathlib import Path

from pydantic import ValidationError
import typer

from tool_reuse import __version__
from tool_reuse.mini_swe_agent.batch import (
    SwebenchBatchRunConfig,
    run_swebench_batch as run_swebench_batch_config,
)
from tool_reuse.mini_swe_agent.runs import (
    DEFAULT_API_BASE,
    DEFAULT_API_KEY,
    DEFAULT_COST_LIMIT,
    DEFAULT_COST_TRACKING,
    DEFAULT_MODEL,
    DEFAULT_PULL_TIMEOUT,
    DEFAULT_SWEBENCH_CONFIG,
    DEFAULT_TERMINALBENCH_CONFIG,
    DEFAULT_TOOL_REUSE_CONFIG,
    SwebenchSingleRunConfig,
    dry_run_plan,
    prepare_swebench_single_run,
    run_prepared_swebench_single,
)
from tool_reuse.predictions import extract_swebench_predictions
from tool_reuse.quality import write_tool_quality_report
from tool_reuse.registry import append_tool_record, load_tool_records
from tool_reuse.schema import ToolRecord
from tool_reuse.scope_analysis import (
    analyze_scope_annotations,
    validate_scope_annotations as validate_scope_annotations_file,
)
from tool_reuse.swebench_eval import (
    build_swebench_eval_command,
    run_swebench_eval as run_swebench_eval_command,
)
from tool_reuse.transfer_exposures import (
    DEFAULT_ANNOTATED_TOOLS_PATH,
    DEFAULT_TOOL_QUALITY_PATH,
    DEFAULT_TRANSFER_EXPOSURES_PATH,
    DEFAULT_TRANSFER_SUMMARY_PATH,
    DEFAULT_TRANSFER_TARGETS_PATH,
    build_same_repo_transfer_exposures,
)

app = typer.Typer(
    help="Utilities for tool-reuse experiments.",
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_callback,
            help="Show the tool-reuse version and exit.",
            is_eager=True,
        ),
    ] = False,
) -> None:
    """Run tool-reuse experiment utilities."""


@app.command()
def doctor() -> None:
    """Check that the CLI is installed and importable."""
    typer.echo("tool-reuse OK")


@app.command()
def register(
    input_path: Annotated[
        Path,
        typer.Option(
            "--input",
            "-i",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Path to a JSON ToolRecord.",
        ),
    ],
    output_path: Annotated[
        Path,
        typer.Option(
            "--output",
            "-o",
            help="JSONL file where the validated ToolRecord will be appended.",
        ),
    ] = Path("data/raw/tools.jsonl"),
) -> None:
    """Validate and append one ToolRecord JSON object to a JSONL registry."""
    try:
        record = ToolRecord.model_validate_json(input_path.read_text(encoding="utf-8"))
    except (ValidationError, ValueError) as exc:
        typer.secho(f"Invalid tool record in {input_path}: {exc}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc

    append_tool_record(output_path, record)
    typer.echo(f"registered 1 tool record -> {output_path}")


@app.command()
def validate(
    path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            dir_okay=False,
            readable=True,
            help="Path to a JSONL ToolRecord registry.",
        ),
    ],
) -> None:
    """Validate all ToolRecord entries in a JSONL registry."""
    try:
        count = len(load_tool_records(path))
    except ValueError as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc

    typer.echo(f"valid tool records: {count}")


@app.command("extract-predictions")
def extract_predictions(
    runs_dir: Annotated[
        Path,
        typer.Option(help="Directory containing per-run artifact directories."),
    ] = Path("runs"),
    run_id_prefix: Annotated[
        str,
        typer.Option(help="Exact run ID or batch run ID prefix to scan."),
    ] = ...,
    model_name: Annotated[
        str,
        typer.Option(help="Value written to model_name_or_path in SWE-bench predictions."),
    ] = DEFAULT_MODEL,
    output_path: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Predictions JSONL output path."),
    ] = None,
    summary_path: Annotated[
        Path | None,
        typer.Option("--summary", help="Prediction extraction summary JSON path."),
    ] = None,
) -> None:
    """Extract SWE-bench prediction JSONL from mini-swe-agent trajectories."""
    output = output_path or runs_dir / f"{run_id_prefix}-predictions.jsonl"
    summary = summary_path or runs_dir / f"{run_id_prefix}-prediction-summary.json"
    try:
        payload = extract_swebench_predictions(
            runs_dir=runs_dir,
            run_id_prefix=run_id_prefix,
            model_name=model_name,
            output_path=output,
            summary_path=summary,
        )
    except ValueError as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))


@app.command("eval-swebench")
def eval_swebench(
    predictions_path: Annotated[
        Path,
        typer.Option(
            exists=True,
            dir_okay=False,
            readable=True,
            help="SWE-bench predictions JSONL created by extract-predictions.",
        ),
    ],
    dataset_name: Annotated[
        str,
        typer.Option(help="Dataset name passed to swebench.harness.run_evaluation."),
    ] = "princeton-nlp/SWE-bench_Lite",
    run_id: Annotated[
        str,
        typer.Option(help="SWE-bench evaluation run ID."),
    ] = "tool-reuse-eval",
    max_workers: Annotated[
        int,
        typer.Option(help="Number of SWE-bench evaluation workers."),
    ] = 4,
    split: Annotated[
        str | None,
        typer.Option(help="Optional dataset split passed to SWE-bench evaluator."),
    ] = None,
    instance_ids_from_predictions: Annotated[
        bool,
        typer.Option(
            "--instance-ids-from-predictions/--all-dataset-instances",
            help="Pass only instance IDs found in the predictions file to the evaluator.",
        ),
    ] = True,
    extra_arg: Annotated[
        list[str] | None,
        typer.Option("--extra-arg", help="Additional raw argument passed to SWE-bench evaluator."),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option(help="Print the SWE-bench evaluator command without running it."),
    ] = False,
) -> None:
    """Run the official SWE-bench evaluator for extracted predictions."""
    try:
        command = build_swebench_eval_command(
            predictions_path=predictions_path,
            dataset_name=dataset_name,
            run_id=run_id,
            max_workers=max_workers,
            split=split,
            instance_ids_from_predictions=instance_ids_from_predictions,
            extra_args=tuple(extra_arg or ()),
        )
    except ValueError as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc

    if dry_run:
        typer.echo(json.dumps({"command": command}, indent=2, sort_keys=True))
        return

    returncode = run_swebench_eval_command(command)
    if returncode != 0:
        raise typer.Exit(code=returncode)


@app.command("quality")
def quality(
    runs_dir: Annotated[
        Path,
        typer.Option(help="Directory containing per-run artifact directories."),
    ] = Path("runs"),
    run_id_prefix: Annotated[
        str,
        typer.Option(help="Exact run ID or batch run ID prefix to scan."),
    ] = ...,
    output_path: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Tool quality JSONL output path."),
    ] = None,
    summary_path: Annotated[
        Path | None,
        typer.Option("--summary", help="Tool quality summary JSON path."),
    ] = None,
) -> None:
    """Generate an offline quality report for registered tool records."""
    output = output_path or runs_dir / f"{run_id_prefix}-tool-quality.jsonl"
    summary = summary_path or runs_dir / f"{run_id_prefix}-quality-summary.json"
    try:
        payload = write_tool_quality_report(
            runs_dir=runs_dir,
            run_id_prefix=run_id_prefix,
            output_path=output,
            summary_path=summary,
        )
    except ValueError as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))


@app.command("validate-scope-annotations")
def validate_scope_annotations(
    annotations_path: Annotated[
        Path,
        typer.Option(
            "--annotations",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Scope annotation JSONL path.",
        ),
    ],
    tools_path: Annotated[
        Path,
        typer.Option(
            "--tools",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Tool report JSONL path to join against.",
        ),
    ],
) -> None:
    """Validate human scope annotations against a tool report."""
    try:
        payload = validate_scope_annotations_file(
            annotations_path=annotations_path,
            tools_path=tools_path,
        )
    except ValueError as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))


@app.command("analyze-scope")
def analyze_scope(
    annotations_path: Annotated[
        Path,
        typer.Option(
            "--annotations",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Scope annotation JSONL path.",
        ),
    ],
    tools_path: Annotated[
        Path,
        typer.Option(
            "--tools",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Tool report JSONL path to join against.",
        ),
    ],
    output_path: Annotated[
        Path,
        typer.Option("--output", "-o", help="Scope analysis summary JSON output path."),
    ],
) -> None:
    """Analyze agent scope labels against human reference annotations."""
    try:
        payload = analyze_scope_annotations(
            annotations_path=annotations_path,
            tools_path=tools_path,
            output_path=output_path,
        )
    except ValueError as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))


@app.command("build-transfer-exposures")
def build_transfer_exposures(
    annotated_tools: Annotated[
        Path,
        typer.Option(
            "--annotated-tools",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Annotated valid tool JSONL path with reference_scope and tool code.",
        ),
    ] = DEFAULT_ANNOTATED_TOOLS_PATH,
    quality: Annotated[
        Path,
        typer.Option(
            "--quality",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Tool quality JSONL path used for quality and side-effect filters.",
        ),
    ] = DEFAULT_TOOL_QUALITY_PATH,
    targets: Annotated[
        Path,
        typer.Option(
            "--targets",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Target SWE-bench task ID list.",
        ),
    ] = DEFAULT_TRANSFER_TARGETS_PATH,
    output: Annotated[
        Path,
        typer.Option("--output", "-o", help="Output same-repo transfer exposure JSONL path."),
    ] = DEFAULT_TRANSFER_EXPOSURES_PATH,
    summary: Annotated[
        Path | None,
        typer.Option("--summary", help="Optional exposure build summary JSON path."),
    ] = DEFAULT_TRANSFER_SUMMARY_PATH,
) -> None:
    """Build same-repo, different-task reusable-tool exposures."""
    try:
        payload = build_same_repo_transfer_exposures(
            annotated_tools_path=annotated_tools,
            quality_path=quality,
            targets_path=targets,
            output_path=output,
            summary_path=summary,
        )
    except ValueError as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))


@app.command("run-swebench-single")
def run_swebench_single(
    subset: Annotated[
        str,
        typer.Option(help="SWE-bench subset or dataset path."),
    ] = "lite",
    split: Annotated[
        str,
        typer.Option(help="SWE-bench dataset split."),
    ] = "dev",
    instance: Annotated[
        str,
        typer.Option(help="SWE-bench instance index or instance ID."),
    ] = "0",
    runs_dir: Annotated[
        Path,
        typer.Option(help="Directory where per-run artifacts are created."),
    ] = Path("runs"),
    run_id: Annotated[
        str | None,
        typer.Option(help="Run directory name. Defaults to a timestamped ID."),
    ] = None,
    swebench_config: Annotated[
        str,
        typer.Option(help="Base mini-swe-agent SWE-bench config file."),
    ] = DEFAULT_SWEBENCH_CONFIG,
    tool_reuse_config: Annotated[
        str,
        typer.Option(help="Tool-reuse mini-swe-agent config file."),
    ] = DEFAULT_TOOL_REUSE_CONFIG,
    model: Annotated[
        str,
        typer.Option(help="Model name passed to mini-swe-agent."),
    ] = DEFAULT_MODEL,
    api_base: Annotated[
        str,
        typer.Option(help="OpenAI-compatible API base URL."),
    ] = DEFAULT_API_BASE,
    api_key: Annotated[
        str,
        typer.Option(help="API key passed to mini-swe-agent."),
    ] = DEFAULT_API_KEY,
    cost_tracking: Annotated[
        str,
        typer.Option(help="mini-swe-agent/litellm cost tracking mode."),
    ] = DEFAULT_COST_TRACKING,
    cost_limit: Annotated[
        str,
        typer.Option(help="mini-swe-agent cost limit."),
    ] = DEFAULT_COST_LIMIT,
    step_limit: Annotated[
        int | None,
        typer.Option(help="Optional mini-swe-agent step limit for smoke runs."),
    ] = None,
    pull_timeout: Annotated[
        int | None,
        typer.Option(help="Docker pull timeout override."),
    ] = DEFAULT_PULL_TIMEOUT,
    reusable_tools: Annotated[
        Path | None,
        typer.Option(
            "--reusable-tools",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Curated reusable tool exposure JSONL path.",
        ),
    ] = None,
    extra_config: Annotated[
        list[str] | None,
        typer.Option(
            "--config",
            "-c",
            help="Additional mini-swe-agent config override or config file.",
        ),
    ] = None,
    yolo: Annotated[
        bool,
        typer.Option("--yolo/--no-yolo", help="Pass --yolo to mini-swe-agent."),
    ] = True,
    exit_immediately: Annotated[
        bool,
        typer.Option(
            "--exit-immediately/--no-exit-immediately",
            help="Pass --exit-immediately to mini-swe-agent.",
        ),
    ] = True,
    dry_run: Annotated[
        bool,
        typer.Option(help="Print the run plan without executing mini-swe-agent."),
    ] = False,
) -> None:
    """Run one SWE-bench task and keep trajectory/tool records in one run directory."""
    config = SwebenchSingleRunConfig(
        subset=subset,
        split=split,
        instance=instance,
        swebench_config=swebench_config,
        tool_reuse_config=tool_reuse_config,
        model=model,
        api_base=api_base,
        api_key=api_key,
        cost_tracking=cost_tracking,
        cost_limit=cost_limit,
        step_limit=step_limit,
        pull_timeout=pull_timeout,
        reusable_tools=reusable_tools,
        yolo=yolo,
        exit_immediately=exit_immediately,
        extra_configs=tuple(extra_config or ()),
    )
    prepared = prepare_swebench_single_run(config, runs_dir=runs_dir, run_id=run_id)

    if dry_run:
        typer.echo(json.dumps(dry_run_plan(prepared), indent=2, sort_keys=True))
        return

    typer.echo(f"run directory: {prepared.run_dir}")
    typer.echo(f"trajectory: {prepared.trajectory_path}")
    typer.echo(f"tool records: {prepared.tools_path}")
    typer.echo(f"tool registration skips: {prepared.skips_path}")
    typer.echo(f"tool invocations: {prepared.tool_invocations_path}")
    try:
        returncode = run_prepared_swebench_single(prepared)
    except FileExistsError as exc:
        typer.secho(f"Run directory already exists: {prepared.run_dir}", err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc

    if returncode != 0:
        raise typer.Exit(code=returncode)


@app.command("run-swebench-batch")
def run_swebench_batch(
    instances_file: Annotated[
        Path,
        typer.Option(
            help="Text file with one SWE-bench instance ID per line. Blank lines and # comments are ignored.",
        ),
    ] = Path("experiments/lite_pilot_20.txt"),
    subset: Annotated[
        str,
        typer.Option(help="SWE-bench subset or dataset path."),
    ] = "lite",
    split: Annotated[
        str,
        typer.Option(help="SWE-bench dataset split."),
    ] = "dev",
    runs_dir: Annotated[
        Path,
        typer.Option(help="Directory where per-run artifacts and the batch summary are created."),
    ] = Path("runs"),
    run_id_prefix: Annotated[
        str | None,
        typer.Option(help="Prefix for per-instance run IDs. Defaults to a timestamped batch ID."),
    ] = None,
    swebench_config: Annotated[
        str,
        typer.Option(help="Base mini-swe-agent SWE-bench config file."),
    ] = DEFAULT_SWEBENCH_CONFIG,
    tool_reuse_config: Annotated[
        str,
        typer.Option(help="Tool-reuse mini-swe-agent config file."),
    ] = DEFAULT_TOOL_REUSE_CONFIG,
    model: Annotated[
        str,
        typer.Option(help="Model name passed to mini-swe-agent."),
    ] = DEFAULT_MODEL,
    api_base: Annotated[
        str,
        typer.Option(help="OpenAI-compatible API base URL."),
    ] = DEFAULT_API_BASE,
    api_key: Annotated[
        str,
        typer.Option(help="API key passed to mini-swe-agent."),
    ] = DEFAULT_API_KEY,
    cost_tracking: Annotated[
        str,
        typer.Option(help="mini-swe-agent/litellm cost tracking mode."),
    ] = DEFAULT_COST_TRACKING,
    cost_limit: Annotated[
        str,
        typer.Option(help="mini-swe-agent cost limit."),
    ] = DEFAULT_COST_LIMIT,
    step_limit: Annotated[
        int | None,
        typer.Option(help="Optional mini-swe-agent step limit for pilot runs."),
    ] = None,
    pull_timeout: Annotated[
        int | None,
        typer.Option(help="Docker pull timeout override, used by pre-pull and mini-swe-agent."),
    ] = DEFAULT_PULL_TIMEOUT,
    reusable_tools: Annotated[
        Path | None,
        typer.Option(
            "--reusable-tools",
            exists=True,
            dir_okay=False,
            readable=True,
            help="Curated reusable tool exposure JSONL path passed to each run.",
        ),
    ] = None,
    extra_config: Annotated[
        list[str] | None,
        typer.Option(
            "--config",
            "-c",
            help="Additional mini-swe-agent config override or config file.",
        ),
    ] = None,
    yolo: Annotated[
        bool,
        typer.Option("--yolo/--no-yolo", help="Pass --yolo to mini-swe-agent."),
    ] = True,
    exit_immediately: Annotated[
        bool,
        typer.Option(
            "--exit-immediately/--no-exit-immediately",
            help="Pass --exit-immediately to mini-swe-agent.",
        ),
    ] = True,
    pre_pull: Annotated[
        bool,
        typer.Option("--prepull/--no-prepull", help="Pre-pull each SWE-bench Docker image before running."),
    ] = True,
    pre_pull_only: Annotated[
        bool,
        typer.Option("--prepull-only", help="Only pre-pull images and write a batch summary; do not run agents."),
    ] = False,
    pre_pull_workers: Annotated[
        int,
        typer.Option("--prepull-workers", help="Number of parallel Docker pulls used during batch pre-pull."),
    ] = 4,
    run_workers: Annotated[
        int,
        typer.Option("--run-workers", help="Number of SWE-bench agent runs to execute in parallel."),
    ] = 1,
    docker_image_prefix: Annotated[
        str | None,
        typer.Option(
            help=(
                "Optional registry prefix for Docker Hub images. "
                "Defaults to TOOL_REUSE_DOCKER_IMAGE_PREFIX when unset."
            ),
        ),
    ] = None,
    skip_existing: Annotated[
        bool,
        typer.Option("--skip-existing/--redo-existing", help="Skip run IDs whose directories already exist."),
    ] = True,
    continue_on_error: Annotated[
        bool,
        typer.Option(
            "--continue-on-error/--stop-on-error",
            help="Continue after Docker pull failures or nonzero agent runs.",
        ),
    ] = True,
    dry_run: Annotated[
        bool,
        typer.Option(help="Print the batch plan without pulling images, creating directories, or running agents."),
    ] = False,
) -> None:
    """Run a fixed list of SWE-bench tasks with optional Docker image pre-pull."""
    config = SwebenchBatchRunConfig(
        instances_file=instances_file,
        subset=subset,
        split=split,
        runs_dir=runs_dir,
        run_id_prefix=run_id_prefix,
        swebench_config=swebench_config,
        tool_reuse_config=tool_reuse_config,
        model=model,
        api_base=api_base,
        api_key=api_key,
        cost_tracking=cost_tracking,
        cost_limit=cost_limit,
        step_limit=step_limit,
        pull_timeout=pull_timeout,
        reusable_tools=reusable_tools,
        extra_configs=tuple(extra_config or ()),
        yolo=yolo,
        exit_immediately=exit_immediately,
        pre_pull=pre_pull,
        pre_pull_only=pre_pull_only,
        pre_pull_workers=pre_pull_workers,
        run_workers=run_workers,
        docker_image_prefix=docker_image_prefix,
        skip_existing=skip_existing,
        continue_on_error=continue_on_error,
        dry_run=dry_run,
    )

    try:
        summary = run_swebench_batch_config(config)
    except (RuntimeError, ValueError) as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc

    typer.echo(json.dumps(summary, indent=2, sort_keys=True))


@app.command("run-tb-batch")
def run_tb_batch(
    instances_file: Annotated[
        Path,
        typer.Option(help="Text file with one Terminal-Bench task ID per line."),
    ] = Path("experiments/terminalbench_local6.txt"),
    catalog: Annotated[
        Path,
        typer.Option(help="JSONL catalog with instance_id, image_name, and problem_statement."),
    ] = Path("experiments/terminalbench_local6.jsonl"),
    runs_dir: Annotated[Path, typer.Option()] = Path("runs"),
    run_id_prefix: Annotated[str | None, typer.Option()] = None,
    tb_config: Annotated[str, typer.Option("--tb-config")] = DEFAULT_TERMINALBENCH_CONFIG,
    tool_reuse_config: Annotated[str, typer.Option()] = DEFAULT_TOOL_REUSE_CONFIG,
    model: Annotated[str, typer.Option()] = DEFAULT_MODEL,
    api_base: Annotated[str, typer.Option()] = DEFAULT_API_BASE,
    api_key: Annotated[str, typer.Option()] = DEFAULT_API_KEY,
    cost_tracking: Annotated[str, typer.Option()] = DEFAULT_COST_TRACKING,
    cost_limit: Annotated[str, typer.Option()] = DEFAULT_COST_LIMIT,
    step_limit: Annotated[int | None, typer.Option()] = None,
    reusable_tools: Annotated[Path | None, typer.Option("--reusable-tools")] = None,
    extra_config: Annotated[list[str] | None, typer.Option("--config", "-c")] = None,
    yolo: Annotated[bool, typer.Option("--yolo/--no-yolo")] = True,
    exit_immediately: Annotated[bool, typer.Option("--exit-immediately/--no-exit-immediately")] = True,
    run_workers: Annotated[int, typer.Option("--run-workers")] = 6,
    skip_existing: Annotated[bool, typer.Option("--skip-existing/--redo-existing")] = True,
    continue_on_error: Annotated[bool, typer.Option("--continue-on-error/--stop-on-error")] = True,
    dry_run: Annotated[bool, typer.Option()] = False,
) -> None:
    """Run local Terminal-Bench images with the same tool-reuse harness as SWE-bench."""
    config = SwebenchBatchRunConfig(
        instances_file=instances_file,
        subset="terminalbench",
        split="local",
        runs_dir=runs_dir,
        run_id_prefix=run_id_prefix,
        swebench_config=tb_config,
        tool_reuse_config=tool_reuse_config,
        model=model,
        api_base=api_base,
        api_key=api_key,
        cost_tracking=cost_tracking,
        cost_limit=cost_limit,
        step_limit=step_limit,
        reusable_tools=reusable_tools,
        extra_configs=tuple(extra_config or ()),
        yolo=yolo,
        exit_immediately=exit_immediately,
        pre_pull=False,
        run_workers=run_workers,
        docker_image_prefix="",
        skip_existing=skip_existing,
        continue_on_error=continue_on_error,
        dry_run=dry_run,
        instances_catalog=catalog,
    )
    try:
        summary = run_swebench_batch_config(config)
    except (RuntimeError, ValueError) as exc:
        typer.secho(str(exc), err=True, fg=typer.colors.RED)
        raise typer.Exit(code=1) from exc
    typer.echo(json.dumps(summary, indent=2, sort_keys=True))
