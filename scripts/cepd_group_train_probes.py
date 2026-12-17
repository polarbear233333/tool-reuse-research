#!/usr/bin/env python3
"""Deterministically compose frozen TRAIN probes without adding APIs or examples."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path

import cepd_auto_pipeline as training


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/cepd/generalized/deepseek-v4-pro-grouped-v1"
PARENTS = {"django_orm": "9bbfbd0eff949bb3c5dc8c3a665f47c5a92eec7f130f49c913bf5a1725397167", "sympy_printer": "65323143ba2d767f35bb3bc9430adcadaff767e415e8437f3006aab7e1cc6087"}
GROUPS = {
    "django_orm": [
        ("aggregation", ["suite_conditional_distinct_count", "suite_avg_sum_distinct", "suite_order_by_random_aggregation"], "ORM aggregation SQL structure with conditional/distinct/order interactions; observations, not verdicts."),
        ("query_structure", ["suite_check_constraint_nested_q", "suite_filtered_relation_exclude", "suite_union_ordering_reevaluation", "suite_composed_values_change", "suite_outerref_exclude"], "ORM query structure for nested predicates, relation aliases and composed selects; observations, not verdicts."),
    ],
    "sympy_printer": [
        ("expression_rendering", ["suite_latex_mul_symbol", "suite_matrix_symbol_subtraction"], "Expression rendering across LaTeX, string and pretty printers for scalar products and matrix subtraction; structural observations only."),
        ("settings_codegen", ["suite_nested_printer_settings", "suite_mathematica_extrema"], "Nested printer settings and code-generation paths for Eq, Limit and extrema expressions; structural observations only."),
    ],
}


def compose(scripts: list[str]) -> str:
    return (
        "import json, subprocess, sys\n"
        "scripts = " + repr(scripts) + "\n"
        "observations = []\n"
        "for source in scripts:\n"
        "    process = subprocess.run([sys.executable, '-'], input=source, universal_newlines=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=False)\n"
        "    if process.returncode != 0:\n"
        "        raise RuntimeError('frozen child probe exited nonzero')\n"
        "    payload = json.loads(process.stdout)\n"
        "    if set(payload) != {'observations'}:\n"
        "        raise ValueError('child observation contract')\n"
        "    observations.extend(payload['observations'])\n"
        "print(json.dumps({'observations': observations}, separators=(',', ':')))\n"
    )


def build(capability: str, images: dict[str, str]) -> dict:
    path = ROOT / "data/cepd/generalized/deepseek-v4-pro-auto" / f"{capability}.json"
    source_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    if source_hash != PARENTS[capability]:
        raise ValueError(f"frozen source hash changed: {capability}")
    parent = json.loads(path.read_text())
    if parent.get("schema") != "cepd-auto-passed-training-gate-v1":
        raise ValueError("source candidate lacks train gate")
    candidate = deepcopy(parent["result"])
    suites = {suite["suite_id"]: suite for suite in candidate["micro_suites"]}
    result = []
    for group, names, description in GROUPS[capability]:
        selected = [suites[name] for name in names]
        probe_ids = [probe for suite in selected for probe in suite["probes"]]
        if not 2 <= len(probe_ids) <= 6:
            raise ValueError("group must contain 2-6 frozen probes")
        result.append({"suite_id": f"grouped_{group}", "uncertainty_family": group, "probes": probe_ids, "rationale": "Deterministic union of unchanged TRAIN-gated scripts in isolated child interpreters; no additional APIs or inputs.", "listing": description, "output_budget_tokens": 400, "runtime_budget_ms": 10000, "script": compose([suite["script"] for suite in selected])})
    if sorted(probe for suite in result for probe in suite["probes"]) != sorted(probe for suite in suites.values() for probe in suite["probes"]):
        raise ValueError("composition changed probe membership")
    candidate["micro_suites"] = result
    errors = training.static_gate(candidate, capability)
    if errors:
        raise ValueError(f"composition static gate: {errors}")
    rows, failures = training.replay_candidate(candidate, capability, images)
    replay_path = ROOT / "data/cepd/replay/deepseek-v4-pro-grouped-v1" / f"{capability}.jsonl"
    replay_path.parent.mkdir(parents=True, exist_ok=True)
    replay_path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    if failures:
        raise ValueError(f"composition train replay: {failures}")
    artifact = {"schema": "cepd-auto-passed-training-gate-v1", "capability": capability, "method": "deterministic_train_probe_composition_v1", "parent_candidate_sha256": source_hash, "training_task_ids": training.TRAIN_IDS[capability], "train_replay_rows": len(rows), "result": candidate, "trust_boundary": "Only exact hash-verified scripts from passed parent candidate execute; trusted composition uses subprocess, not newly generated code."}
    OUTPUT.mkdir(parents=True, exist_ok=True)
    destination = OUTPUT / f"{capability}.json"
    text = json.dumps(artifact, ensure_ascii=False, indent=2) + "\n"
    if destination.exists() and destination.read_text() != text:
        raise ValueError("refusing to overwrite grouped frozen candidate")
    destination.write_text(text)
    print(json.dumps({"capability": capability, "path": str(destination.relative_to(ROOT)), "train_replay_rows": len(rows), "suites": len(result), "max_output_bytes": max(row["stdout_bytes"] for row in rows), "max_runtime_seconds": max(row["runtime_s"] for row in rows)}), flush=True)
    return artifact


def main() -> int:
    images, _ = training.load_images()
    for capability in GROUPS:
        missing = [task for task in training.TRAIN_IDS[capability] if task not in images]
        if missing:
            raise ValueError(f"missing TRAIN images: {missing}")
        build(capability, images)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
