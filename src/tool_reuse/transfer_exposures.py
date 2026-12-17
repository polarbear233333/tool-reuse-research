from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any

from tool_reuse.run_artifacts import write_json, write_jsonl
from tool_reuse.schema import ReuseMode, ReusableToolExposure


DEFAULT_ANNOTATED_TOOLS_PATH = Path(
    "data/pilots/lite-pilot20-script-content-20260817-154523/analysis/annotation_valid_tools.jsonl"
)
DEFAULT_TOOL_QUALITY_PATH = Path(
    "data/pilots/lite-pilot20-script-content-20260817-154523/runs/"
    "lite-pilot20-script-content-20260817-154523-tool-quality.jsonl"
)
DEFAULT_TRANSFER_TARGETS_PATH = Path("experiments/lite_pilot_20.txt")
DEFAULT_TRANSFER_EXPOSURES_PATH = Path(
    "data/pilots/lite-pilot20-script-content-20260817-154523/analysis/"
    "same_repo_transfer_exposures.jsonl"
)
DEFAULT_TRANSFER_SUMMARY_PATH = Path(
    "data/pilots/lite-pilot20-script-content-20260817-154523/analysis/"
    "same_repo_transfer_exposures_summary.json"
)
DEFAULT_TRANSFER_NOTES = (
    "Generated from lite-pilot20-script-content good/read-only tools for same-repo transfer."
)
DEFAULT_QUALITY_LABELS = ("good",)
DEFAULT_SIDE_EFFECTS = ("read_only",)

SLUG_RE = re.compile(r"[^A-Za-z0-9_]+")


def build_same_repo_transfer_exposures(
    *,
    annotated_tools_path: Path,
    quality_path: Path,
    targets_path: Path,
    output_path: Path,
    summary_path: Path | None = None,
    quality_labels: tuple[str, ...] = DEFAULT_QUALITY_LABELS,
    side_effects: tuple[str, ...] = DEFAULT_SIDE_EFFECTS,
    notes: str = DEFAULT_TRANSFER_NOTES,
) -> dict[str, Any]:
    """Write same-repo, different-task reusable-tool exposure rows."""
    annotations = _load_jsonl_objects(annotated_tools_path)
    quality_rows = _load_jsonl_objects(quality_path)
    target_ids = read_target_ids(targets_path)
    quality_by_key = _index_rows(quality_rows, quality_path)
    task_repos = _task_repos(quality_rows + annotations)

    allowed_quality = set(quality_labels)
    allowed_side_effects = set(side_effects)
    source_candidates: list[dict[str, Any]] = []
    skipped_sources: Counter[str] = Counter()

    for row in annotations:
        key = _row_key(row, annotated_tools_path)
        reference_scope = row.get("reference_scope")
        if not isinstance(reference_scope, str) or not reference_scope.strip():
            skipped_sources["missing_reference_scope"] += 1
            continue

        quality = quality_by_key.get(key)
        if quality is None:
            skipped_sources["missing_quality"] += 1
            continue
        if quality.get("quality_label") not in allowed_quality:
            skipped_sources["quality_label_not_allowed"] += 1
            continue
        if quality.get("side_effects") not in allowed_side_effects:
            skipped_sources["side_effect_not_allowed"] += 1
            continue

        source_candidates.append(row)

    exposures: list[ReusableToolExposure] = []
    skipped_targets: Counter[str] = Counter()
    exposure_counts_by_repo: Counter[str] = Counter()
    target_counts_by_repo: Counter[str] = Counter()

    for target_id in target_ids:
        target_repo = task_repos.get(target_id)
        if target_repo is None:
            skipped_targets["target_repo_unknown"] += 1
            continue

        target_counts_by_repo[target_repo] += 1
        for source in source_candidates:
            source_task_id = _required_str(source, "task_id")
            source_repo = _required_str(source, "repo")
            if source_repo != target_repo or source_task_id == target_id:
                continue
            exposure = _make_exposure(source, expose_to_task_id=target_id, notes=notes)
            exposures.append(exposure)
            exposure_counts_by_repo[target_repo] += 1

    exposure_dicts = [row.model_dump(mode="json") for row in exposures]
    write_jsonl(output_path, exposure_dicts)

    source_counts_by_repo = Counter(_required_str(row, "repo") for row in source_candidates)
    exposed_targets = sorted({row.expose_to_task_id for row in exposures})
    summary = {
        "annotated_tools_path": annotated_tools_path.as_posix(),
        "quality_path": quality_path.as_posix(),
        "targets_path": targets_path.as_posix(),
        "output_path": output_path.as_posix(),
        "quality_labels": sorted(allowed_quality),
        "side_effects": sorted(allowed_side_effects),
        "source_input_count": len(annotations),
        "source_candidate_count": len(source_candidates),
        "target_count": len(target_ids),
        "exposed_target_count": len(exposed_targets),
        "exposure_count": len(exposures),
        "exposed_targets": exposed_targets,
        "skipped_source_counts": dict(sorted(skipped_sources.items())),
        "skipped_target_counts": dict(sorted(skipped_targets.items())),
        "by_repo": _by_repo_summary(
            source_counts=source_counts_by_repo,
            target_counts=target_counts_by_repo,
            exposure_counts=exposure_counts_by_repo,
        ),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if summary_path is not None:
        write_json(summary_path, summary)
    return summary


def read_target_ids(path: Path) -> list[str]:
    ids: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        item = line.split("#", 1)[0].strip()
        if item:
            ids.append(item)
    if not ids:
        raise ValueError(f"No target task IDs found in {path}")
    return ids


def _make_exposure(source: dict[str, Any], *, expose_to_task_id: str, notes: str) -> ReusableToolExposure:
    return ReusableToolExposure.model_validate(
        {
            "tool_id": _tool_id(
                task_id=_required_str(source, "task_id"),
                tool_name=_required_str(source, "tool_name"),
            ),
            "name": _required_str(source, "tool_name"),
            "what_it_does": _required_str(source, "description"),
            "args": [],
            "expected_output": _required_str(source, "expected_outputs"),
            "command_template": _command_template(source),
            "timeout_seconds": 60,
            "expose_to_task_id": expose_to_task_id,
            "source_task_id": _required_str(source, "task_id"),
            "source_repo": _required_str(source, "repo"),
            "source_self_labeled_scope": _required_str(source, "source_self_labeled_scope"),
            "reference_scope": _required_str(source, "reference_scope"),
            "reuse_mode": ReuseMode.RAW_REUSE,
            "notes": notes,
        }
    )


def _command_template(source: dict[str, Any]) -> str:
    code = _required_str(source, "code").rstrip()
    language = str(source.get("language") or "").strip().lower()
    if language in {"shell", "bash"}:
        return code + "\n"
    if language in {"javascript", "js"}:
        return "node --input-type=module - <<'JSCODE'\n" + code + "\nJSCODE"
    if language == "java":
        return (
            "python - <<'PYCODE'\n"
            "from pathlib import Path\n"
            "import subprocess, sys\n"
            "p = Path('/tmp/ToolReuseSnippet.java')\n"
            "p.write_text(" + repr(code + "\n") + ")\n"
            "r = subprocess.run(['javac', str(p)], cwd='/tmp', capture_output=True, text=True)\n"
            "if r.returncode != 0:\n"
            "    sys.stderr.write(r.stdout + r.stderr)\n"
            "    raise SystemExit(r.returncode)\n"
            "r = subprocess.run(['java', '-cp', '/tmp', p.stem], cwd='/tmp')\n"
            "raise SystemExit(r.returncode)\n"
            "PYCODE"
        )
    return _python_heredoc(code)


def _python_heredoc(code: str) -> str:
    return "python - <<'PYCODE'\n" + code.rstrip() + "\nPYCODE"


def _tool_id(*, task_id: str, tool_name: str) -> str:
    return f"orig_{_slug(task_id)}_{_slug(tool_name)}"


def _slug(value: str) -> str:
    slug = SLUG_RE.sub("_", value).strip("_")
    return re.sub(r"_+", "_", slug) or "tool"


def _load_jsonl_objects(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                row = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{line_number}: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"Expected JSON object at {path}:{line_number}")
            rows.append(row)
    return rows


def _index_rows(rows: list[dict[str, Any]], path: Path) -> dict[tuple[str, str], dict[str, Any]]:
    indexed: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        key = _row_key(row, path)
        if key in indexed:
            task_id, tool_name = key
            raise ValueError(f"Duplicate row for {task_id}/{tool_name} in {path}")
        indexed[key] = row
    return indexed


def _task_repos(rows: list[dict[str, Any]]) -> dict[str, str]:
    task_repos: dict[str, str] = {}
    for row in rows:
        task_id = row.get("task_id")
        repo = row.get("repo")
        if not isinstance(task_id, str) or not task_id.strip():
            continue
        if not isinstance(repo, str) or not repo.strip():
            continue
        previous = task_repos.get(task_id)
        if previous is not None and previous != repo:
            raise ValueError(f"Conflicting repo values for {task_id}: {previous!r} vs {repo!r}")
        task_repos[task_id] = repo
    return task_repos


def _row_key(row: dict[str, Any], path: Path) -> tuple[str, str]:
    return (_required_str(row, "task_id", path=path), _required_str(row, "tool_name", path=path))


def _required_str(row: dict[str, Any], key: str, *, path: Path | None = None) -> str:
    value = row.get(key)
    if not isinstance(value, str) or not value.strip():
        location = f" in {path}" if path is not None else ""
        raise ValueError(f"Missing non-empty {key}{location}")
    return value


def _by_repo_summary(
    *,
    source_counts: Counter[str],
    target_counts: Counter[str],
    exposure_counts: Counter[str],
) -> dict[str, dict[str, int]]:
    repos = sorted(set(source_counts) | set(target_counts) | set(exposure_counts))
    return {
        repo: {
            "source_candidates": source_counts[repo],
            "targets": target_counts[repo],
            "exposures": exposure_counts[repo],
        }
        for repo in repos
    }
