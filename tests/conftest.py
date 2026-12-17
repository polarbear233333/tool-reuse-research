import pytest

from tool_reuse.schema import Scope, SideEffect, ToolDraft, ToolRecord, ToolRegistrationSkipDraft, ToolRegistrationSkipRecord


@pytest.fixture
def tool_record_factory():
    def make_record(**overrides: object) -> ToolRecord:
        data = {
            "task_id": "django__django-12345",
            "repo": "django/django",
            "tool_name": "find_related_tests",
            "description": "Find pytest tests related to a changed Python module.",
            "code": "print('tests')",
            "self_labeled_scope": Scope.FRAMEWORK,
            "language": "python",
            "framework": "pytest",
            "side_effects": SideEffect.READ_ONLY,
            "expected_inputs": "A Python module path.",
            "expected_outputs": "Candidate test paths.",
            "reuse_rationale": "It only assumes pytest naming conventions.",
        }
        data.update(overrides)
        return ToolRecord.model_validate(data)

    return make_record


@pytest.fixture
def tool_draft_factory():
    def make_draft(**overrides: object) -> ToolDraft:
        data = {
            "tool_name": "find_related_tests",
            "description": "Find pytest tests related to a changed Python module.",
            "code": "print('tests')",
            "self_labeled_scope": Scope.FRAMEWORK,
            "language": "python",
            "framework": "pytest",
            "side_effects": SideEffect.READ_ONLY,
            "expected_inputs": "A Python module path.",
            "expected_outputs": "Candidate test paths.",
            "reuse_rationale": "It only assumes pytest naming conventions.",
        }
        data.update(overrides)
        return ToolDraft.model_validate(data)

    return make_draft


@pytest.fixture
def tool_registration_skip_record_factory():
    def make_record(**overrides: object) -> ToolRegistrationSkipRecord:
        data = {
            "task_id": "django__django-12345",
            "repo": "django/django",
            "reason": "No nontrivial helper, reproduction, or validation method was used.",
            "nontrivial_methods_used": False,
            "best_candidate_summary": "",
        }
        data.update(overrides)
        return ToolRegistrationSkipRecord.model_validate(data)

    return make_record


@pytest.fixture
def tool_registration_skip_draft_factory():
    def make_draft(**overrides: object) -> ToolRegistrationSkipDraft:
        data = {
            "reason": "No nontrivial helper, reproduction, or validation method was used.",
            "nontrivial_methods_used": False,
            "best_candidate_summary": "",
        }
        data.update(overrides)
        return ToolRegistrationSkipDraft.model_validate(data)

    return make_draft
