"""Fresh offline assessments of selected frozen accepted parents.

Uses the existing production normalization/candidate gate and fixed three slots.
No model, cloud connection, rejected-candidate reuse, seed changes or waivers.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re

from analyze_coverage import RUNS, read, write_once, hashed
from replay_general_repairs_v3 import PROJECT, binding
import replay_v4_parents_v17 as implementation
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.engine import verify_engine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--samples', nargs='+')
    parser.add_argument('--only-historical-passed', action='store_true')
    parser.add_argument('--workers', type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+', s) for s in (args.batch, args.output)):
        raise ValueError('single_safe_batch_and_output_names_required')
    output, batch = RUNS / args.output, RUNS / args.batch
    if output.exists():
        raise ValueError('choose_new_immutable_output')
    checkpoint = read(batch / 'checkpoint.json')
    if checkpoint['status'] != 'completed':
        raise ValueError('completed_frozen_batch_required')
    samples = read(batch / 'samples.json')
    if args.samples:
        wanted = set(args.samples)
        if len(wanted) != len(args.samples) or not wanted <= {s['id'] for s in samples}:
            raise ValueError('invalid_sample_selection')
        samples = [s for s in samples if s['id'] in wanted]
    if args.only_historical_passed:
        samples = [s for s in samples if checkpoint['results'][s['id']]['passed']]
    if not samples:
        raise ValueError('nonempty_sample_selection_required')
    settings = load_settings(project_root=PROJECT, environ={})
    runtime, core = profile(settings), binding()
    inputs = {p.relative_to(RUNS).as_posix(): hashed(p) for p in sorted(batch.rglob('*'))
              if p.is_file() and p.name != '.execution.lock'}
    write_once(output / 'protocol.json', {
        'scope': 'offline_frozen_accepted_parent_replay_not_fresh_generation',
        'batch': args.batch, 'samples': len(samples), 'selected_samples': [s['id'] for s in samples],
        'browser_workers': args.workers, 'max_rule_proposals': 3,
        'model_calls': 0, 'cloud_database_access': False, 'unknown_model_calls_retried': False,
        'historical_results_replaced': False, 'threshold_or_budget_changed': False,
        'rejected_model_candidates_used': False, 'implementation_sha256': core,
        'inputs_sha256': inputs, 'engine': verify_engine(settings.repository_root),
        'script_sha256': hashed(Path(__file__)), 'helper_sha256': hashed(Path(implementation.__file__)),
        'browser': runtime['browser']})
    for name, digest in core.items():
        write_once(output / 'implementation' / name, (PROJECT / name).read_bytes().decode('utf-8'))
        if hashed(output / 'implementation' / name) != digest:
            raise ValueError('snapshot_implementation_hash_mismatch')
    # The reused helper's only batch selection is its frozen artifact root.
    # Do not invoke its v4-specific main or relabel a v5 result as a v4 result.
    implementation.BATCH = batch
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(implementation.replay, s, output, settings, runtime): s for s in samples}
        for future in as_completed(pending):
            sample = pending[future]
            try:
                result = future.result()
            except Exception as error:
                result = {'sample_id': sample['id'], 'component': sample['component_name'],
                          'status': 'replay_error', 'effective_passed': False,
                          'error_type': type(error).__name__, 'error': str(error)}
                write_once(output / sample['slug'] / 'error.json', result)
            results.append(result)
            write_once(output / 'progress' / f'{len(results):03d}.json', result)
            print(json.dumps({'completed': len(results), 'sample': result['sample_id'],
                'status': result['status'], 'passed': result['effective_passed'],
                'codes': result.get('effective_codes', []), 'error_type': result.get('error_type')},
                ensure_ascii=True), flush=True)
    if binding() != core:
        raise ValueError('implementation_changed_during_replay')
    for relative, digest in inputs.items():
        if hashed(RUNS / relative) != digest:
            raise ValueError('historical_input_changed')
    results.sort(key=lambda r: r['sample_id'])
    summary = {'scope': 'offline_frozen_accepted_parent_replay_not_real_model_rate',
        'batch': args.batch, 'samples': len(results),
        'effective_passed': sum(r['effective_passed'] for r in results),
        'fresh_baseline_passed': sum(bool(r.get('fresh_baseline_passed')) for r in results),
        'historical_pass_now_failed': [r['sample_id'] for r in results
                                     if r.get('historical_passed') and not r['effective_passed']],
        'newly_passed': [r['sample_id'] for r in results
                         if not r.get('historical_passed') and r['effective_passed']],
        'status_counts': dict(Counter(r['status'] for r in results)),
        'remaining_codes': dict(Counter(c for r in results if not r['effective_passed']
                                       for c in r.get('effective_codes', []))),
        'model_calls': 0, 'cloud_database_access': False, 'historical_files_unchanged': len(inputs),
        'implementation_unchanged': True, 'real_batch_passed_unchanged': sum(
            r['passed'] for r in checkpoint['results'].values())}
    write_once(output / 'results.json', results)
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps(summary, ensure_ascii=True), flush=True)
    return 0 if not any(r['status'] == 'replay_error' for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
