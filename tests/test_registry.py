import pytest

from tool_reuse.registry import (
    append_tool_record,
    append_tool_registration_skip,
    load_tool_records,
    load_tool_registration_skips,
)
from tool_reuse.schema import Scope


def test_append_and_load_tool_records(tmp_path, tool_record_factory) -> None:
    path = tmp_path / "tools.jsonl"
    first = tool_record_factory(tool_name="find_tests")
    second = tool_record_factory(tool_name="parse_trace", self_labeled_scope=Scope.GLOBAL)

    append_tool_record(path, first)
    append_tool_record(path, second)

    records = load_tool_records(path)
    assert [record.tool_name for record in records] == ["find_tests", "parse_trace"]
    assert records[1].self_labeled_scope == Scope.GLOBAL


def test_load_tool_records_reports_line_number(tmp_path) -> None:
    path = tmp_path / "tools.jsonl"
    path.write_text('{"tool_name": "missing required fields"}\n', encoding="utf-8")

    with pytest.raises(ValueError, match="tools.jsonl:1"):
        load_tool_records(path)


def test_append_and_load_tool_registration_skips(tmp_path, tool_registration_skip_record_factory) -> None:
    path = tmp_path / "tool_registration_skips.jsonl"
    first = tool_registration_skip_record_factory(reason="No helper was used.")
    second = tool_registration_skip_record_factory(
        reason="Only a plain file view was used.",
        best_candidate_summary="sed -n was not worth recording.",
    )

    append_tool_registration_skip(path, first)
    append_tool_registration_skip(path, second)

    records = load_tool_registration_skips(path)
    assert [record.reason for record in records] == ["No helper was used.", "Only a plain file view was used."]
    assert records[1].best_candidate_summary == "sed -n was not worth recording."


def test_load_tool_registration_skips_reports_line_number(tmp_path) -> None:
    path = tmp_path / "tool_registration_skips.jsonl"
    path.write_text('{"reason": "missing required fields"}\n', encoding="utf-8")

    with pytest.raises(ValueError, match="tool_registration_skips.jsonl:1"):
        load_tool_registration_skips(path)
