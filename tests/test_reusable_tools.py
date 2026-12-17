import pytest

from tool_reuse.reusable_tools import (
    load_reusable_tool_exposures_for_task,
    render_command_template,
)
from tool_reuse.schema import ReusableToolExposure


def test_load_reusable_tool_exposures_for_task_filters_rows(tmp_path) -> None:
    path = tmp_path / "exposures.jsonl"
    first = _exposure(tool_id="tool_a", expose_to_task_id="task-a")
    second = _exposure(tool_id="tool_b", expose_to_task_id="task-b")
    path.write_text(first.model_dump_json() + "\n" + second.model_dump_json() + "\n", encoding="utf-8")

    rows = load_reusable_tool_exposures_for_task(path, "task-a")

    assert [row.tool_id for row in rows] == ["tool_a"]


def test_render_command_template_shell_quotes_args() -> None:
    row = _exposure(command_template="python run_probe.py --target {target}", args=["target"])

    command = render_command_template(row, {"target": "tests/test parser.py"})

    assert command == "python run_probe.py --target 'tests/test parser.py'"


def test_render_command_template_rejects_missing_args() -> None:
    row = _exposure(command_template="python run_probe.py --target {target}", args=["target"])

    with pytest.raises(ValueError, match="Missing required args: target"):
        render_command_template(row, {})


def test_render_command_template_rejects_undeclared_placeholders() -> None:
    row = _exposure(command_template="python run_probe.py --target {target} --mode {mode}", args=["target"])

    with pytest.raises(ValueError, match="placeholders not declared"):
        render_command_template(row, {"target": "tests/test_parser.py"})


def test_render_command_template_rejects_unused_declared_args() -> None:
    row = _exposure(command_template="python run_probe.py", args=["target"])

    with pytest.raises(ValueError, match="does not use declared args: target"):
        render_command_template(row, {"target": "tests/test_parser.py"})


def _exposure(**overrides) -> ReusableToolExposure:
    data = {
        "tool_id": "sqlfluff_l031_probe",
        "name": "Run SQLFluff rule probe",
        "what_it_does": "Runs a focused rule check.",
        "args": ["sql"],
        "expected_output": "Rule diagnostics.",
        "command_template": "python tools/run_l031.py --sql {sql}",
        "timeout_seconds": 30,
        "expose_to_task_id": "sqlfluff__sqlfluff-2000",
        "source_task_id": "sqlfluff__sqlfluff-1625",
        "source_repo": "sqlfluff/sqlfluff",
        "source_self_labeled_scope": "issue",
        "reference_scope": "repo",
        "reuse_mode": "raw_reuse",
        "notes": "Phase 7 candidate.",
    }
    data.update(overrides)
    return ReusableToolExposure.model_validate(data)
