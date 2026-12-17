from __future__ import annotations

import json
import re
import shlex
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from tool_reuse.schema import (
    ReusableToolExposure,
    ReusableToolInvocationLog,
)


PLACEHOLDER_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def iter_reusable_tool_exposures(path: Path) -> Iterator[ReusableToolExposure]:
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                yield ReusableToolExposure.model_validate_json(stripped)
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                msg = f"Invalid reusable tool exposure at {path}:{line_number}: {exc}"
                raise ValueError(msg) from exc


def load_reusable_tool_exposures(path: Path) -> list[ReusableToolExposure]:
    return list(iter_reusable_tool_exposures(path))


def load_reusable_tool_exposures_for_task(path: Path, task_id: str) -> list[ReusableToolExposure]:
    return [row for row in load_reusable_tool_exposures(path) if row.expose_to_task_id == task_id]


def reusable_tool_public_view(row: ReusableToolExposure) -> dict[str, Any]:
    return {
        "tool_id": row.tool_id,
        "name": row.name,
        "what_it_does": row.what_it_does,
        "args": row.args,
        "expected_output": row.expected_output,
    }


def render_command_template(row: ReusableToolExposure, args: dict[str, str]) -> str:
    required = set(row.args)
    provided = set(args)
    missing = sorted(required - provided)
    if missing:
        raise ValueError(f"Missing required args: {', '.join(missing)}")

    unknown = sorted(provided - required)
    if unknown:
        raise ValueError(f"Unknown args for {row.tool_id}: {', '.join(unknown)}")

    placeholders = set(PLACEHOLDER_RE.findall(row.command_template))
    unused_args = sorted(required - placeholders)
    if unused_args:
        raise ValueError(
            f"Command template for {row.tool_id} does not use declared args: "
            f"{', '.join(unused_args)}"
        )

    unexpected_placeholders = sorted(placeholders - required)
    if unexpected_placeholders:
        raise ValueError(
            f"Command template for {row.tool_id} contains placeholders not declared in args: "
            f"{', '.join(unexpected_placeholders)}"
        )

    rendered = row.command_template
    for name in row.args:
        rendered = rendered.replace("{" + name + "}", shlex.quote(args[name]))
    return rendered


def append_reusable_tool_invocation(path: Path, record: ReusableToolInvocationLog) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(record.model_dump_json())
        handle.write("\n")


def output_summary(output: str, *, limit: int = 2000) -> str:
    normalized = output.strip()
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 15].rstrip() + "\n...[truncated]"
