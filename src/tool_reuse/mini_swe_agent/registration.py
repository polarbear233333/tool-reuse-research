from pathlib import Path
import re

from tool_reuse.registry import append_tool_record, append_tool_registration_skip
from tool_reuse.schema import (
    ToolDraft,
    ToolRecord,
    ToolRegistrationContext,
    ToolRegistrationSkipDraft,
    ToolRegistrationSkipRecord,
)


DEFAULT_REGISTER_COMMAND = "register_tool"
DEFAULT_SKIP_COMMAND = "skip_tool_registration"


def extract_heredoc_payload(
    command: str,
    *,
    command_name: str = DEFAULT_REGISTER_COMMAND,
) -> str | None:
    pattern = re.compile(
        rf"(?:^|&&|;|\n)\s*{re.escape(command_name)}\s+<<-?\s*(['\"]?)(?P<delimiter>[A-Za-z_][A-Za-z0-9_-]*)\1\s*\r?\n"
        rf"(?P<payload>.*?)\r?\n(?P=delimiter)\s*$",
        re.DOTALL,
    )
    match = pattern.search(command)
    if match is None:
        return None
    return match.group("payload").strip()


def extract_register_tool_payload(
    command: str,
    *,
    command_name: str = DEFAULT_REGISTER_COMMAND,
) -> str | None:
    return extract_heredoc_payload(command, command_name=command_name)


def extract_skip_tool_payload(
    command: str,
    *,
    command_name: str = DEFAULT_SKIP_COMMAND,
) -> str | None:
    return extract_heredoc_payload(command, command_name=command_name)


def register_tool_payload(
    payload: str,
    output_path: Path,
    *,
    context: ToolRegistrationContext | None = None,
) -> ToolRecord:
    if context is None:
        record = ToolRecord.model_validate_json(payload)
    else:
        draft = ToolDraft.model_validate_json(payload)
        record = ToolRecord.model_validate(
            {
                **draft.model_dump(),
                "task_id": context.task_id,
                "repo": context.repo,
            }
        )
    append_tool_record(output_path, record)
    return record


def register_tool_skip_payload(
    payload: str,
    output_path: Path,
    *,
    context: ToolRegistrationContext | None = None,
) -> ToolRegistrationSkipRecord:
    if context is None:
        record = ToolRegistrationSkipRecord.model_validate_json(payload)
    else:
        draft = ToolRegistrationSkipDraft.model_validate_json(payload)
        record = ToolRegistrationSkipRecord.model_validate(
            {
                **draft.model_dump(),
                "task_id": context.task_id,
                "repo": context.repo,
            }
        )
    append_tool_registration_skip(output_path, record)
    return record
