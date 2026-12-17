from typing import Any

TOOL_REUSE_DOCKER_ENVIRONMENT = "tool_reuse.mini_swe_agent.environment.ToolReuseDockerEnvironment"
CONDITIONAL_DOCKER_ENVIRONMENT = (
    "tool_reuse.mini_swe_agent.conditional_contract_environment.ConditionalContractDockerEnvironment"
)
AUTONOMOUS_SEARCH_ENVIRONMENT = 'tool_reuse.mini_swe_agent.autonomous_search.AutonomousSearchEnvironment'
TOOL_REUSE_ENVIRONMENTS = (TOOL_REUSE_DOCKER_ENVIRONMENT, CONDITIONAL_DOCKER_ENVIRONMENT, AUTONOMOUS_SEARCH_ENVIRONMENT)


def get_tool_reuse_sb_environment(config: dict[str, Any], instance: dict[str, Any]):
    from minisweagent.run.benchmarks import swebench as upstream_swebench

    env_config = {**config.get("environment", {})}
    env_config["environment_class"] = env_config.get("environment_class", "docker")
    if env_config["environment_class"] in TOOL_REUSE_ENVIRONMENTS:
        env_config.update(tool_reuse_context_from_swebench_instance(instance))

    image_name = upstream_swebench.get_swebench_docker_image_name(instance)
    if env_config["environment_class"] in ["docker", "swerex_modal", *TOOL_REUSE_ENVIRONMENTS]:
        env_config["image"] = image_name
    elif env_config["environment_class"] in ["singularity", "contree"]:
        env_config["image"] = "docker://" + image_name

    env = upstream_swebench.get_environment(env_config)
    if startup_command := config.get("run", {}).get("env_startup_command"):
        from jinja2 import StrictUndefined, Template

        startup_command = Template(startup_command, undefined=StrictUndefined).render(**instance)
        out = env.execute({"command": startup_command})
        if out["returncode"] != 0:
            raise RuntimeError(f"Error executing startup command: {out}")
    return env


def tool_reuse_context_from_swebench_instance(instance: dict[str, Any]) -> dict[str, str]:
    context: dict[str, str] = {}
    task_id = _first_present(instance, "instance_id", "task_id", "id")
    repo = _first_present(instance, "repo", "repo_name")
    if task_id:
        context["tool_reuse_task_id"] = task_id
    if repo:
        context["tool_reuse_repo"] = repo
    return context


def _first_present(instance: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = instance.get(key)
        if value is not None and str(value).strip():
            return str(value)
    return ""


def patch_swebench_environment_factory() -> None:
    from minisweagent.run.benchmarks import swebench as upstream_swebench

    upstream_swebench.get_sb_environment = get_tool_reuse_sb_environment

    try:
        from minisweagent.run.benchmarks import swebench_single as upstream_swebench_single
    except ImportError:
        return
    upstream_swebench_single.get_sb_environment = get_tool_reuse_sb_environment
