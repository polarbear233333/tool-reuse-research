from tool_reuse.mini_swe_agent.swebench import patch_swebench_environment_factory


def main() -> None:
    patch_swebench_environment_factory()

    from minisweagent.run.benchmarks.swebench_single import app

    app()


if __name__ == "__main__":
    main()
