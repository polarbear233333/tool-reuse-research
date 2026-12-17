import json
import re
import sys
from pathlib import Path
import subprocess

from tool_reuse.mini_swe_agent.runs import (
    DEFAULT_PULL_TIMEOUT,
    INTERRUPTED_RETURN_CODE,
    DEFAULT_TOOL_REUSE_CONFIG,
    SwebenchSingleRunConfig,
    prepare_swebench_single_run,
    redacted_command,
    run_prepared_swebench_single,
)


def test_prepare_swebench_single_run_groups_artifacts(tmp_path: Path) -> None:
    config = SwebenchSingleRunConfig(
        instance="0",
        api_key="secret-key",
        step_limit=2,
        extra_configs=("agent.mode=test",),
    )

    prepared = prepare_swebench_single_run(config, runs_dir=tmp_path, run_id="smoke")

    assert prepared.run_dir == tmp_path / "smoke"
    assert prepared.trajectory_path == prepared.run_dir / "trajectory.json"
    assert prepared.tools_path == prepared.run_dir / "tools.jsonl"
    assert prepared.skips_path == prepared.run_dir / "tool_registration_skips.jsonl"
    assert prepared.tool_invocations_path == prepared.run_dir / "tool_invocations.jsonl"
    assert prepared.metadata_path == prepared.run_dir / "run.json"
    assert prepared.command[:3] == [
        sys.executable,
        "-m",
        "tool_reuse.mini_swe_agent.swebench_single",
    ]
    assert f"environment.tool_reuse_output_path={prepared.tools_path.as_posix()}" in prepared.command
    assert f"environment.tool_reuse_skip_output_path={prepared.skips_path.as_posix()}" in prepared.command
    assert f"environment.tool_reuse_invocation_log_path={prepared.tool_invocations_path.as_posix()}" in prepared.command
    assert f"agent.step_limit={config.step_limit}" in prepared.command
    assert f"environment.pull_timeout={DEFAULT_PULL_TIMEOUT}" in prepared.command
    assert "agent.mode=test" in prepared.command
    assert prepared.command[-2:] == ["--output", prepared.trajectory_path.as_posix()]


def test_prepare_swebench_single_run_accepts_reusable_tools(tmp_path: Path) -> None:
    exposure_path = tmp_path / "exposures.jsonl"
    exposure_path.write_text("", encoding="utf-8")
    config = SwebenchSingleRunConfig(reusable_tools=exposure_path)

    prepared = prepare_swebench_single_run(config, runs_dir=tmp_path, run_id="with-reuse")

    assert f"environment.tool_reuse_exposure_path={exposure_path.as_posix()}" in prepared.command


def test_redacted_command_hides_api_key() -> None:
    command = [
        "--config",
        "model.model_kwargs.api_key=secret-key",
        "--config",
        "model.model_name=openai/gpt-5-mini",
    ]

    assert redacted_command(command) == [
        "--config",
        "model.model_kwargs.api_key=<redacted>",
        "--config",
        "model.model_name=openai/gpt-5-mini",
    ]


def test_cli_run_swebench_single_dry_run(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from tool_reuse.cli import app

    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "run-swebench-single",
            "--runs-dir",
            str(tmp_path),
            "--run-id",
            "smoke",
            "--step-limit",
            "2",
            "--api-key",
            "secret-key",
            "--config",
            "agent.mode=test",
            "--dry-run",
        ],
    )

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["run_id"] == "smoke"
    assert payload["status"] == "dry_run"
    assert payload["trajectory_path"] == (tmp_path / "smoke" / "trajectory.json").as_posix()
    assert payload["tools_path"] == (tmp_path / "smoke" / "tools.jsonl").as_posix()
    assert payload["tool_registration_skips_path"] == (
        tmp_path / "smoke" / "tool_registration_skips.jsonl"
    ).as_posix()
    assert payload["tool_invocations_path"] == (tmp_path / "smoke" / "tool_invocations.jsonl").as_posix()
    assert payload["reusable_tools_path"] is None
    assert payload["tool_record_count"] == 0
    assert payload["tool_skip_count"] == 0
    assert payload["tool_invocation_count"] == 0
    assert payload["has_tool_records"] is False
    assert payload["has_tool_skip"] is False
    assert "model.model_kwargs.api_key=<redacted>" in payload["command"]
    assert "agent.step_limit=2" in payload["command"]
    assert "agent.mode=test" in payload["command"]
    assert not (tmp_path / "smoke").exists()


def test_cli_run_swebench_single_dry_run_with_reusable_tools(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from tool_reuse.cli import app

    exposure_path = tmp_path / "exposures.jsonl"
    exposure_path.write_text("", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(
        app,
        [
            "run-swebench-single",
            "--runs-dir",
            str(tmp_path),
            "--run-id",
            "with-reuse",
            "--reusable-tools",
            str(exposure_path),
            "--dry-run",
        ],
    )

    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["reusable_tools_path"] == exposure_path.as_posix()
    assert f"environment.tool_reuse_exposure_path={exposure_path.as_posix()}" in payload["command"]


def test_run_prepared_swebench_single_writes_completed_metadata(monkeypatch, tmp_path: Path) -> None:
    class CompletedProcess:
        def wait(self) -> int:
            return 0

        def poll(self) -> int:
            return 0

    monkeypatch.setattr(subprocess, "Popen", lambda command, env: CompletedProcess())
    prepared = prepare_swebench_single_run(SwebenchSingleRunConfig(), runs_dir=tmp_path, run_id="done")

    returncode = run_prepared_swebench_single(prepared)

    metadata = json.loads(prepared.metadata_path.read_text(encoding="utf-8"))
    assert returncode == 0
    assert metadata["status"] == "completed"
    assert metadata["returncode"] == 0
    assert metadata["tool_record_count"] == 0
    assert metadata["tool_skip_count"] == 0
    assert metadata["tool_invocation_count"] == 0
    assert metadata["has_tool_records"] is False
    assert metadata["has_tool_skip"] is False
    assert metadata["agent_exit_status"] is None
    assert metadata["has_submission"] is False
    assert prepared.tools_path.exists()
    assert prepared.skips_path.exists()
    assert prepared.tool_invocations_path.exists()


def test_run_prepared_swebench_single_records_agent_submission_status(monkeypatch, tmp_path: Path) -> None:
    class SubmittingProcess:
        def wait(self) -> int:
            prepared.trajectory_path.write_text(
                json.dumps({"info": {"exit_status": "Submitted", "submission": "diff --git a/a b/a"}}),
                encoding="utf-8",
            )
            return 0

        def poll(self) -> int:
            return 0

    monkeypatch.setattr(subprocess, "Popen", lambda command, env: SubmittingProcess())
    prepared = prepare_swebench_single_run(SwebenchSingleRunConfig(), runs_dir=tmp_path, run_id="submitted")

    returncode = run_prepared_swebench_single(prepared)

    metadata = json.loads(prepared.metadata_path.read_text(encoding="utf-8"))
    assert returncode == 0
    assert metadata["status"] == "completed"
    assert metadata["agent_exit_status"] == "Submitted"
    assert metadata["has_submission"] is True


def test_run_prepared_swebench_single_counts_registered_tools(monkeypatch, tmp_path: Path) -> None:
    class RegisteringProcess:
        def wait(self) -> int:
            prepared.tools_path.write_text('{"tool_name": "find_tests"}\n\n', encoding="utf-8")
            return 0

        def poll(self) -> int:
            return 0

    monkeypatch.setattr(subprocess, "Popen", lambda command, env: RegisteringProcess())
    prepared = prepare_swebench_single_run(SwebenchSingleRunConfig(), runs_dir=tmp_path, run_id="with-tools")

    returncode = run_prepared_swebench_single(prepared)

    metadata = json.loads(prepared.metadata_path.read_text(encoding="utf-8"))
    assert returncode == 0
    assert metadata["tool_record_count"] == 1
    assert metadata["has_tool_records"] is True
    assert metadata["tool_skip_count"] == 0
    assert metadata["tool_invocation_count"] == 0
    assert metadata["has_tool_skip"] is False


def test_run_prepared_swebench_single_counts_tool_registration_skips(monkeypatch, tmp_path: Path) -> None:
    class SkippingProcess:
        def wait(self) -> int:
            prepared.skips_path.write_text('{"reason": "No helper was used."}\n\n', encoding="utf-8")
            return 0

        def poll(self) -> int:
            return 0

    monkeypatch.setattr(subprocess, "Popen", lambda command, env: SkippingProcess())
    prepared = prepare_swebench_single_run(SwebenchSingleRunConfig(), runs_dir=tmp_path, run_id="with-skip")

    returncode = run_prepared_swebench_single(prepared)

    metadata = json.loads(prepared.metadata_path.read_text(encoding="utf-8"))
    assert returncode == 0
    assert metadata["tool_record_count"] == 0
    assert metadata["has_tool_records"] is False
    assert metadata["tool_skip_count"] == 1
    assert metadata["tool_invocation_count"] == 0
    assert metadata["has_tool_skip"] is True


def test_run_prepared_swebench_single_marks_keyboard_interrupt(monkeypatch, tmp_path: Path) -> None:
    class InterruptingProcess:
        def __init__(self) -> None:
            self.returncode = None
            self.terminated = False
            self.killed = False

        def wait(self, timeout: int | None = None) -> int:
            if timeout is None:
                raise KeyboardInterrupt
            self.returncode = -15
            return self.returncode

        def poll(self) -> int | None:
            return self.returncode

        def terminate(self) -> None:
            self.terminated = True

        def kill(self) -> None:
            self.killed = True

    process = InterruptingProcess()
    monkeypatch.setattr(subprocess, "Popen", lambda command, env: process)
    prepared = prepare_swebench_single_run(SwebenchSingleRunConfig(), runs_dir=tmp_path, run_id="stopped")

    returncode = run_prepared_swebench_single(prepared)

    metadata = json.loads(prepared.metadata_path.read_text(encoding="utf-8"))
    assert returncode == INTERRUPTED_RETURN_CODE
    assert metadata["status"] == "interrupted"
    assert metadata["returncode"] == INTERRUPTED_RETURN_CODE
    assert metadata["error"] == "keyboard interrupt"
    assert process.terminated
    assert not process.killed


def test_default_tool_reuse_prompt_requires_audit_or_skip() -> None:
    agent_source = Path("src/tool_reuse/mini_swe_agent/agent.py").read_text(encoding="utf-8")

    assert "temporary snippet or command sequence" in agent_source
    assert "Tool Registration Audit" in agent_source
    assert "skip_tool_registration" in agent_source
    assert "Skipping is normal" not in agent_source
    from tool_reuse.mini_swe_agent.agent import (
        DEFAULT_TOOL_REUSE_PROMPT_ADDENDUM,
        ToolReuseAgentConfig,
    )

    assert "list_reusable_tools" not in DEFAULT_TOOL_REUSE_PROMPT_ADDENDUM
    assert ToolReuseAgentConfig(system_template="", instance_template="").auto_list_reusable_tools is False
    assert "run_reusable_tool" not in agent_source
    assert "At the beginning of the task" not in agent_source
    assert "reproduction snippet, validation snippet" in agent_source
    assert "repo CLI command, or test command that helped solve the task" in agent_source
    assert "Temporary one-off scripts and inline snippets are valid tool candidates" in agent_source
    assert "Do not skip if you created or ran a temporary script" in agent_source
    assert "ordinary file viewing/search, direct source edits" in agent_source
    assert "commands that only edit source files" in agent_source
    assert "script content itself" in agent_source
    assert "Do not only write the command or file name" in agent_source
    assert "helper file whose content you cannot include" in agent_source
    assert "Do not invent a tool just to satisfy this instruction" in agent_source
    assert "Using a provided reusable tool does not replace the Tool Registration Audit" in agent_source
    assert not re.search(r'"task_id"\s*:', agent_source)
    assert not re.search(r'"repo"\s*:', agent_source)


def test_configured_tool_reuse_prompt_requires_audit_or_skip() -> None:
    prompt_path = Path(DEFAULT_TOOL_REUSE_CONFIG).with_name("tool_reuse_prompt.md")
    prompt = prompt_path.read_text(encoding="utf-8")

    assert "temporary snippet or command sequence" in prompt
    assert "Tool Registration Audit" in prompt
    assert "skip_tool_registration" in prompt
    assert "Skipping is normal" not in prompt
    assert "list_reusable_tools" not in prompt
    assert "run_reusable_tool" not in prompt
    assert "At the beginning of the task" not in prompt
    assert "reproduction snippet, validation snippet" in prompt
    assert "repo CLI command, or test command that helped solve the task" in prompt
    assert "Temporary one-off scripts and inline snippets are valid tool candidates" in prompt
    assert "Do not skip if you created or ran a temporary script" in prompt
    assert "ordinary file viewing/search, direct source edits" in prompt
    assert "commands that only edit source files" in prompt
    assert "script content itself" in prompt
    assert "Do not only write the command or file name" in prompt
    assert "helper file whose content you cannot include" in prompt
    assert "Do not invent a tool just to satisfy this instruction" in prompt
    assert "Using a provided reusable tool does not replace the Tool Registration Audit" in prompt
    assert not re.search(r'"task_id"\s*:', prompt)
    assert not re.search(r'"repo"\s*:', prompt)


def test_tool_reuse_swebench_config_requires_reusable_tool_first_action() -> None:
    config_path = Path("configs/mini_swe_agent/swebench_tool_reuse.yaml")
    config = config_path.read_text(encoding="utf-8")

    assert "system_template" in config
    assert "instance_template" in config
    assert "first bash tool call MUST run exactly this command and nothing else" in config
    assert "Your first bash command for this task MUST be exactly" in config
    assert "list_reusable_tools" in config
    assert "Do not inspect files, search the repository" in config
    assert "Tool Decision:" in config
    assert "treat them as curated candidates for this task" in config
    assert "Run the most relevant listed tool before searching files" in config
    assert "Only skip running listed tools if every listed tool is clearly unrelated" in config
    assert "run_reusable_tool <<'EOF'" in config
    assert '{"tool_id": "<tool_id>", "args": {}}' in config
    assert "Do not modify provided reusable tool code" in config
    assert config.index("## Mandatory Reusable Tool Check") < config.index("## Recommended Workflow")


def test_transfer_tool_reuse_config_allows_skipping_listed_tools() -> None:
    config_path = Path("configs/mini_swe_agent/swebench_transfer_tool_reuse.yaml")
    config = config_path.read_text(encoding="utf-8")

    assert "system_template" in config
    assert "instance_template" in config
    assert "list_reusable_tools" in config
    assert "Tool Decision:" in config
    assert "same-repo reusable tools" in config
    assert "Skipping unrelated tools is acceptable" in config
    assert "Run a listed tool only if it appears relevant" in config
    assert "run the most relevant listed tool before" not in config
    assert "run_reusable_tool <<'EOF'" in config
    assert '{"tool_id": "<tool_id>", "args": {}}' in config
