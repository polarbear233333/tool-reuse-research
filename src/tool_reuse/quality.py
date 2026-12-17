from __future__ import annotations

import ast
from collections import Counter
from datetime import datetime, timezone
import re
from pathlib import Path
from typing import Any

from tool_reuse.registry import load_tool_records
from tool_reuse.run_artifacts import (
    iter_matching_run_dirs,
    load_json_object_if_exists,
    trajectory_status,
    write_json,
    write_jsonl,
)
from tool_reuse.schema import SideEffect, ToolRecord


REPRO_OR_VALIDATION_RE = re.compile(
    r"\b(reproduce|reproducer|repro|validate|validation|verify|test|diagnostic|trigger)\b",
    re.IGNORECASE,
)
PATCH_TEXT_RE = re.compile(
    r"\b(patch|patched|patching|edit|in-place edit|reapply|updates?|replace[sd]?)\b",
    re.IGNORECASE,
)
SOURCE_WRITE_RE = re.compile(
    r"(Path\(['\"](?:src|astroid|sqlfluff|pvlib|pydicom|pyvista|marshmallow)[^'\"]*['\"]\)|"
    r"\.write_text\(|\.replace\(old|old\s*=\s*['\"]{3}|new\s*=\s*['\"]{3})"
)
COMMAND_START_RE = re.compile(r"^(python3?|pytest|tox|uv|bash|sh)\b")
EXTERNAL_HELPER_RE = re.compile(
    r"(\bpython3?\s+[^\n;&|]*(?:repro|reproduce)[\w./-]*\.py\b|"
    r"\bfrom\s+repro(?:duce)?\b|"
    r"\bimport\s+repro(?:duce)?\b)",
    re.IGNORECASE,
)


def write_tool_quality_report(
    *,
    runs_dir: Path,
    run_id_prefix: str,
    output_path: Path,
    summary_path: Path | None = None,
) -> dict[str, Any]:
    run_dirs = iter_matching_run_dirs(runs_dir, run_id_prefix)
    rows: list[dict[str, Any]] = []
    run_summaries: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    flag_counts: Counter[str] = Counter()

    for run_dir in run_dirs:
        metadata, metadata_error = load_json_object_if_exists(run_dir / "run.json")
        trajectory = trajectory_status(run_dir / "trajectory.json")
        tools_path = run_dir / "tools.jsonl"
        tool_error = None
        try:
            tools = load_tool_records(tools_path) if tools_path.exists() else []
        except ValueError as exc:
            tools = []
            tool_error = str(exc)

        skips_path = run_dir / "tool_registration_skips.jsonl"
        skip_count = _count_jsonl_entries(skips_path)
        run_summaries.append(
            {
                "run_id": run_dir.name,
                "run_dir": run_dir.as_posix(),
                "run_status": metadata.get("status"),
                "agent_exit_status": trajectory["agent_exit_status"],
                "has_submission": trajectory["has_submission"],
                "tool_record_count": len(tools),
                "tool_skip_count": skip_count,
                "metadata_error": metadata_error,
                "tool_error": tool_error,
                "trajectory_error": trajectory["trajectory_error"],
            }
        )

        if not tools:
            if skip_count:
                counts["runs_with_skip_only"] += 1
            else:
                counts["runs_with_no_tool_or_skip"] += 1
            continue

        for tool in tools:
            row = assess_tool_quality(
                tool,
                run_id=run_dir.name,
                run_status=metadata.get("status"),
                agent_exit_status=trajectory["agent_exit_status"],
                has_submission=trajectory["has_submission"],
            )
            rows.append(row)
            counts[f"quality_{row['quality_label']}"] += 1
            for flag in row["flags"]:
                flag_counts[flag] += 1

    write_jsonl(output_path, rows)
    registered_tool_count = len(rows)
    registered_run_count = sum(1 for run in run_summaries if run["tool_record_count"] > 0)
    valid_tool_count = counts["quality_good"] + counts["quality_usable_with_caution"]
    bad_tool_count = counts["quality_bad"]
    registration_rate = registered_run_count / len(run_dirs) if run_dirs else 0.0
    valid_tool_rate = valid_tool_count / registered_tool_count if registered_tool_count else 0.0
    summary = {
        "run_id_prefix": run_id_prefix,
        "runs_dir": runs_dir.as_posix(),
        "quality_path": output_path.as_posix(),
        "total_runs": len(run_dirs),
        "registered_run_count": registered_run_count,
        "registered_tool_count": registered_tool_count,
        "valid_tool_count": valid_tool_count,
        "bad_tool_count": bad_tool_count,
        "registration_rate": registration_rate,
        "valid_tool_rate": valid_tool_rate,
        "tool_quality_record_count": len(rows),
        "counts": dict(sorted(counts.items())),
        "flag_counts": dict(sorted(flag_counts.items())),
        "runs": run_summaries,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if summary_path is not None:
        write_json(summary_path, summary)
    return summary


def assess_tool_quality(
    tool: ToolRecord,
    *,
    run_id: str,
    run_status: str | None,
    agent_exit_status: str | None,
    has_submission: bool,
) -> dict[str, Any]:
    flags: list[str] = []
    reasons: list[str] = []
    code = tool.code.strip()

    if agent_exit_status != "Submitted":
        flags.append("non_submitted_run")
        reasons.append("agent did not reach Submitted")
    if _is_command_only(code):
        flags.append("command_only")
        reasons.append("code is a shell command rather than a full snippet")
    if EXTERNAL_HELPER_RE.search(code):
        flags.append("external_helper_reference")
        reasons.append("code references a helper file/module whose body is not recorded")
    syntax_error = _python_syntax_error(tool)
    if syntax_error is not None:
        flags.append("python_syntax_error")
        reasons.append(f"python syntax error: {syntax_error}")
    if _is_patch_like(tool):
        flags.append("patch_like")
        reasons.append("tool appears to apply the final code edit rather than reproduce or validate behavior")
    if tool.side_effects == SideEffect.WRITES_FILES:
        flags.append("writes_files")
        reasons.append("agent declared file-writing side effects")
    if _is_repro_or_validation_like(tool):
        flags.append("repro_or_validation_like")
    else:
        reasons.append("description/rationale lacks reproduction, validation, diagnostic, or test signal")

    label = _quality_label(flags)
    return {
        "run_id": run_id,
        "task_id": tool.task_id,
        "repo": tool.repo,
        "tool_name": tool.tool_name,
        "self_labeled_scope": tool.self_labeled_scope.value,
        "side_effects": tool.side_effects.value,
        "run_status": run_status,
        "agent_exit_status": agent_exit_status,
        "has_submission": has_submission,
        "flags": flags,
        "quality_label": label,
        "quality_reasons": reasons,
    }


def _quality_label(flags: list[str]) -> str:
    bad_flags = {
        "non_submitted_run",
        "python_syntax_error",
        "patch_like",
        "external_helper_reference",
    }
    if bad_flags.intersection(flags):
        return "bad"
    caution_flags = {"writes_files", "command_only"}
    if caution_flags.intersection(flags) or "repro_or_validation_like" not in flags:
        return "usable_with_caution"
    return "good"


def _is_command_only(code: str) -> bool:
    first_line = code.splitlines()[0] if code else ""
    if not COMMAND_START_RE.match(first_line.strip()):
        return False
    return len(code.splitlines()) == 1 or "<<'PY'" in first_line or '<<"PY"' in first_line or "<<PY" in first_line


def _python_syntax_error(tool: ToolRecord) -> str | None:
    language = (tool.language or "").lower()
    code = tool.code.strip()
    if language != "python" or _is_command_only(code):
        return None
    try:
        ast.parse(code)
    except SyntaxError as exc:
        return str(exc)
    return None


def _is_patch_like(tool: ToolRecord) -> bool:
    descriptive_text = " ".join(
        [
            tool.tool_name,
            tool.description,
            tool.expected_inputs,
            tool.expected_outputs,
            tool.reuse_rationale,
        ]
    )
    if PATCH_TEXT_RE.search(descriptive_text) and (
        SOURCE_WRITE_RE.search(tool.code) or "operates on repo file" in descriptive_text.lower()
    ):
        return True
    return "reapply the same fix" in descriptive_text.lower()


def _is_repro_or_validation_like(tool: ToolRecord) -> bool:
    text = " ".join([tool.tool_name, tool.description, tool.expected_outputs, tool.reuse_rationale])
    return bool(REPRO_OR_VALIDATION_RE.search(text))


def _count_jsonl_entries(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
