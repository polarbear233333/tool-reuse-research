"""Repair adaptive producers, then gate feedback-only evaluation on short real-invocation smoke."""
from __future__ import annotations

import argparse
import fcntl
import re
from pathlib import Path

import cepd_class_prior_harness as harness

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--api-base', default='http://127.0.0.1:4152/v1')
    parser.add_argument('--prior-variant', default='deepseek-v4-pro-prior-pilot-20261025-r3')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', args.run_id):
        raise ValueError('invalid run ID')
    directory = ROOT / 'runs/cepd-class-prior' / args.run_id
    if args.resume and not (directory / 'exposure_manifest.json').exists():
        raise ValueError('resume requires an existing frozen exposure manifest')
    if directory.exists() and any(directory.iterdir()) and not args.resume:
        raise ValueError('refusing to overwrite existing experiment; explicit resume or a new run required')
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / 'exposure.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        sources = ['scripts/cepd_feedback_exposure.py', 'scripts/cepd_probe_templates.py',
                   'scripts/cepd_adaptive_feedback.py', 'scripts/cepd_consumer_pipeline.py',
                   'scripts/cepd_class_prior_harness.py', 'scripts/cepd_auto_pipeline.py',
                   'configs/mini_swe_agent/swebench_transfer_tool_reuse.yaml']
        manifest = {'schema': 'cepd-feedback-exposure-round-v1', 'run_id': args.run_id,
            'api_base': args.api_base, 'consumer_model': harness.CONSUMER_MODEL,
            'generalizer_model': harness.GENERALIZER_MODEL, 'prior_variant': args.prior_variant,
            'sources': {source: harness.file_hash(ROOT / source) for source in sources},
            'parents': {variant: harness.validate_candidate(variant)
                        for variant in [harness.BASELINE_VARIANT, args.prior_variant]},
            'development_sources': {str(path.relative_to(ROOT)): harness.file_hash(path)
                                    for path in [harness.DEV_MANIFEST, harness.DEV_LEDGER]},
            'protocol': {'consumer_arms': ['feedback_only'], 'smoke_steps': 8, 'full_steps': 120,
                         'seeds': 1, 'expand_tasks': False, 'require_real_invocations': True,
                         'forced_use': False, 'confirmation_enabled': False,
                         'template_backend': 'reviewed closed catalog; additions only; not unrestricted synthesis'},
            'development_only': True}
        path = directory / 'exposure_manifest.json'
        if path.exists() and harness.read_json(path) != manifest:
            raise ValueError('frozen sources, parents or protocol changed; use a new round')
        harness.write_json(path, manifest)
        checkpoint_path = directory / 'checkpoint.json'
        checkpoint = harness.read_json(checkpoint_path) if checkpoint_path.exists() else {'producer': {}, 'consumer': {}}
        summary_path = directory / 'summary.json'
        if summary_path.exists() and harness.read_json(summary_path).get('status') in {'exposure_smoke_failed', 'feedback_validation_complete'}:
            return 0
        try:
            if not checkpoint.get('preflight'):
                checkpoint['preflight'] = harness.preflight(directory, harness.BLUEPRINT, args.api_base)
                harness.write_json(checkpoint_path, checkpoint)
            for arm, parent in [('feedback_only', harness.BASELINE_VARIANT), ('prior_feedback', args.prior_variant)]:
                if arm not in checkpoint['producer']:
                    variant = 'deepseek-v4-pro-' + arm.replace('_', '-') + '-' + args.run_id
                    checkpoint['producer'][arm] = harness.invoke_feedback(directory, parent, variant, arm, args.api_base, args.run_id)
                    harness.write_json(checkpoint_path, checkpoint)
            feedback = checkpoint['producer']['feedback_only']
            if feedback['materialized']['fallback']:
                raise RuntimeError('feedback-only template generation failed; refuse fallback consumer exposure')
            variant = feedback['materialized']['variant']
            checks = harness.validate_candidate(variant)
            checks_path = directory / 'candidate-checks.json'
            if checks_path.exists() and harness.read_json(checks_path) != checks:
                raise ValueError('frozen feedback-only candidate changed')
            harness.write_json(checks_path, checks)
            if 'feedback_only' not in checkpoint['consumer']:
                checkpoint['consumer']['feedback_only'] = harness.invoke_consumer(
                    directory, variant, args.api_base, 'feedback_only', resume=args.resume, step_limit=120, smoke_steps=8)
                harness.write_json(checkpoint_path, checkpoint)
            result = checkpoint['consumer']['feedback_only']
            status = 'exposure_smoke_failed' if result['state']['status'] == 'exposure_smoke_failed' else 'feedback_validation_complete'
            harness.write_json(summary_path, {'status': status, 'producer': checkpoint['producer'],
                'consumer': checkpoint['consumer'], 'development_only': True,
                'independent_confirmation_opened': False, 'updated_at': harness.now()})
            harness.event(directory, 'feedback exposure round completed', status=status)
            return 0
        except Exception as error:
            status = 'waiting_for_balance' if getattr(error, 'code', None) == 402 else 'failed'
            harness.write_json(summary_path, {'status': status, 'error_type': type(error).__name__,
                'error': re.sub(r'(?i)sk-[A-Za-z0-9_-]{8,}', '[REDACTED]', str(error)[:600]),
                'development_only': True, 'updated_at': harness.now()})
            raise


if __name__ == '__main__':
    raise SystemExit(main())
