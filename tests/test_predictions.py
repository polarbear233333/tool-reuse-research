import json

from tool_reuse.predictions import extract_swebench_predictions


def test_extract_predictions_writes_submitted_patches_and_summary(tmp_path) -> None:
    runs_dir = tmp_path / "runs"
    submitted = runs_dir / "pilot-001-sqlfluff__sqlfluff-1625"
    exceeded = runs_dir / "pilot-002-sqlfluff__sqlfluff-1733"
    submitted.mkdir(parents=True)
    exceeded.mkdir(parents=True)
    (submitted / "run.json").write_text(
        json.dumps({"instance": "sqlfluff__sqlfluff-1625", "status": "completed"}),
        encoding="utf-8",
    )
    (submitted / "trajectory.json").write_text(
        json.dumps({"info": {"exit_status": "Submitted", "submission": "diff --git a/a b/a"}}),
        encoding="utf-8",
    )
    (exceeded / "run.json").write_text(
        json.dumps({"instance": "sqlfluff__sqlfluff-1733", "status": "completed"}),
        encoding="utf-8",
    )
    (exceeded / "trajectory.json").write_text(
        json.dumps({"info": {"exit_status": "LimitsExceeded", "submission": ""}}),
        encoding="utf-8",
    )
    output = tmp_path / "predictions.jsonl"
    summary_path = tmp_path / "summary.json"

    summary = extract_swebench_predictions(
        runs_dir=runs_dir,
        run_id_prefix="pilot",
        model_name="openai/gpt-5-mini",
        output_path=output,
        summary_path=summary_path,
    )

    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert rows == [
        {
            "instance_id": "sqlfluff__sqlfluff-1625",
            "model_name_or_path": "openai/gpt-5-mini",
            "model_patch": "diff --git a/a b/a",
        }
    ]
    assert summary["prediction_count"] == 1
    assert summary["counts"] == {"limits_exceeded": 1, "predicted": 1}
    assert json.loads(summary_path.read_text(encoding="utf-8"))["total_runs"] == 2


def test_extract_predictions_uses_run_name_fallback_instance_id(tmp_path) -> None:
    run_dir = tmp_path / "runs" / "pilot-001-marshmallow-code__marshmallow-1343"
    run_dir.mkdir(parents=True)
    (run_dir / "trajectory.json").write_text(
        json.dumps({"info": {"exit_status": "Submitted", "submission": "diff --git a/a b/a"}}),
        encoding="utf-8",
    )
    output = tmp_path / "predictions.jsonl"

    extract_swebench_predictions(
        runs_dir=tmp_path / "runs",
        run_id_prefix="pilot",
        model_name="model",
        output_path=output,
    )

    row = json.loads(output.read_text(encoding="utf-8").strip())
    assert row["instance_id"] == "marshmallow-code__marshmallow-1343"
