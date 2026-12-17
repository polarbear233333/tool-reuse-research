#!/usr/bin/env python3
"""Wait for the configured DeepSeek endpoint and resume one frozen pilot only."""
from __future__ import annotations

import argparse
import fcntl
import os
import re
import signal
import subprocess
import time
import urllib.error
from pathlib import Path

import cepd_class_prior_harness as harness

ROOT = harness.ROOT
HALT = False
COMPLETE = {'pilot_completed', 'pilot_completed_with_fallback'}


def signal_stop(signum, frame) -> None:
    global HALT
    HALT = True


def persist(folder: Path, state: dict, status: str, **fields) -> None:
    state.update(status=status, updated_at=harness.now(), **fields)
    harness.write_json(folder / 'state.json', state)


def check_endpoint(api_base: str) -> dict:
    models = {harness.GENERALIZER_MODEL.split('/', 1)[-1], harness.CONSUMER_MODEL.split('/', 1)[-1]}
    return {model: harness.api_smoke(api_base, model) for model in sorted(models)}


def verify_checks(run_id: str) -> None:
    directory = ROOT / 'runs/cepd-class-prior' / run_id
    summary = harness.read_json(directory / 'summary.json')
    manifest = harness.read_json(directory / 'run_manifest.json')
    if summary.get('status') != 'offline_validation_passed':
        raise ValueError('offline validation must pass before installing a watcher')
    for relative, expected in manifest.get('source_hashes', {}).items():
        path = (ROOT / relative).resolve()
        if not path.is_relative_to(ROOT.resolve()) or harness.file_hash(path) != expected:
            raise ValueError('validated source changed; rerun offline validation')
    if not manifest.get('source_hashes'):
        raise ValueError('validation lacks frozen source hashes')
    blueprint = (ROOT / manifest['blueprint']).resolve()
    if not blueprint.is_relative_to(ROOT.resolve()) or harness.file_hash(blueprint) != manifest['blueprint_sha256']:
        raise ValueError('validated blueprint changed')
    feedback = manifest['development_source']
    for name in ('manifest', 'ledger'):
        path = (ROOT / feedback[name]).resolve()
        if not path.is_relative_to(ROOT.resolve()) or harness.file_hash(path) != feedback[f'{name}_sha256']:
            raise ValueError('validated development source changed')
    for capability, expected in manifest['baseline_candidate_hashes'].items():
        path = ROOT / 'data/cepd/generalized' / manifest['baseline_variant'] / f'{capability}.json'
        if harness.file_hash(path) != expected:
            raise ValueError('validated baseline candidate changed')


def wait_interval(folder: Path, seconds: int) -> None:
    deadline = time.monotonic() + seconds
    while not HALT and not (folder / 'STOP').exists() and time.monotonic() < deadline:
        time.sleep(min(5, max(0, deadline - time.monotonic())))


def run_pilot(folder: Path, args: argparse.Namespace, state: dict) -> tuple[int, dict]:
    pilot_dir = ROOT / 'runs/cepd-class-prior' / args.run_id
    command = [str(harness.PYTHON), str(ROOT / 'scripts/cepd_class_prior_harness.py'),
               '--run-id', args.run_id, '--proxy-port', str(args.proxy_port), '--keep-proxy']
    if args.prior_variant:
        command.extend(['--prior-variant', args.prior_variant])
    if (pilot_dir / 'run_manifest.json').exists():
        command.append('--resume')
    with (folder / 'pilot.log').open('a', encoding='utf-8') as log:
        process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        persist(folder, state, 'experiment_running', harness_pid=process.pid,
                experiment_root=str(pilot_dir.relative_to(ROOT)), experiment_running=True)
        while process.poll() is None:
            if HALT or (folder / 'STOP').exists():
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=15)
                return process.returncode, {'status': 'stopped'}
            time.sleep(5)
    summary_path = pilot_dir / 'summary.json'
    summary = harness.read_json(summary_path) if summary_path.exists() else {'status': 'missing_summary'}
    return process.returncode, summary


def supervise(folder: Path, args: argparse.Namespace, state: dict) -> int:
    api_base = f'http://127.0.0.1:{args.proxy_port}/v1'
    while state.get('checks', 0) < args.max_checks:
        if HALT or (folder / 'STOP').exists():
            persist(folder, state, 'stopped')
            return 0
        state['checks'] = state.get('checks', 0) + 1
        try:
            verify_checks(args.checks_run_id)
            smoke = check_endpoint(api_base)
        except Exception as error:
            code = getattr(error, 'code', None)
            status = 'waiting_for_balance' if code == 402 else 'waiting_for_api'
            if code in (401, 403) or isinstance(error, ValueError):
                persist(folder, state, 'failed_closed', error_type=type(error).__name__, http_status=code)
                return 3
            persist(folder, state, status, http_status=code, error_type=type(error).__name__,
                    experiment_running=False, next_check_in_seconds=args.poll_seconds)
            harness.event(folder, status, check=state['checks'], http_status=code)
            wait_interval(folder, args.poll_seconds)
            continue
        persist(folder, state, 'models_available', live_smoke=smoke)
        code, summary = run_pilot(folder, args, state)
        status = summary.get('status')
        persist(folder, state, status, harness_returncode=code, harness_pid=None, experiment_running=False)
        if code == 0 and status in COMPLETE:
            return 0
        if status != 'waiting_for_balance':
            return 3
        wait_interval(folder, args.poll_seconds)
    persist(folder, state, 'wait_budget_exhausted', experiment_running=False)
    return 3


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--watch-id', required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--checks-run-id', required=True)
    parser.add_argument('--proxy-port', type=int, default=4152)
    parser.add_argument('--prior-variant', default='')
    parser.add_argument('--poll-seconds', type=int, default=1800)
    parser.add_argument('--max-checks', type=int, default=48)
    args = parser.parse_args()
    for value in (args.watch_id, args.run_id, args.checks_run_id):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', value):
            raise SystemExit('invalid run ID')
    if args.watch_id == args.run_id or args.watch_id == args.checks_run_id:
        raise SystemExit('watch, experiment and validation directories must be distinct')
    if args.prior_variant and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,159}', args.prior_variant):
        raise SystemExit('invalid prior variant')
    if not 300 <= args.poll_seconds <= 86400 or not 1 <= args.max_checks <= 336:
        raise SystemExit('poll interval or check budget is out of bounds')
    if not harness.GENERALIZER_MODEL.startswith('deepseek-') or not harness.CONSUMER_MODEL.split('/', 1)[-1].startswith('deepseek-'):
        raise SystemExit('this watcher only resumes DeepSeek experiments')
    verify_checks(args.checks_run_id)
    folder = ROOT / 'runs/cepd-class-prior' / args.watch_id
    folder.mkdir(parents=True, exist_ok=True)
    signal.signal(signal.SIGTERM, signal_stop)
    signal.signal(signal.SIGINT, signal_stop)
    with (folder / 'watch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state_path = folder / 'state.json'
        state = harness.read_json(state_path) if state_path.exists() else {}
        protocol = vars(args)
        if state and state.get('protocol') != protocol:
            raise SystemExit('watch protocol is frozen')
        if state.get('status') in COMPLETE | {'wait_budget_exhausted', 'failed_closed', 'stopped'}:
            return 0
        state.update(schema='cepd-class-prior-watch-v1', pid=os.getpid(), protocol=protocol,
                     raw_api_key_persisted=False, raw_api_key_logged=False)
        harness.write_json(folder / 'state.json', state)
        return supervise(folder, args, state)


if __name__ == '__main__':
    raise SystemExit(main())
