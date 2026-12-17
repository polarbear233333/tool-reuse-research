"""Run one Terminal-Bench task from a local instance catalog."""

from pathlib import Path
import json

import typer

from minisweagent.agents import get_agent
from minisweagent.config import get_config_from_spec
from minisweagent.models import get_model
from minisweagent.utils.serialize import UNSET, recursive_merge

from tool_reuse.mini_swe_agent.swebench import patch_swebench_environment_factory

app = typer.Typer(add_completion=False)


def load_local_instances(path: Path) -> dict[str, dict]:
    instances: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if not item or item.startswith("#"):
            continue
        row = json.loads(item)
        instance_id = str(row.get("instance_id", "")).strip()
        if instance_id:
            instances[instance_id] = row
    if not instances:
        raise ValueError(f"No instances found in {path}")
    return instances


@app.command()
def main(
    instances_file: Path = typer.Option(..., "--instances-file"),
    instance: str = typer.Option(..., "--instance"),
    yolo: bool = typer.Option(False, "--yolo"),
    cost_limit: float | None = typer.Option(None, "--cost-limit"),
    config_spec: list[str] = typer.Option(..., "--config", "-c"),
    exit_immediately: bool = typer.Option(False, "--exit-immediately"),
    output: Path | None = typer.Option(None, "--output"),
) -> None:
    patch_swebench_environment_factory()
    from minisweagent.run.benchmarks import swebench as upstream_swebench

    instances = load_local_instances(instances_file)
    if instance not in instances:
        raise typer.BadParameter(f"Unknown instance {instance}")
    row = instances[instance]

    configs = [get_config_from_spec(spec) for spec in config_spec]
    configs.append(
        {
            "agent": {
                "mode": "yolo" if yolo else UNSET,
                "cost_limit": cost_limit if cost_limit is not None else UNSET,
                "confirm_exit": False if exit_immediately else UNSET,
                "output_path": output or UNSET,
            },
            "environment": {
                "tool_reuse_docker_image_prefix": "",
            },
        }
    )
    config = recursive_merge(*configs)
    env = upstream_swebench.get_sb_environment(config, row)
    agent = get_agent(
        get_model(config=config.get("model", {})),
        env,
        config.get("agent", {}),
        default_type="interactive",
    )
    agent.run(row["problem_statement"])


if __name__ == "__main__":
    app()
