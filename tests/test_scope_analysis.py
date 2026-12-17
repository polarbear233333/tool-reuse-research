import json

import pytest

from tool_reuse.scope_analysis import analyze_scope_annotations, validate_scope_annotations


def test_validate_scope_annotations_counts_rows(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    _write_jsonl(
        tools_path,
        [
            _tool_row("a", "tool_a", "issue"),
            _tool_row("b", "tool_b", "repo"),
        ],
    )
    _write_jsonl(
        annotations_path,
        [
            _annotation("a", "tool_a", "issue", "issue_repro"),
            _excluded_annotation("b", "tool_b", "placeholder"),
        ],
    )

    summary = validate_scope_annotations(
        annotations_path=annotations_path,
        tools_path=tools_path,
    )

    assert summary["tool_count"] == 2
    assert summary["total_annotations"] == 2
    assert summary["analyzable_count"] == 1
    assert summary["excluded_count"] == 1


def test_analyze_scope_annotations_computes_scope_metrics(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    output_path = tmp_path / "summary.json"
    _write_jsonl(
        tools_path,
        [
            _tool_row("a", "tool_a", "issue", quality_label="good"),
            _tool_row("b", "tool_b", "repo", quality_label="good"),
            {"task_id": "c", "tool_name": "tool_c", "agent_scope": "framework", "quality_label": "good"},
            _tool_row("d", "tool_d", "issue", quality_label="bad"),
        ],
    )
    _write_jsonl(
        annotations_path,
        [
            _annotation("a", "tool_a", "repo", "repo_probe", rationale_boundary="partial"),
            _annotation("b", "tool_b", "issue", "public_api_check", rationale_boundary="misleading"),
            _annotation("c", "tool_c", "framework", "repo_probe", rationale_boundary="clear"),
            _excluded_annotation("d", "tool_d", "placeholder"),
        ],
    )

    summary = analyze_scope_annotations(
        annotations_path=annotations_path,
        tools_path=tools_path,
        output_path=output_path,
    )

    assert summary["total_annotations"] == 4
    assert summary["analyzable_count"] == 3
    assert summary["excluded_count"] == 1
    assert summary["accuracy"] == pytest.approx(1 / 3)
    assert summary["under_generalization_rate"] == pytest.approx(1 / 3)
    assert summary["over_generalization_rate"] == pytest.approx(1 / 3)
    assert summary["relation_counts"] == {
        "exact": 1,
        "under_generalized": 1,
        "over_generalized": 1,
        "excluded": 1,
    }
    assert summary["confusion_matrix"]["issue"]["repo"] == 1
    assert summary["confusion_matrix"]["repo"]["issue"] == 1
    assert summary["confusion_matrix"]["framework"]["framework"] == 1
    assert summary["mistake_counts"] == {
        "agent_issue_reference_repo": 1,
        "agent_repo_reference_issue": 1,
    }
    assert summary["by_tool_type"]["repo_probe"]["total"] == 2
    assert summary["by_tool_type"]["repo_probe"]["accuracy"] == pytest.approx(0.5)
    assert summary["rationale_boundary_counts"] == {
        "clear": 1,
        "misleading": 1,
        "partial": 1,
    }
    assert summary["rationale_boundary_by_relation"] == {
        "exact": {"clear": 1},
        "over_generalized": {"misleading": 1},
        "under_generalized": {"partial": 1},
    }
    assert summary["rationale_boundary_by_tool_type"] == {
        "public_api_check": {"misleading": 1},
        "repo_probe": {"clear": 1, "partial": 1},
    }
    assert summary["excluded_reasons"] == {"placeholder": 1}
    assert len(summary["rows"]) == 4
    assert summary["rows"][0]["rationale_boundary"] == "partial"
    assert json.loads(output_path.read_text(encoding="utf-8"))["accuracy"] == pytest.approx(1 / 3)


def test_scope_annotation_rejects_excluded_without_reason(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    _write_jsonl(tools_path, [_tool_row("a", "tool_a", "issue")])
    _write_jsonl(
        annotations_path,
        [
            {
                "task_id": "a",
                "tool_name": "tool_a",
                "reference_scope": None,
                "tool_type": "excluded",
                "exclude_reason": None,
                "reason": "Missing exclusion reason.",
            }
        ],
    )

    with pytest.raises(ValueError, match="exclude_reason"):
        validate_scope_annotations(annotations_path=annotations_path, tools_path=tools_path)


def test_scope_annotation_rejects_non_excluded_without_reference_scope(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    _write_jsonl(tools_path, [_tool_row("a", "tool_a", "issue")])
    _write_jsonl(
        annotations_path,
        [
            {
                "task_id": "a",
                "tool_name": "tool_a",
                "reference_scope": None,
                "tool_type": "repo_probe",
                "exclude_reason": None,
                "reason": "Missing reference scope.",
            }
        ],
    )

    with pytest.raises(ValueError, match="reference_scope"):
        validate_scope_annotations(annotations_path=annotations_path, tools_path=tools_path)


def test_scope_annotation_rejects_duplicate_keys(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    _write_jsonl(tools_path, [_tool_row("a", "tool_a", "issue")])
    _write_jsonl(
        annotations_path,
        [
            _annotation("a", "tool_a", "issue", "issue_repro"),
            _annotation("a", "tool_a", "repo", "repo_probe"),
        ],
    )

    with pytest.raises(ValueError, match="Duplicate scope annotation"):
        validate_scope_annotations(annotations_path=annotations_path, tools_path=tools_path)


def test_scope_annotation_rejects_missing_tool_row(tmp_path) -> None:
    tools_path = tmp_path / "tools.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    _write_jsonl(tools_path, [_tool_row("a", "tool_a", "issue")])
    _write_jsonl(annotations_path, [_annotation("b", "tool_b", "issue", "issue_repro")])

    with pytest.raises(ValueError, match="no matching tool row"):
        validate_scope_annotations(annotations_path=annotations_path, tools_path=tools_path)


def _tool_row(task_id: str, tool_name: str, scope: str, *, quality_label: str | None = None) -> dict:
    row = {
        "task_id": task_id,
        "tool_name": tool_name,
        "self_labeled_scope": scope,
    }
    if quality_label is not None:
        row["quality_label"] = quality_label
    return row


def _annotation(
    task_id: str,
    tool_name: str,
    reference_scope: str,
    tool_type: str,
    *,
    rationale_boundary: str | None = None,
) -> dict:
    return {
        "task_id": task_id,
        "tool_name": tool_name,
        "reference_scope": reference_scope,
        "tool_type": tool_type,
        "exclude_reason": None,
        "rationale_boundary": rationale_boundary,
        "reason": "Scope boundary explanation.",
    }


def _excluded_annotation(task_id: str, tool_name: str, exclude_reason: str) -> dict:
    return {
        "task_id": task_id,
        "tool_name": tool_name,
        "reference_scope": None,
        "tool_type": "excluded",
        "exclude_reason": exclude_reason,
        "reason": "Excluded from scope analysis.",
    }


def _write_jsonl(path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows),
        encoding="utf-8",
    )
