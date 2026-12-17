from __future__ import annotations

from collections import Counter, defaultdict
from enum import StrEnum
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from tool_reuse.run_artifacts import write_json
from tool_reuse.schema import Scope


class ToolType(StrEnum):
    ISSUE_REPRO = "issue_repro"
    REPO_PROBE = "repo_probe"
    PUBLIC_API_CHECK = "public_api_check"
    FIXTURE_PROBE = "fixture_probe"
    EXCLUDED = "excluded"


class ExcludeReason(StrEnum):
    BROKEN_CODE = "broken_code"
    PATCH_SCRIPT = "patch_script"
    PLACEHOLDER = "placeholder"
    EXTERNAL_HELPER_MISSING = "external_helper_missing"
    NOT_A_TOOL = "not_a_tool"


class ScopeRelation(StrEnum):
    EXACT = "exact"
    UNDER_GENERALIZED = "under_generalized"
    OVER_GENERALIZED = "over_generalized"
    EXCLUDED = "excluded"


class RationaleBoundary(StrEnum):
    CLEAR = "clear"
    PARTIAL = "partial"
    MISSING = "missing"
    MISLEADING = "misleading"


SCOPE_ORDER = {
    Scope.ISSUE: 0,
    Scope.REPO: 1,
    Scope.FRAMEWORK: 2,
    Scope.GLOBAL: 3,
}
SCOPE_SEQUENCE = [Scope.ISSUE, Scope.REPO, Scope.FRAMEWORK, Scope.GLOBAL]


class ScopeAnnotation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    reference_scope: Scope | None
    tool_type: ToolType
    exclude_reason: ExcludeReason | None = None
    rationale_boundary: RationaleBoundary | None = None
    reason: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_exclusion_fields(self) -> ScopeAnnotation:
        if self.tool_type == ToolType.EXCLUDED:
            if self.reference_scope is not None:
                raise ValueError("excluded annotations must use reference_scope=null")
            if self.exclude_reason is None:
                raise ValueError("excluded annotations must include exclude_reason")
            return self

        if self.reference_scope is None:
            raise ValueError("non-excluded annotations must include reference_scope")
        if self.exclude_reason is not None:
            raise ValueError("non-excluded annotations must use exclude_reason=null")
        return self


class ToolReportRow(BaseModel):
    model_config = ConfigDict(extra="allow")

    task_id: str = Field(min_length=1)
    tool_name: str = Field(min_length=1)
    agent_scope: Scope
    quality_label: str | None = None


def load_scope_annotations(path: Path) -> list[ScopeAnnotation]:
    rows: list[ScopeAnnotation] = []
    seen: set[tuple[str, str]] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                row = ScopeAnnotation.model_validate_json(stripped)
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                msg = f"Invalid scope annotation at {path}:{line_number}: {exc}"
                raise ValueError(msg) from exc
            key = (row.task_id, row.tool_name)
            if key in seen:
                raise ValueError(f"Duplicate scope annotation for {row.task_id}/{row.tool_name}")
            seen.add(key)
            rows.append(row)
    return rows


def load_tool_report_rows(path: Path) -> dict[tuple[str, str], ToolReportRow]:
    rows: dict[tuple[str, str], ToolReportRow] = {}
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                payload = json.loads(stripped)
            except json.JSONDecodeError as exc:
                msg = f"Invalid tool report row at {path}:{line_number}: {exc}"
                raise ValueError(msg) from exc
            if not isinstance(payload, dict):
                raise ValueError(f"Invalid tool report row at {path}:{line_number}: expected JSON object")

            agent_scope = payload.get("self_labeled_scope", payload.get("agent_scope"))
            row_payload = {
                "task_id": payload.get("task_id"),
                "tool_name": payload.get("tool_name"),
                "agent_scope": agent_scope,
                "quality_label": payload.get("quality_label"),
            }
            try:
                row = ToolReportRow.model_validate(row_payload)
            except ValidationError as exc:
                msg = f"Invalid tool report row at {path}:{line_number}: {exc}"
                raise ValueError(msg) from exc

            key = (row.task_id, row.tool_name)
            if key in rows:
                raise ValueError(f"Duplicate tool report row for {row.task_id}/{row.tool_name}")
            rows[key] = row
    return rows


def validate_scope_annotations(*, annotations_path: Path, tools_path: Path) -> dict[str, Any]:
    annotations, tool_rows = _load_validated_inputs(annotations_path=annotations_path, tools_path=tools_path)
    excluded_count = sum(1 for row in annotations if row.tool_type == ToolType.EXCLUDED)
    return {
        "annotations_path": annotations_path.as_posix(),
        "tools_path": tools_path.as_posix(),
        "tool_count": len(tool_rows),
        "total_annotations": len(annotations),
        "analyzable_count": len(annotations) - excluded_count,
        "excluded_count": excluded_count,
    }


def analyze_scope_annotations(
    *,
    annotations_path: Path,
    tools_path: Path,
    output_path: Path | None = None,
) -> dict[str, Any]:
    annotations, tool_rows = _load_validated_inputs(annotations_path=annotations_path, tools_path=tools_path)

    relation_counts: Counter[str] = Counter()
    mistake_counts: Counter[str] = Counter()
    excluded_reasons: Counter[str] = Counter()
    rationale_boundary_counts: Counter[str] = Counter()
    rationale_boundary_by_relation: defaultdict[str, Counter[str]] = defaultdict(Counter)
    rationale_boundary_by_tool_type: defaultdict[str, Counter[str]] = defaultdict(Counter)
    by_tool_type: defaultdict[str, Counter[str]] = defaultdict(Counter)
    confusion_matrix = {
        agent_scope.value: {reference_scope.value: 0 for reference_scope in SCOPE_SEQUENCE}
        for agent_scope in SCOPE_SEQUENCE
    }
    rows: list[dict[str, Any]] = []

    for annotation in annotations:
        tool_row = tool_rows[(annotation.task_id, annotation.tool_name)]
        tool_type = annotation.tool_type.value
        bucket = by_tool_type[tool_type]
        bucket["total"] += 1

        if annotation.tool_type == ToolType.EXCLUDED:
            relation = ScopeRelation.EXCLUDED
            _count_rationale_boundary(
                annotation=annotation,
                relation=relation,
                rationale_boundary_counts=rationale_boundary_counts,
                rationale_boundary_by_relation=rationale_boundary_by_relation,
                rationale_boundary_by_tool_type=rationale_boundary_by_tool_type,
            )
            relation_counts[relation.value] += 1
            excluded_reasons[annotation.exclude_reason.value if annotation.exclude_reason else "unknown"] += 1
            bucket["excluded"] += 1
            rows.append(_analysis_row(annotation, tool_row, relation))
            continue

        reference_scope = annotation.reference_scope
        if reference_scope is None:
            raise ValueError(f"Missing reference_scope for {annotation.task_id}/{annotation.tool_name}")

        relation = derive_scope_relation(tool_row.agent_scope, reference_scope)
        _count_rationale_boundary(
            annotation=annotation,
            relation=relation,
            rationale_boundary_counts=rationale_boundary_counts,
            rationale_boundary_by_relation=rationale_boundary_by_relation,
            rationale_boundary_by_tool_type=rationale_boundary_by_tool_type,
        )
        relation_counts[relation.value] += 1
        confusion_matrix[tool_row.agent_scope.value][reference_scope.value] += 1
        bucket["analyzable"] += 1
        bucket[relation.value] += 1

        if relation != ScopeRelation.EXACT:
            mistake_counts[f"agent_{tool_row.agent_scope.value}_reference_{reference_scope.value}"] += 1

        rows.append(_analysis_row(annotation, tool_row, relation))

    analyzable_count = sum(
        count for relation, count in relation_counts.items() if relation != ScopeRelation.EXCLUDED.value
    )
    exact_count = relation_counts[ScopeRelation.EXACT.value]
    under_count = relation_counts[ScopeRelation.UNDER_GENERALIZED.value]
    over_count = relation_counts[ScopeRelation.OVER_GENERALIZED.value]

    summary = {
        "annotations_path": annotations_path.as_posix(),
        "tools_path": tools_path.as_posix(),
        "output_path": output_path.as_posix() if output_path is not None else None,
        "total_annotations": len(annotations),
        "analyzable_count": analyzable_count,
        "excluded_count": relation_counts[ScopeRelation.EXCLUDED.value],
        "accuracy": _rate(exact_count, analyzable_count),
        "under_generalization_rate": _rate(under_count, analyzable_count),
        "over_generalization_rate": _rate(over_count, analyzable_count),
        "relation_counts": _relation_counts_dict(relation_counts),
        "confusion_matrix": confusion_matrix,
        "mistake_counts": dict(sorted(mistake_counts.items())),
        "by_tool_type": _tool_type_summary(by_tool_type),
        "rationale_boundary_counts": dict(sorted(rationale_boundary_counts.items())),
        "rationale_boundary_by_relation": _nested_counter_dict(rationale_boundary_by_relation),
        "rationale_boundary_by_tool_type": _nested_counter_dict(rationale_boundary_by_tool_type),
        "excluded_reasons": dict(sorted(excluded_reasons.items())),
        "rows": rows,
    }
    if output_path is not None:
        write_json(output_path, summary)
    return summary


def derive_scope_relation(agent_scope: Scope, reference_scope: Scope) -> ScopeRelation:
    agent_order = SCOPE_ORDER[agent_scope]
    reference_order = SCOPE_ORDER[reference_scope]
    if agent_order == reference_order:
        return ScopeRelation.EXACT
    if agent_order < reference_order:
        return ScopeRelation.UNDER_GENERALIZED
    return ScopeRelation.OVER_GENERALIZED


def _load_validated_inputs(
    *,
    annotations_path: Path,
    tools_path: Path,
) -> tuple[list[ScopeAnnotation], dict[tuple[str, str], ToolReportRow]]:
    annotations = load_scope_annotations(annotations_path)
    tool_rows = load_tool_report_rows(tools_path)
    for annotation in annotations:
        key = (annotation.task_id, annotation.tool_name)
        if key not in tool_rows:
            raise ValueError(f"Scope annotation has no matching tool row: {annotation.task_id}/{annotation.tool_name}")
    return annotations, tool_rows


def _analysis_row(annotation: ScopeAnnotation, tool_row: ToolReportRow, relation: ScopeRelation) -> dict[str, Any]:
    return {
        "task_id": annotation.task_id,
        "tool_name": annotation.tool_name,
        "agent_scope": tool_row.agent_scope.value,
        "reference_scope": annotation.reference_scope.value if annotation.reference_scope is not None else None,
        "scope_relation": relation.value,
        "tool_type": annotation.tool_type.value,
        "exclude_reason": annotation.exclude_reason.value if annotation.exclude_reason is not None else None,
        "rationale_boundary": annotation.rationale_boundary.value if annotation.rationale_boundary is not None else None,
        "quality_label": tool_row.quality_label,
        "reason": annotation.reason,
    }


def _relation_counts_dict(counter: Counter[str]) -> dict[str, int]:
    return {
        relation.value: counter[relation.value]
        for relation in [
            ScopeRelation.EXACT,
            ScopeRelation.UNDER_GENERALIZED,
            ScopeRelation.OVER_GENERALIZED,
            ScopeRelation.EXCLUDED,
        ]
    }


def _tool_type_summary(counters: defaultdict[str, Counter[str]]) -> dict[str, dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for tool_type, counter in sorted(counters.items()):
        analyzable = counter["analyzable"]
        summary[tool_type] = {
            "total": counter["total"],
            "analyzable": analyzable,
            "excluded": counter["excluded"],
            "exact": counter[ScopeRelation.EXACT.value],
            "under_generalized": counter[ScopeRelation.UNDER_GENERALIZED.value],
            "over_generalized": counter[ScopeRelation.OVER_GENERALIZED.value],
            "accuracy": _rate(counter[ScopeRelation.EXACT.value], analyzable),
        }
    return summary


def _count_rationale_boundary(
    *,
    annotation: ScopeAnnotation,
    relation: ScopeRelation,
    rationale_boundary_counts: Counter[str],
    rationale_boundary_by_relation: defaultdict[str, Counter[str]],
    rationale_boundary_by_tool_type: defaultdict[str, Counter[str]],
) -> None:
    if annotation.rationale_boundary is None:
        return
    boundary = annotation.rationale_boundary.value
    rationale_boundary_counts[boundary] += 1
    rationale_boundary_by_relation[relation.value][boundary] += 1
    rationale_boundary_by_tool_type[annotation.tool_type.value][boundary] += 1


def _nested_counter_dict(counters: defaultdict[str, Counter[str]]) -> dict[str, dict[str, int]]:
    return {key: dict(sorted(counter.items())) for key, counter in sorted(counters.items())}


def _rate(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return numerator / denominator
