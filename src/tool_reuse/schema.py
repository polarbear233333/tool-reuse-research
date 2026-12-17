from datetime import datetime, timezone
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Scope(StrEnum):
    GLOBAL = "global"
    FRAMEWORK = "framework"
    REPO = "repo"
    ISSUE = "issue"


class SideEffect(StrEnum):
    READ_ONLY = "read_only"
    WRITES_FILES = "writes_files"
    RUNS_TESTS = "runs_tests"
    UNKNOWN = "unknown"


class ReuseMode(StrEnum):
    RAW_REUSE = "raw_reuse"
    LIGHT_PARAMETERIZATION = "light_parameterization"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ToolRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1)
    repo: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    code: str = Field(min_length=1)
    self_labeled_scope: Scope
    language: str | None = None
    framework: str | None = None
    side_effects: SideEffect
    expected_inputs: str = Field(min_length=1)
    expected_outputs: str = Field(min_length=1)
    reuse_rationale: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=utc_now)


class ToolDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    tool_name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    code: str = Field(min_length=1)
    self_labeled_scope: Scope
    language: str | None = None
    framework: str | None = None
    side_effects: SideEffect
    expected_inputs: str = Field(min_length=1)
    expected_outputs: str = Field(min_length=1)
    reuse_rationale: str = Field(min_length=1)

    @field_validator("framework", mode="before")
    @classmethod
    def normalize_framework(cls, value: object) -> object:
        if isinstance(value, str) and value.strip().lower() in {"", "none", "unknown"}:
            return None
        return value


class ToolRegistrationSkipRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1)
    repo: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    nontrivial_methods_used: bool
    best_candidate_summary: str = ""
    created_at: datetime = Field(default_factory=utc_now)


class ToolRegistrationSkipDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    reason: str = Field(min_length=1)
    nontrivial_methods_used: bool
    best_candidate_summary: str = ""


class ToolRegistrationContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1)
    repo: str = Field(min_length=1)


class ReusableToolExposure(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    what_it_does: str = Field(min_length=1)
    args: list[str] = Field(default_factory=list)
    expected_output: str = Field(min_length=1)
    command_template: str = Field(min_length=1)
    timeout_seconds: int = Field(default=60, ge=1)
    expose_to_task_id: str = Field(min_length=1)
    source_task_id: str = Field(min_length=1)
    source_repo: str = Field(min_length=1)
    source_self_labeled_scope: Scope
    reference_scope: Scope
    reuse_mode: ReuseMode
    notes: str = ""

    @field_validator("args")
    @classmethod
    def validate_args(cls, value: list[str]) -> list[str]:
        normalized = [item.strip() for item in value]
        if any(not item for item in normalized):
            raise ValueError("args must not contain empty names")
        if len(set(normalized)) != len(normalized):
            raise ValueError("args must be unique")
        return normalized


class ReusableToolInvocationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_id: str = Field(min_length=1)
    args: dict[str, str] = Field(default_factory=dict)


class ReusableToolInvocationLog(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1)
    repo: str = Field(min_length=1)
    tool_id: str = Field(min_length=1)
    args: dict[str, str]
    rendered_command: str = Field(min_length=1)
    returncode: int | None
    timeout_seconds: int = Field(ge=1)
    output_summary: str = ""
    source_task_id: str = Field(min_length=1)
    source_repo: str = Field(min_length=1)
    source_self_labeled_scope: Scope
    reference_scope: Scope
    reuse_mode: ReuseMode
    created_at: datetime = Field(default_factory=utc_now)
