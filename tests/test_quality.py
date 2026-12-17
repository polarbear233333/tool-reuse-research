import json

from tool_reuse.quality import assess_tool_quality, write_tool_quality_report
from tool_reuse.schema import SideEffect


def test_good_reproduction_snippet_is_good(tool_record_factory) -> None:
    tool = tool_record_factory(
        tool_name="reproduce_bug",
        description="Reproduce and validate the failing behavior.",
        code="print('repro')",
        side_effects=SideEffect.READ_ONLY,
    )

    row = assess_tool_quality(
        tool,
        run_id="run",
        run_status="completed",
        agent_exit_status="Submitted",
        has_submission=True,
    )

    assert row["quality_label"] == "good"
    assert row["flags"] == ["repro_or_validation_like"]


def test_patch_script_is_bad(tool_record_factory) -> None:
    tool = tool_record_factory(
        tool_name="patch_rule",
        description="Patch the rule by replacing the return statement.",
        code="from pathlib import Path\np=Path('src/pkg/rule.py')\ns=p.read_text()\np.write_text(s.replace('old','new'))",
        expected_outputs="Updates rule.py",
        reuse_rationale="Can reapply the same fix.",
        side_effects=SideEffect.WRITES_FILES,
    )

    row = assess_tool_quality(
        tool,
        run_id="run",
        run_status="completed",
        agent_exit_status="Submitted",
        has_submission=True,
    )

    assert row["quality_label"] == "bad"
    assert "patch_like" in row["flags"]
    assert "writes_files" in row["flags"]


def test_external_helper_reference_is_bad(tool_record_factory) -> None:
    tool = tool_record_factory(
        tool_name="reproduce_issue",
        description="Reproduce the issue.",
        code="python3 reproduce.py",
    )

    row = assess_tool_quality(
        tool,
        run_id="run",
        run_status="completed",
        agent_exit_status="Submitted",
        has_submission=True,
    )

    assert row["quality_label"] == "bad"
    assert "command_only" in row["flags"]
    assert "external_helper_reference" in row["flags"]


def test_python_syntax_error_is_bad(tool_record_factory) -> None:
    tool = tool_record_factory(
        tool_name="verify_bug",
        description="Verify the issue.",
        code="print('unterminated)",
        language="python",
    )

    row = assess_tool_quality(
        tool,
        run_id="run",
        run_status="completed",
        agent_exit_status="Submitted",
        has_submission=True,
    )

    assert row["quality_label"] == "bad"
    assert "python_syntax_error" in row["flags"]


def test_writes_files_non_patch_is_usable_with_caution(tool_record_factory) -> None:
    tool = tool_record_factory(
        tool_name="namespace_package_reproducer",
        description="Creates a temporary namespace package and validates import behavior.",
        code="import tempfile\nfrom pathlib import Path\nroot = Path(tempfile.mkdtemp())\n(root / 'pkg').mkdir()\nprint(root)",
        side_effects=SideEffect.WRITES_FILES,
    )

    row = assess_tool_quality(
        tool,
        run_id="run",
        run_status="completed",
        agent_exit_status="Submitted",
        has_submission=True,
    )

    assert row["quality_label"] == "usable_with_caution"
    assert "writes_files" in row["flags"]


def test_quality_report_counts_runs_and_labels(tool_record_factory, tmp_path) -> None:
    runs_dir = tmp_path / "runs"
    good = runs_dir / "pilot-001-a__a-1"
    empty = runs_dir / "pilot-002-a__a-2"
    good.mkdir(parents=True)
    empty.mkdir(parents=True)
    (good / "run.json").write_text(json.dumps({"status": "completed"}), encoding="utf-8")
    (good / "trajectory.json").write_text(
        json.dumps({"info": {"exit_status": "Submitted", "submission": "diff"}}),
        encoding="utf-8",
    )
    (good / "tools.jsonl").write_text(
        tool_record_factory(tool_name="reproduce_bug", description="Reproduce and validate.").model_dump_json() + "\n",
        encoding="utf-8",
    )
    (empty / "run.json").write_text(json.dumps({"status": "completed"}), encoding="utf-8")
    (empty / "trajectory.json").write_text(
        json.dumps({"info": {"exit_status": "LimitsExceeded", "submission": ""}}),
        encoding="utf-8",
    )
    output = tmp_path / "quality.jsonl"
    summary_path = tmp_path / "summary.json"

    summary = write_tool_quality_report(
        runs_dir=runs_dir,
        run_id_prefix="pilot",
        output_path=output,
        summary_path=summary_path,
    )

    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["quality_label"] == "good"
    assert summary["counts"] == {"quality_good": 1, "runs_with_no_tool_or_skip": 1}
    assert summary["registered_run_count"] == 1
    assert summary["registered_tool_count"] == 1
    assert summary["valid_tool_count"] == 1
    assert summary["bad_tool_count"] == 0
    assert summary["registration_rate"] == 0.5
    assert summary["valid_tool_rate"] == 1.0
    assert json.loads(summary_path.read_text(encoding="utf-8"))["total_runs"] == 2
