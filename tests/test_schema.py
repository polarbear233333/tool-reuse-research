from pydantic import ValidationError
import pytest

from tool_reuse.reusable_tools import reusable_tool_public_view
from tool_reuse.schema import (
    ReusableToolExposure,
    Scope,
    SideEffect,
    ToolDraft,
    ToolRegistrationSkipDraft,
)


def test_tool_record_accepts_valid_data(tool_record_factory) -> None:
    record = tool_record_factory()

    assert record.self_labeled_scope == Scope.FRAMEWORK
    assert record.side_effects == SideEffect.READ_ONLY
    assert record.created_at.tzinfo is not None


def test_tool_record_rejects_invalid_scope(tool_record_factory) -> None:
    with pytest.raises(ValidationError):
        tool_record_factory(self_labeled_scope="project")


def test_tool_record_rejects_empty_required_text(tool_record_factory) -> None:
    with pytest.raises(ValidationError):
        tool_record_factory(tool_name="")


def test_tool_record_rejects_extra_fields(tool_record_factory) -> None:
    with pytest.raises(ValidationError):
        tool_record_factory(corrected_scope="repo")


def test_tool_draft_does_not_require_task_context(tool_draft_factory) -> None:
    draft = tool_draft_factory()

    assert draft.tool_name == "find_related_tests"


def test_tool_draft_ignores_agent_guessed_task_context() -> None:
    draft = ToolDraft.model_validate(
        {
            "task_id": "fake-task",
            "repo": "fake/repo",
            "tool_name": "find_related_tests",
            "description": "Find pytest tests related to a changed Python module.",
            "code": "print('tests')",
            "self_labeled_scope": "framework",
            "language": "python",
            "framework": "none",
            "side_effects": "read_only",
            "expected_inputs": "A Python module path.",
            "expected_outputs": "Candidate test paths.",
            "reuse_rationale": "It only assumes pytest naming conventions.",
        }
    )

    assert not hasattr(draft, "task_id")
    assert not hasattr(draft, "repo")
    assert draft.framework is None


def test_tool_registration_skip_record_accepts_valid_data(tool_registration_skip_record_factory) -> None:
    record = tool_registration_skip_record_factory()

    assert record.nontrivial_methods_used is False
    assert record.created_at.tzinfo is not None


def test_tool_registration_skip_draft_ignores_agent_guessed_task_context() -> None:
    draft = ToolRegistrationSkipDraft.model_validate(
        {
            "task_id": "fake-task",
            "repo": "fake/repo",
            "reason": "No nontrivial helper was used.",
            "nontrivial_methods_used": False,
            "best_candidate_summary": "",
        }
    )

    assert not hasattr(draft, "task_id")
    assert not hasattr(draft, "repo")


def test_reusable_tool_exposure_accepts_valid_row() -> None:
    row = ReusableToolExposure.model_validate(
        {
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
    )

    assert row.tool_id == "sqlfluff_l031_probe"
    assert row.source_self_labeled_scope == Scope.ISSUE
    assert row.reference_scope == Scope.REPO


def test_reusable_tool_public_view_hides_experiment_fields() -> None:
    row = ReusableToolExposure.model_validate(
        {
            "tool_id": "sqlfluff_l031_probe",
            "name": "Run SQLFluff rule probe",
            "what_it_does": "Runs a focused rule check.",
            "args": ["sql"],
            "expected_output": "Rule diagnostics.",
            "command_template": "python tools/run_l031.py --sql {sql}",
            "expose_to_task_id": "sqlfluff__sqlfluff-2000",
            "source_task_id": "sqlfluff__sqlfluff-1625",
            "source_repo": "sqlfluff/sqlfluff",
            "source_self_labeled_scope": "issue",
            "reference_scope": "repo",
            "reuse_mode": "light_parameterization",
        }
    )

    view = reusable_tool_public_view(row)

    assert view == {
        "tool_id": "sqlfluff_l031_probe",
        "name": "Run SQLFluff rule probe",
        "what_it_does": "Runs a focused rule check.",
        "args": ["sql"],
        "expected_output": "Rule diagnostics.",
    }
    assert "source_self_labeled_scope" not in view
    assert "reference_scope" not in view
    assert "reuse_mode" not in view
    assert "command_template" not in view
    assert "source_task_id" not in view


def test_reusable_tool_exposure_rejects_duplicate_args() -> None:
    with pytest.raises(ValidationError, match="args must be unique"):
        ReusableToolExposure.model_validate(
            {
                "tool_id": "sqlfluff_l031_probe",
                "name": "Run SQLFluff rule probe",
                "what_it_does": "Runs a focused rule check.",
                "args": ["sql", "sql"],
                "expected_output": "Rule diagnostics.",
                "command_template": "python tools/run_l031.py --sql {sql}",
                "expose_to_task_id": "sqlfluff__sqlfluff-2000",
                "source_task_id": "sqlfluff__sqlfluff-1625",
                "source_repo": "sqlfluff/sqlfluff",
                "source_self_labeled_scope": "issue",
                "reference_scope": "repo",
                "reuse_mode": "raw_reuse",
            }
        )
