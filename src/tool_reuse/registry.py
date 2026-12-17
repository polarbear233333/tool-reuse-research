import json
from collections.abc import Iterator
from pathlib import Path

from pydantic import ValidationError

from pydantic import BaseModel

from tool_reuse.schema import ToolRecord, ToolRegistrationSkipRecord


def append_tool_record(path: Path, record: ToolRecord) -> None:
    _append_jsonl_record(path, record)


def append_tool_registration_skip(path: Path, record: ToolRegistrationSkipRecord) -> None:
    _append_jsonl_record(path, record)


def _append_jsonl_record(path: Path, record: BaseModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(record.model_dump_json())
        handle.write("\n")


def iter_tool_records(path: Path) -> Iterator[ToolRecord]:
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                yield ToolRecord.model_validate_json(stripped)
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                msg = f"Invalid tool record at {path}:{line_number}: {exc}"
                raise ValueError(msg) from exc


def load_tool_records(path: Path) -> list[ToolRecord]:
    return list(iter_tool_records(path))


def iter_tool_registration_skips(path: Path) -> Iterator[ToolRegistrationSkipRecord]:
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                yield ToolRegistrationSkipRecord.model_validate_json(stripped)
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                msg = f"Invalid tool registration skip at {path}:{line_number}: {exc}"
                raise ValueError(msg) from exc


def load_tool_registration_skips(path: Path) -> list[ToolRegistrationSkipRecord]:
    return list(iter_tool_registration_skips(path))
