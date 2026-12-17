import json

from typer.testing import CliRunner

from tool_reuse import __version__
from tool_reuse.cli import app


runner = CliRunner()


def test_doctor_command() -> None:
    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == 0
    assert "tool-reuse OK" in result.stdout


def test_batch_command_is_registered() -> None:
    result = runner.invoke(app, ["run-swebench-batch", "--help"])

    assert result.exit_code == 0
    assert "instances-file" in result.stdout
    assert "prepull-workers" in result.stdout


def test_eval_commands_are_registered() -> None:
    for command, expected in [
        ("extract-predictions", "run-id-prefix"),
        ("eval-swebench", "predictions-path"),
        ("quality", "run-id-prefix"),
        ("validate-scope-annotations", "annotations"),
        ("analyze-scope", "annotations"),
        ("build-transfer-exposures", "annotated-tools"),
    ]:
        result = runner.invoke(app, [command, "--help"])

        assert result.exit_code == 0
        assert expected in result.stdout


def test_version_option() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert __version__ in result.stdout


def test_register_and_validate_commands(tool_record_factory, tmp_path) -> None:
    input_path = tmp_path / "record.json"
    output_path = tmp_path / "tools.jsonl"
    input_path.write_text(tool_record_factory().model_dump_json(), encoding="utf-8")

    register_result = runner.invoke(
        app,
        ["register", "--input", str(input_path), "--output", str(output_path)],
    )
    validate_result = runner.invoke(app, ["validate", str(output_path)])

    assert register_result.exit_code == 0
    assert "registered 1 tool record" in register_result.stdout
    assert validate_result.exit_code == 0
    assert "valid tool records: 1" in validate_result.stdout


def test_register_rejects_invalid_json(tmp_path) -> None:
    input_path = tmp_path / "record.json"
    output_path = tmp_path / "tools.jsonl"
    input_path.write_text('{"tool_name": "missing required fields"}', encoding="utf-8")

    result = runner.invoke(
        app,
        ["register", "--input", str(input_path), "--output", str(output_path)],
    )

    assert result.exit_code == 1
    assert "Invalid tool record" in result.stderr


def test_validate_rejects_invalid_jsonl(tmp_path) -> None:
    path = tmp_path / "tools.jsonl"
    path.write_text('{"tool_name": "missing required fields"}\n', encoding="utf-8")

    result = runner.invoke(app, ["validate", str(path)])

    assert result.exit_code == 1
    assert "tools.jsonl:1" in result.stderr


def test_validate_scope_annotations_command(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    tools_path.write_text(
        '{"task_id": "a", "tool_name": "tool_a", "self_labeled_scope": "issue"}\n',
        encoding="utf-8",
    )
    annotations_path.write_text(
        (
            '{"task_id": "a", "tool_name": "tool_a", "reference_scope": "repo", '
            '"tool_type": "repo_probe", "exclude_reason": null, "reason": "Repo probe."}\n'
        ),
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "validate-scope-annotations",
            "--annotations",
            str(annotations_path),
            "--tools",
            str(tools_path),
        ],
    )

    assert result.exit_code == 0
    assert '"analyzable_count": 1' in result.stdout


def test_analyze_scope_command_writes_summary(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    output_path = tmp_path / "scope-summary.json"
    tools_path.write_text(
        '{"task_id": "a", "tool_name": "tool_a", "self_labeled_scope": "issue"}\n',
        encoding="utf-8",
    )
    annotations_path.write_text(
        (
            '{"task_id": "a", "tool_name": "tool_a", "reference_scope": "repo", '
            '"tool_type": "repo_probe", "exclude_reason": null, "reason": "Repo probe."}\n'
        ),
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "analyze-scope",
            "--annotations",
            str(annotations_path),
            "--tools",
            str(tools_path),
            "--output",
            str(output_path),
        ],
    )

    assert result.exit_code == 0
    assert '"under_generalized": 1' in result.stdout
    assert json.loads(output_path.read_text(encoding="utf-8"))["under_generalization_rate"] == 1.0


def test_validate_scope_annotations_command_rejects_invalid_annotation(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    tools_path.write_text(
        '{"task_id": "a", "tool_name": "tool_a", "self_labeled_scope": "issue"}\n',
        encoding="utf-8",
    )
    annotations_path.write_text(
        (
            '{"task_id": "missing", "tool_name": "missing_tool", "reference_scope": "issue", '
            '"tool_type": "issue_repro", "exclude_reason": null, "reason": "Missing join."}\n'
        ),
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        [
            "validate-scope-annotations",
            "--annotations",
            str(annotations_path),
            "--tools",
            str(tools_path),
        ],
    )

    assert result.exit_code == 1
    assert "no matching tool row" in result.stderr


def test_build_transfer_exposures_command_writes_output(tmp_path) -> None:
    annotated = tmp_path / "annotated.jsonl"
    quality = tmp_path / "quality.jsonl"
    targets = tmp_path / "targets.txt"
    output = tmp_path / "transfer-exposures.jsonl"
    summary = tmp_path / "summary.json"
    annotated.write_text(
        "\n".join(
            [
                json.dumps(_transfer_annotated_tool("repo__a", "probe_a")),
                json.dumps(_transfer_annotated_tool("repo__b", "probe_b")),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    quality.write_text(
        "\n".join(
            [
                json.dumps(_transfer_quality_row("repo__a", "probe_a")),
                json.dumps(_transfer_quality_row("repo__b", "probe_b")),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    targets.write_text("repo__a\nrepo__b\n", encoding="utf-8")

    result = runner.invoke(
        app,
        [
            "build-transfer-exposures",
            "--annotated-tools",
            str(annotated),
            "--quality",
            str(quality),
            "--targets",
            str(targets),
            "--output",
            str(output),
            "--summary",
            str(summary),
        ],
    )

    assert result.exit_code == 0
    assert '"exposure_count": 2' in result.stdout
    assert output.read_text(encoding="utf-8").count("\n") == 2
    assert json.loads(summary.read_text(encoding="utf-8"))["exposed_target_count"] == 2


def _transfer_annotated_tool(task_id: str, tool_name: str) -> dict[str, object]:
    return {
        "task_id": task_id,
        "repo": "org/repo",
        "tool_name": tool_name,
        "description": f"Run {tool_name}.",
        "code": f"print('{tool_name}')",
        "source_self_labeled_scope": "issue",
        "expected_outputs": f"{tool_name} output",
        "reference_scope": "repo",
    }


def _transfer_quality_row(task_id: str, tool_name: str) -> dict[str, object]:
    return {
        "task_id": task_id,
        "repo": "org/repo",
        "tool_name": tool_name,
        "quality_label": "good",
        "side_effects": "read_only",
    }
