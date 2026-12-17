#!/usr/bin/env python3
"""Frozen, modestly expanded paired development evaluation; no producer updates."""
from __future__ import annotations

import argparse
import copy
import fcntl
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

import cepd_class_prior_harness as harness
import cepd_consumer_pipeline as consumer

ROOT = Path(__file__).resolve().parents[1]
SOURCE_RUN = 'pilot-20261026-r13'
VARIANT = 'deepseek-v4-pro-feedback-only-pilot-20261026-r13'
SALT = 'cepd-expand-20261026-v1:'
ORIGINAL_SPLITS = copy.deepcopy(consumer.CAPABILITIES)
HISTORY = ['class_r1_summary.json', 'class_sympy_printer_summary.json',
           'class_sympy_evalf_summary.json', 'class_pipeline_queue.json']
ORM_PATTERN = r'\b(?:queryset|querysets|aggregate|aggregation|annotate|annotations|orm|subquery|filteredrelation|prefetch_related|select_related)\b'
RUNTIME = ['scripts/cepd_expanded_development.py', 'scripts/cepd_consumer_pipeline.py',
           'scripts/cepd_class_prior_harness.py', 'scripts/cepd_resource_ledger.py',
           consumer.PROMPT, consumer.ENVIRONMENT, 'src/tool_reuse/mini_swe_agent/runs.py',
           'src/tool_reuse/mini_swe_agent/environment.py', 'src/tool_reuse/mini_swe_agent/agent.py',
           'src/tool_reuse/reusable_tools.py', 'src/tool_reuse/schema.py']


def task_ids(value) -> set[str]:
    if isinstance(value, str):
        return {value} if re.fullmatch(r'(django__django|sympy__sympy)-[0-9]+', value) else set()
    if isinstance(value, dict):
        return set().union(*(task_ids(item) for item in value.values()))
    if isinstance(value, list):
        return set().union(*(task_ids(item) for item in value))
    return set()


def ranked(tasks: list[str]) -> list[str]:
    return sorted(set(tasks), key=lambda task: hashlib.sha256((SALT + task).encode()).hexdigest())


def design_splits(rows: list[dict], history: list[dict], provenance: set[str]) -> dict:
    excluded = task_ids(ORIGINAL_SPLITS) | task_ids(history) | provenance
    eligible = ranked([row['instance_id'] for row in rows if row['repo'] == 'django/django'
        and row['instance_id'] not in excluded and re.search(ORM_PATTERN, row['problem_statement'], re.I)])
    if len(eligible) < 8:
        raise ValueError('insufficient eligible ORM tasks; do not substitute training or outcome-selected tasks')
    additions = {'django_orm': eligible[:8],
                 'sympy_printer': ranked(ORIGINAL_SPLITS['sympy_printer']['test'])[:4]}
    splits = copy.deepcopy(ORIGINAL_SPLITS)
    cohorts = {}
    for capability, spec in splits.items():
        added = additions[capability]
        if set(added) & provenance:
            raise ValueError('new evaluation task overlaps candidate evidence')
        cohorts[capability] = {'previously_exposed': list(spec['validation']), 'added_exploratory': added}
        spec['validation'] += added
        spec['test'] = [task for task in spec['test'] if task not in added]
        phases = [set(spec[phase]) for phase in ['train', 'validation', 'test']]
        if len(spec['validation']) != len(set(spec['validation'])) or any(
                phases[left] & phases[right] for left, right in [(0, 1), (0, 2), (1, 2)]):
            raise ValueError('expanded split overlap or duplicate task')
    return {'capabilities': splits, 'cohorts': cohorts, 'eligible_orm_ranked': eligible,
            'excluded_tasks': sorted(excluded),
            'reclassified_sympy_confirmation_to_exploratory': additions['sympy_printer'],
            'remaining_reserved': {capability: spec['test'] for capability, spec in splits.items()}}


def wilson(successes: int, total: int) -> list[float]:
    if total <= 0 or not 0 <= successes <= total:
        raise ValueError('invalid binomial counts')
    score = 1.959963984540054
    rate = successes / total
    denominator = 1 + score * score / total
    center = (rate + score * score / (2 * total)) / denominator
    radius = score * math.sqrt(rate * (1 - rate) / total + score * score / (4 * total * total)) / denominator
    return [max(0.0, center - radius), min(1.0, center + radius)]


def paired_statistics(rows: list[dict], expected: list[str]) -> dict:
    if not expected or len(set(expected)) != len(expected):
        raise ValueError('expected tasks must be nonempty and unique')
    pairs = {task: {} for task in expected}
    for row in rows:
        task, arm = row['task'], row['arm']
        if task not in pairs or arm not in {'empty', 'auto'} or arm in pairs[task]:
            raise ValueError('unexpected or duplicate paired assignment')
        evaluation = row.get('evaluation', {})
        if evaluation.get('status') != 'complete' or type(evaluation.get('resolved')) is not bool:
            raise ValueError('official evaluation is incomplete; do not impute failures')
        pairs[task][arm] = row
    if any(set(pair) != {'empty', 'auto'} for pair in pairs.values()):
        raise ValueError('missing fresh paired assignment')
    counts = {'both_resolved': 0, 'empty_only': 0, 'auto_only': 0, 'neither_resolved': 0}
    for pair in pairs.values():
        empty, auto = (pair[arm]['evaluation']['resolved'] for arm in ['empty', 'auto'])
        label = 'both_resolved' if empty and auto else 'empty_only' if empty else 'auto_only' if auto else 'neither_resolved'
        counts[label] += 1
    total = len(pairs)
    arms = {}
    for arm in ['empty', 'auto']:
        assigned = [pair[arm] for pair in pairs.values()]
        successes = sum(row['evaluation']['resolved'] for row in assigned)
        arms[arm] = {'resolved': successes, 'tasks': total, 'rate': successes / total,
            'wilson_95_percent': wilson(successes, total),
            'input_tokens': sum(row['input_tokens'] for row in assigned),
            'tool_invocations': sum(row['tool_invocations'] for row in assigned),
            'tasks_with_invocations': sum(row['tool_invocations'] > 0 for row in assigned)}
    discordant = counts['empty_only'] + counts['auto_only']
    lower = min(counts['empty_only'], counts['auto_only'])
    probability = min(1.0, 2 * sum(math.comb(discordant, index) for index in range(lower + 1)) / 2 ** discordant) if discordant else 1.0
    return {'tasks': total, 'arms': arms, 'paired_outcomes': counts,
            'accuracy_difference_auto_minus_empty': arms['auto']['rate'] - arms['empty']['rate'],
            'exact_mcnemar_two_sided_p': probability,
            'input_change_fraction': arms['auto']['input_tokens'] / arms['empty']['input_tokens'] - 1 if arms['empty']['input_tokens'] else None,
            'statistical_scope': 'exploratory paired descriptions, no multiplicity adjustment or noninferiority claim; rate intervals are not a paired difference interval'}


def create_protocol(api_base: str, run_id: str) -> dict:
    from datasets import load_dataset
    checks = harness.validate_candidate(VARIANT)
    source = ROOT / 'runs/cepd-class-prior' / SOURCE_RUN
    if checks != harness.read_json(source / 'candidate-checks.json'):
        raise ValueError('r13 frozen candidate changed')
    provenance = set()
    for capability in checks['capabilities']:
        artifact = harness.read_json(ROOT / checks['capabilities'][capability]['path'])
        provenance.update(task_ids(artifact['result']))
    history = [harness.read_json(ROOT / 'data/verified_gpt55' / name) for name in HISTORY]
    dataset = load_dataset('princeton-nlp/SWE-Bench_Verified', split='test')
    metadata = [{'instance_id': row['instance_id'], 'repo': row['repo'],
                 'problem_statement': row['problem_statement'], 'base_commit': row['base_commit']} for row in dataset]
    design = design_splits(metadata, history, provenance)
    selected = {task for spec in design['capabilities'].values() for task in spec['validation']}
    return {'schema': 'cepd-expanded-development-v1', 'run_id': run_id, 'source_run': SOURCE_RUN,
        'variant': VARIANT, 'candidate_checks': checks, 'api_base': api_base,
        'consumer_model': harness.CONSUMER_MODEL, 'development_only': True,
        'independent_confirmation_opened': False, 'design': design,
        'sampling': {'ordering': 'sha256(salt + instance_id)', 'salt': SALT,
                     'orm_public_issue_regex': ORM_PATTERN, 'uses_outcomes_or_patches': False},
        'dataset_fingerprint': dataset._fingerprint,
        'selected_metadata': {row['instance_id']: {'repo': row['repo'], 'base_commit': row['base_commit'],
            'issue_sha256': hashlib.sha256(row['problem_statement'].encode()).hexdigest(),
            'title': row['problem_statement'].splitlines()[0]} for row in metadata if row['instance_id'] in selected},
        'protocol': {'tasks': len(selected), 'paired_episodes': 2 * len(selected), 'seeds': 1,
            'smoke_steps': 8, 'full_steps': 120, 'workers': 4, 'max_infrastructure_attempts': 3,
            'forced_use': False, 'producer_updates': False, 'history_controls_reused': False,
            'fixed_full_run_no_outcome_based_early_stopping': True, 'real_invocations_required': True},
        'sources': {name: harness.file_hash(ROOT / name) for name in RUNTIME},
        'history_sources': {name: harness.file_hash(ROOT / 'data/verified_gpt55' / name) for name in HISTORY}}


def configure(protocol: dict, directory: Path) -> None:
    consumer.RUN = directory / 'consumer/feedback_only'
    consumer.API = protocol['api_base']
    consumer.MODEL = protocol['consumer_model']
    consumer.CANDIDATE_VARIANT = protocol['variant']
    consumer.CAPABILITIES = copy.deepcopy(protocol['design']['capabilities'])
    consumer.WORKERS = protocol['protocol']['workers']
    consumer.HALT = False
    consumer.EXPERIMENT_CONTEXT = {'experiment': 'expanded-exploratory-development',
        'harness_run': protocol['run_id'], 'candidate_variant': protocol['variant'],
        'baseline': 'new paired empty control for every task, never borrowed from r13',
        'producer_updates': False, 'independent_confirmation_opened': False,
        'split_audit': protocol['design'],
        'limitations': ['18 tasks, one stochastic sample per arm; still exploratory, not decisive accuracy evidence',
            'six original DEV tasks are adaptively exposed; report separately from twelve additions',
            'four previously reserved SymPy tasks permanently reclassified as exploratory; not independent confirmation',
            'historical corpus exposure may exist; no pristine-data claim',
            'Django includes a broader issue-text-defined ORM surface, not only the original narrow query cases',
            'same frozen r13 candidate and models; no probe or prompt tuning during this round',
            'four workers share compute; wall time is not directly comparable to the two-worker r13 run',
            'cumulative input tokens include cached input; not a dollar cost or single context size']}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--api-base', default='http://127.0.0.1:4152/v1')
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', args.run_id):
        raise ValueError('invalid run ID')
    os.environ.update(HF_DATASETS_OFFLINE='1', HF_HUB_OFFLINE='1')
    directory = ROOT / 'runs/cepd-class-prior' / args.run_id
    path = directory / 'expanded_protocol.json'
    if args.resume and not path.exists():
        raise ValueError('resume requires an existing frozen protocol')
    if directory.exists() and any(directory.iterdir()) and not args.resume:
        raise ValueError('existing round requires explicit resume')
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'expanded.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        protocol = create_protocol(args.api_base, args.run_id)
        if path.exists() and harness.read_json(path) != protocol:
            raise ValueError('frozen protocol, sources, candidate or selection changed; use a new round')
        harness.write_json(path, protocol)
        summary_path = directory / 'summary.json'
        if summary_path.exists() and harness.read_json(summary_path).get('status') in {
                'expanded_development_complete', 'exposure_smoke_failed'}:
            return 0
        configure(protocol, directory)
        argv = [str(Path(__file__)), '--validation-only', '--step-limit', '120', '--exposure-smoke-steps', '8']
        if args.prepare_only:
            argv.append('--prepare-only')
        if args.resume:
            argv.append('--resume-billing')
        previous = sys.argv
        sys.argv = argv
        try:
            returncode = consumer.main()
        finally:
            sys.argv = previous
        state = consumer.read_json(consumer.RUN / 'state.json')
        summary = {'status': state.get('status'), 'consumer_returncode': returncode,
            'development_only': True, 'independent_confirmation_opened': False,
            'updated_at': harness.now(), 'protocol_path': str(path.relative_to(ROOT))}
        if state.get('status') == 'validation_complete':
            for name, expected in protocol['sources'].items():
                if harness.file_hash(ROOT / name) != expected:
                    raise ValueError('runtime source changed during experiment')
            if harness.validate_candidate(VARIANT) != protocol['candidate_checks']:
                raise ValueError('candidate changed during experiment')
            ledger = harness.read_json(consumer.RUN / 'validation_ledger.json')
            reports = {}
            for capability, cohorts in protocol['design']['cohorts'].items():
                tasks = protocol['design']['capabilities'][capability]['validation']
                subsets = {'all': tasks, **cohorts}
                reports[capability] = {cohort: paired_statistics(
                    [row for row in ledger['rows'] if row['capability'] == capability and row['task'] in selected], selected)
                    for cohort, selected in subsets.items()}
            selection = harness.read_json(consumer.RUN / 'selection.json')
            harness.write_json(directory / 'paired_statistics.json', {'capabilities': reports,
                'selection': selection, 'development_only': True,
                'ledger_sha256': harness.file_hash(consumer.RUN / 'validation_ledger.json')})
            summary.update(status='expanded_development_complete', statistics=reports,
                selected_capabilities=selection['selected_capabilities'])
        harness.write_json(summary_path, summary)
        return returncode


if __name__ == '__main__':
    raise SystemExit(main())
