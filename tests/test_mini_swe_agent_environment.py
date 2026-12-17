import json
from pathlib import Path
import sys
import types
from types import SimpleNamespace

try:
    from minisweagent.environments.docker import DockerEnvironment
except ModuleNotFoundError:
    minisweagent_module = types.ModuleType("minisweagent")
    environments_module = types.ModuleType("minisweagent.environments")
    docker_module = types.ModuleType("minisweagent.environments.docker")

    class DockerEnvironmentConfig:
        pass

    class DockerEnvironment:
        def execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict:
            return {"output": "", "returncode": 0, "exception_info": ""}

    docker_module.DockerEnvironment = DockerEnvironment
    docker_module.DockerEnvironmentConfig = DockerEnvironmentConfig
    sys.modules["minisweagent"] = minisweagent_module
    sys.modules["minisweagent.environments"] = environments_module
    sys.modules["minisweagent.environments.docker"] = docker_module

from tool_reuse.mini_swe_agent.environment import FINAL_GATE_MESSAGE, ToolReuseDockerEnvironment
from tool_reuse.registry import load_tool_records, load_tool_registration_skips
from tool_reuse.schema import ReusableToolExposure


def make_environment(tmp_path: Path) -> ToolReuseDockerEnvironment:
    env = ToolReuseDockerEnvironment.__new__(ToolReuseDockerEnvironment)
    env.config = SimpleNamespace(
        tool_reuse_output_path=str(tmp_path / "tools.jsonl"),
        tool_reuse_skip_output_path=str(tmp_path / "tool_registration_skips.jsonl"),
        tool_reuse_command_name="register_tool",
        tool_reuse_skip_command_name="skip_tool_registration",
        tool_reuse_task_id="marshmallow-code__marshmallow-1343",
        tool_reuse_repo="marshmallow-code/marshmallow",
    )
    return env


def test_environment_registers_tool_without_docker(tmp_path: Path, tool_draft_factory) -> None:
    env = make_environment(tmp_path)
    payload = tool_draft_factory(tool_name="reproduce_bug").model_dump_json()

    result = env.execute({"command": f"register_tool <<'EOF'\n{payload}\nEOF"})

    assert result["returncode"] == 0
    record = load_tool_records(Path(env.config.tool_reuse_output_path))[0]
    assert record.tool_name == "reproduce_bug"
    assert record.task_id == "marshmallow-code__marshmallow-1343"


def test_environment_records_skip_without_docker(tmp_path: Path, tool_registration_skip_draft_factory) -> None:
    env = make_environment(tmp_path)
    payload = tool_registration_skip_draft_factory(reason="Only plain file views were used.").model_dump_json()

    result = env.execute({"command": f"skip_tool_registration <<'EOF'\n{payload}\nEOF"})

    assert result["returncode"] == 0
    record = load_tool_registration_skips(Path(env.config.tool_reuse_skip_output_path))[0]
    assert record.reason == "Only plain file views were used."
    assert record.repo == "marshmallow-code/marshmallow"


def test_environment_blocks_final_submit_when_no_tool_or_skip(tmp_path: Path) -> None:
    env = make_environment(tmp_path)

    result = env.execute({"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt"})

    assert result["returncode"] == 1
    assert result["output"] == FINAL_GATE_MESSAGE
    assert result["extra"]["tool_reuse"]["final_gate_blocked"] is True


def test_environment_allows_final_submit_after_tool(monkeypatch, tmp_path: Path, tool_record_factory) -> None:
    env = make_environment(tmp_path)
    Path(env.config.tool_reuse_output_path).write_text(tool_record_factory().model_dump_json() + "\n", encoding="utf-8")

    def fake_parent_execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict:
        return {"output": "submitted\n", "returncode": 0, "exception_info": ""}

    monkeypatch.setattr(DockerEnvironment, "execute", fake_parent_execute)

    result = env.execute({"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt"})

    assert result["output"] == "submitted\n"


def test_environment_allows_final_submit_after_skip(
    monkeypatch,
    tmp_path: Path,
    tool_registration_skip_record_factory,
) -> None:
    env = make_environment(tmp_path)
    Path(env.config.tool_reuse_skip_output_path).write_text(
        tool_registration_skip_record_factory().model_dump_json() + "\n",
        encoding="utf-8",
    )

    def fake_parent_execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict:
        return {"output": "submitted\n", "returncode": 0, "exception_info": ""}

    monkeypatch.setattr(DockerEnvironment, "execute", fake_parent_execute)

    result = env.execute({"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt"})

    assert result["output"] == "submitted\n"


def test_environment_rejects_invalid_skip_json(tmp_path: Path) -> None:
    env = make_environment(tmp_path)

    result = env.execute({"command": "skip_tool_registration <<'EOF'\n{\"reason\": \"missing bool\"}\nEOF"})

    assert result["returncode"] == 1
    assert "skip_tool_registration failed" in result["output"]


def test_environment_lists_only_exposed_reusable_tools(tmp_path: Path) -> None:
    env = make_environment(tmp_path)
    exposure_path = tmp_path / "exposures.jsonl"
    exposure_path.write_text(
        _exposure(tool_id="matching_tool").model_dump_json()
        + "\n"
        + _exposure(tool_id="other_task_tool", expose_to_task_id="other-task").model_dump_json()
        + "\n",
        encoding="utf-8",
    )
    env.config.tool_reuse_exposure_path = str(exposure_path)

    result = env.execute({"command": "list_reusable_tools"})

    assert result["returncode"] == 0
    payload = json.loads(result["output"])
    assert [tool["tool_id"] for tool in payload["tools"]] == ["matching_tool"]
    assert set(payload["tools"][0]) == {"tool_id", "name", "what_it_does", "args", "expected_output"}
    assert "source_self_labeled_scope" not in result["output"]
    assert "reference_scope" not in result["output"]
    assert "reuse_mode" not in result["output"]
    assert "command_template" not in result["output"]


def test_environment_list_reusable_tools_without_pool_is_empty(tmp_path: Path) -> None:
    env = make_environment(tmp_path)

    result = env.execute({"command": "list_reusable_tools"})

    assert result["returncode"] == 0
    payload = json.loads(result["output"])
    assert payload["tools"] == []
    assert payload["message"] == "No reusable tools are configured for this run."


def test_environment_runs_reusable_tool_and_logs_invocation(monkeypatch, tmp_path: Path) -> None:
    env = make_environment(tmp_path)
    exposure_path = tmp_path / "exposures.jsonl"
    exposure_path.write_text(_exposure(command_template="python probe.py --target {target}").model_dump_json() + "\n")
    invocation_log_path = tmp_path / "tool_invocations.jsonl"
    env.config.tool_reuse_exposure_path = str(exposure_path)
    env.config.tool_reuse_invocation_log_path = str(invocation_log_path)

    def fake_parent_execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict:
        assert action["command"] == "python probe.py --target tests/test_schema.py"
        assert timeout == 30
        return {"output": "probe ok\n", "returncode": 0, "exception_info": ""}

    monkeypatch.setattr(DockerEnvironment, "execute", fake_parent_execute)

    result = env.execute(
        {
            "command": "run_reusable_tool <<'EOF'\n"
            "{\"tool_id\": \"matching_tool\", \"args\": {\"target\": \"tests/test_schema.py\"}}\n"
            "EOF"
        }
    )

    assert result["returncode"] == 0
    assert "probe ok" in result["output"]
    log = json.loads(invocation_log_path.read_text(encoding="utf-8").strip())
    assert log["tool_id"] == "matching_tool"
    assert log["rendered_command"] == "python probe.py --target tests/test_schema.py"
    assert log["source_self_labeled_scope"] == "issue"
    assert log["reference_scope"] == "repo"
    assert log["reuse_mode"] == "raw_reuse"


def test_environment_rejects_unexposed_reusable_tool(tmp_path: Path) -> None:
    env = make_environment(tmp_path)
    exposure_path = tmp_path / "exposures.jsonl"
    exposure_path.write_text(_exposure(tool_id="matching_tool").model_dump_json() + "\n", encoding="utf-8")
    env.config.tool_reuse_exposure_path = str(exposure_path)

    result = env.execute(
        {
            "command": "run_reusable_tool <<'EOF'\n"
            "{\"tool_id\": \"missing_tool\", \"args\": {\"target\": \"tests/test_schema.py\"}}\n"
            "EOF"
        }
    )

    assert result["returncode"] == 1
    assert "Tool is not exposed to this task: missing_tool" in result["output"]


def test_environment_separates_stderr_without_changing_probe_returncode(monkeypatch, tmp_path: Path) -> None:
    env = make_environment(tmp_path)
    exposure_path = tmp_path / "exposures.jsonl"
    exposure_path.write_text(_exposure(command_template="python probe.py {target}").model_dump_json() + "\n")
    env.config.tool_reuse_exposure_path = str(exposure_path)
    env.config.tool_reuse_invocation_log_path = str(tmp_path / "tool_invocations.jsonl")
    env.config.tool_reuse_separate_stderr = True
    commands = []

    def fake_parent_execute(self, action: dict, cwd: str = "", *, timeout: int | None = None) -> dict:
        commands.append(action["command"])
        if len(commands) == 1:
            assert "python probe.py tests/test_schema.py" in action["command"]
            assert "2>/tmp/tool-reuse-" in action["command"]
            return {"output": '{"observations":[]}\n', "returncode": 7, "exception_info": ""}
        return {"output": "DeprecationWarning: retained for audit\n", "returncode": 0, "exception_info": ""}

    monkeypatch.setattr(DockerEnvironment, "execute", fake_parent_execute)
    result = env.execute({"command": 'run_reusable_tool <<\'EOF\'\n{"tool_id":"matching_tool","args":{"target":"tests/test_schema.py"}}\nEOF'})
    assert result["returncode"] == 7
    assert "DeprecationWarning" not in result["output"]
    assert result["extra"]["tool_reuse"]["runtime_seconds"] >= 0
    stderr = json.loads((tmp_path / "tool_stderr.jsonl").read_text())
    assert stderr["stderr"] == "DeprecationWarning: retained for audit\n"
    invocation = json.loads((tmp_path / "tool_invocations.jsonl").read_text())
    assert invocation["returncode"] == 7
    assert invocation["rendered_command"] == "python probe.py tests/test_schema.py"


def _exposure(**overrides: object) -> ReusableToolExposure:
    data = {
        "tool_id": "matching_tool",
        "name": "Run probe",
        "what_it_does": "Runs a focused probe.",
        "args": ["target"],
        "expected_output": "Probe output.",
        "command_template": "python probe.py --target {target}",
        "timeout_seconds": 30,
        "expose_to_task_id": "marshmallow-code__marshmallow-1343",
        "source_task_id": "marshmallow-code__marshmallow-1000",
        "source_repo": "marshmallow-code/marshmallow",
        "source_self_labeled_scope": "issue",
        "reference_scope": "repo",
        "reuse_mode": "raw_reuse",
        "notes": "Phase 7 candidate.",
    }
    data.update(overrides)
    return ReusableToolExposure.model_validate(data)
