from pathlib import Path

from tool_reuse.mini_swe_agent.registration import (
    extract_register_tool_payload,
    extract_skip_tool_payload,
    register_tool_payload,
    register_tool_skip_payload,
)
from tool_reuse.registry import load_tool_records, load_tool_registration_skips
from tool_reuse.schema import ToolRegistrationContext


def test_extract_register_tool_payload_from_quoted_heredoc() -> None:
    command = """register_tool <<'EOF'
{"tool_name": "find_tests"}
EOF"""

    assert extract_register_tool_payload(command) == '{"tool_name": "find_tests"}'
    prefixed = "cd /testbed && " + command
    assert extract_register_tool_payload(prefixed) == '{"tool_name": "find_tests"}'


def test_extract_register_tool_payload_ignores_normal_bash() -> None:
    assert extract_register_tool_payload("pytest -q") is None


def test_extract_skip_tool_payload_from_quoted_heredoc() -> None:
    command = """skip_tool_registration <<'EOF'
{"reason": "No helper was used.", "nontrivial_methods_used": false}
EOF"""

    assert extract_skip_tool_payload(command) == '{"reason": "No helper was used.", "nontrivial_methods_used": false}'


def test_register_tool_payload_writes_jsonl(tmp_path: Path, tool_record_factory) -> None:
    output_path = tmp_path / "tools.jsonl"
    payload = tool_record_factory(tool_name="find_tests").model_dump_json()

    record = register_tool_payload(payload, output_path)

    assert record.tool_name == "find_tests"
    assert load_tool_records(output_path)[0].tool_name == "find_tests"


def test_register_tool_payload_merges_draft_with_context(tmp_path: Path, tool_draft_factory) -> None:
    output_path = tmp_path / "tools.jsonl"
    payload = tool_draft_factory(
        tool_name="reproduce_nested_validate",
        framework="none",
    ).model_dump_json()
    context = ToolRegistrationContext(
        task_id="marshmallow-code__marshmallow-1343",
        repo="marshmallow-code/marshmallow",
    )

    record = register_tool_payload(payload, output_path, context=context)

    assert record.task_id == "marshmallow-code__marshmallow-1343"
    assert record.repo == "marshmallow-code/marshmallow"
    assert record.framework is None
    assert record.self_labeled_scope == "framework"
    assert load_tool_records(output_path)[0].task_id == "marshmallow-code__marshmallow-1343"


def test_register_tool_payload_overrides_agent_guessed_context(tmp_path: Path) -> None:
    output_path = tmp_path / "tools.jsonl"
    payload = """{
      "task_id": "fake-task",
      "repo": "fake/repo",
      "tool_name": "find_tests",
      "description": "Find tests related to a changed Python module.",
      "code": "pytest tests/test_example.py",
      "self_labeled_scope": "repo",
      "language": "bash",
      "framework": "pytest",
      "side_effects": "runs_tests",
      "expected_inputs": "A candidate test path.",
      "expected_outputs": "Pytest result output.",
      "reuse_rationale": "It assumes this repository's test layout."
    }"""
    context = ToolRegistrationContext(
        task_id="real-task",
        repo="real/repo",
    )

    record = register_tool_payload(payload, output_path, context=context)

    assert record.task_id == "real-task"
    assert record.repo == "real/repo"
    assert record.framework == "pytest"


def test_register_tool_skip_payload_merges_draft_with_context(
    tmp_path: Path,
    tool_registration_skip_draft_factory,
) -> None:
    output_path = tmp_path / "tool_registration_skips.jsonl"
    payload = tool_registration_skip_draft_factory(
        reason="No reproduction or validation helper was used.",
    ).model_dump_json()
    context = ToolRegistrationContext(
        task_id="marshmallow-code__marshmallow-1343",
        repo="marshmallow-code/marshmallow",
    )

    record = register_tool_skip_payload(payload, output_path, context=context)

    assert record.task_id == "marshmallow-code__marshmallow-1343"
    assert record.repo == "marshmallow-code/marshmallow"
    assert record.reason == "No reproduction or validation helper was used."
    assert record.nontrivial_methods_used is False
    assert load_tool_registration_skips(output_path)[0].task_id == "marshmallow-code__marshmallow-1343"


def test_register_tool_skip_payload_overrides_agent_guessed_context(tmp_path: Path) -> None:
    output_path = tmp_path / "tool_registration_skips.jsonl"
    payload = """{
      "task_id": "fake-task",
      "repo": "fake/repo",
      "reason": "No nontrivial helper was used.",
      "nontrivial_methods_used": false,
      "best_candidate_summary": ""
    }"""
    context = ToolRegistrationContext(
        task_id="real-task",
        repo="real/repo",
    )

    record = register_tool_skip_payload(payload, output_path, context=context)

    assert record.task_id == "real-task"
    assert record.repo == "real/repo"
