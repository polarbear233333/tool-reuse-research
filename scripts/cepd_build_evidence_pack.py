#!/usr/bin/env python3
"""Build auditable CEPD producer evidence packs from frozen training splits."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "verified_gpt55"
OUT = ROOT / "data" / "cepd" / "production" / "weak"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def splits() -> dict[str, list[str]]:
    django = json.loads((DATA / "class_r1_summary.json").read_text(encoding="utf-8"))
    printer = json.loads((DATA / "class_sympy_printer_summary.json").read_text(encoding="utf-8"))
    evalf = json.loads((DATA / "class_sympy_evalf_summary.json").read_text(encoding="utf-8"))
    return {
        "django_url": django["classes"]["django_url"]["train"],
        "django_orm": django["classes"]["django_orm"]["train"],
        "sympy_printer": printer["train"],
        "sympy_evalf": evalf["train"],
    }


def frozen_production_records() -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    for path in sorted((ROOT / "runs").glob("verified-prod-gpt55-*/tools.jsonl")):
        task_id = path.parent.name.split("-", 4)[-1]
        for row in load_jsonl(path):
            code = str(row.get("command_template") or row.get("code") or "")
            if code:
                records.setdefault(task_id, {**row, "artifact_path": str(path.relative_to(ROOT))})
    return records


def main() -> int:
    from datasets import load_dataset

    annotated = {row["task_id"]: row for row in load_jsonl(DATA / "annotated_tools.jsonl")}
    frozen = frozen_production_records()
    dataset = load_dataset("princeton-nlp/SWE-Bench_Verified", split="test")
    issues = {row["instance_id"]: row["problem_statement"] for row in dataset}
    OUT.mkdir(parents=True, exist_ok=True)
    summary: dict[str, Any] = {"schema": "cepd-producer-evidence-v1", "capabilities": {}}
    for capability, task_ids in splits().items():
        rows = []
        missing = []
        for task_id in task_ids:
            source = frozen.get(task_id)
            source_kind = "frozen_verified_prod"
            if source is None:
                source = annotated.get(task_id)
                source_kind = "annotated_production_fallback"
            if source is None:
                missing.append(task_id)
                continue
            code = str(source.get("command_template") or source.get("code") or "")
            if not code:
                missing.append(task_id)
                continue
            rows.append({
                "capability": capability,
                "task_id": task_id,
                "tool_name": source.get("name") or source.get("tool_name") or source.get("tool_id"),
                "description": source.get("description") or source.get("what_it_does"),
                "code": code,
                "code_sha256": sha256(code),
                "source_kind": source_kind,
                "artifact_path": source.get("artifact_path", "data/verified_gpt55/annotated_tools.jsonl"),
                "problem_statement": issues.get(task_id, ""),
            })
        issue_only = [
            {"task_id": task_id, "problem_statement": issues.get(task_id, "")}
            for task_id in missing
        ]
        output = OUT / f"{capability}.jsonl"
        output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
        summary["capabilities"][capability] = {
            "train_tasks": len(task_ids),
            "producer_scripts": len(rows),
            "missing_train_tasks": missing,
            "evidence_path": str(output.relative_to(ROOT)),
            "source_counts": {
                kind: sum(row["source_kind"] == kind for row in rows)
                for kind in sorted({row["source_kind"] for row in rows})
            },
            "task_implied_evidence": issue_only,
        }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
