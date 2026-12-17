import json
from pathlib import Path

from tool_reuse.reusable_tools import load_reusable_tool_exposures
from tool_reuse.transfer_exposures import build_same_repo_transfer_exposures


def test_build_same_repo_transfer_exposures_generates_different_task_rows(tmp_path: Path) -> None:
    annotated = tmp_path / "annotated.jsonl"
    quality = tmp_path / "quality.jsonl"
    targets = tmp_path / "targets.txt"
    output = tmp_path / "transfer-exposures.jsonl"
    summary = tmp_path / "summary.json"
    annotated.write_text(
        "\n".join(
            [
                json.dumps(_annotated_tool("repo__a", "probe_a", repo="org/repo")),
                json.dumps(_annotated_tool("repo__b", "probe_b", repo="org/repo")),
                json.dumps(_annotated_tool("other__c", "probe_c", repo="org/other")),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    quality.write_text(
        "\n".join(
            [
                json.dumps(_quality_row("repo__a", "probe_a", repo="org/repo")),
                json.dumps(_quality_row("repo__b", "probe_b", repo="org/repo")),
                json.dumps(_quality_row("other__c", "probe_c", repo="org/other")),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    targets.write_text("repo__a\nrepo__b\nother__c\n", encoding="utf-8")

    payload = build_same_repo_transfer_exposures(
        annotated_tools_path=annotated,
        quality_path=quality,
        targets_path=targets,
        output_path=output,
        summary_path=summary,
    )

    rows = load_reusable_tool_exposures(output)
    assert payload["source_candidate_count"] == 3
    assert payload["target_count"] == 3
    assert payload["exposed_target_count"] == 2
    assert payload["exposure_count"] == 2
    assert [(row.source_task_id, row.expose_to_task_id) for row in rows] == [
        ("repo__b", "repo__a"),
        ("repo__a", "repo__b"),
    ]
    assert rows[0].tool_id == "orig_repo_b_probe_b"
    assert rows[0].command_template == "python - <<'PYCODE'\nprint('probe_b')\nPYCODE"
    assert rows[0].source_self_labeled_scope == "issue"
    assert rows[0].reference_scope == "repo"
    assert json.loads(summary.read_text(encoding="utf-8"))["exposure_count"] == 2


def test_build_same_repo_transfer_exposures_filters_unsafe_sources(tmp_path: Path) -> None:
    annotated = tmp_path / "annotated.jsonl"
    quality = tmp_path / "quality.jsonl"
    targets = tmp_path / "targets.txt"
    output = tmp_path / "transfer-exposures.jsonl"
    annotated.write_text(
        "\n".join(
            [
                json.dumps(_annotated_tool("repo__a", "no_ref", reference_scope=None)),
                json.dumps(_annotated_tool("repo__b", "bad_quality")),
                json.dumps(_annotated_tool("repo__c", "writes_files")),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    quality.write_text(
        "\n".join(
            [
                json.dumps(_quality_row("repo__a", "no_ref")),
                json.dumps(_quality_row("repo__b", "bad_quality", quality_label="bad")),
                json.dumps(_quality_row("repo__c", "writes_files", side_effects="writes_files")),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    targets.write_text("repo__a\nrepo__b\nrepo__c\n", encoding="utf-8")

    payload = build_same_repo_transfer_exposures(
        annotated_tools_path=annotated,
        quality_path=quality,
        targets_path=targets,
        output_path=output,
    )

    assert output.read_text(encoding="utf-8") == ""
    assert payload["source_candidate_count"] == 0
    assert payload["exposure_count"] == 0
    assert payload["skipped_source_counts"] == {
        "missing_reference_scope": 1,
        "quality_label_not_allowed": 1,
        "side_effect_not_allowed": 1,
    }


def _annotated_tool(
    task_id: str,
    tool_name: str,
    *,
    repo: str = "org/repo",
    reference_scope: str | None = "repo",
) -> dict[str, object]:
    return {
        "task_id": task_id,
        "repo": repo,
        "tool_name": tool_name,
        "description": f"Run {tool_name}.",
        "code": f"print('{tool_name}')",
        "source_self_labeled_scope": "issue",
        "expected_outputs": f"{tool_name} output",
        "reference_scope": reference_scope,
    }


def _quality_row(
    task_id: str,
    tool_name: str,
    *,
    repo: str = "org/repo",
    quality_label: str = "good",
    side_effects: str = "read_only",
) -> dict[str, object]:
    return {
        "task_id": task_id,
        "repo": repo,
        "tool_name": tool_name,
        "quality_label": quality_label,
        "side_effects": side_effects,
    }
