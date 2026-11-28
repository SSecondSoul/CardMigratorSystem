"""Assess all 124 source-matched historical passing witnesses, not pooled rates.

Optional cache must be sealed, same-core full v5 replay. Each reused result is
bound to exactly the same source, accepted parent, SSM, props, actions and gate.
No unknown result is resent and no historical report is edited.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from analyze_coverage import RUNS, read, write_once, hashed, inside
from replay_general_repairs_v3 import PROJECT, binding
import replay_v4_parents_v17 as replay_impl
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

CATALOG = RUNS / 'v1_v5_passing_controls_v18_20261128'


def sealed(folder):
    for line in (folder / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        if hashed(inside(folder / relative, folder)) != digest:
            raise ValueError('immutable_evidence_changed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--cache-v5-replay')
    args = parser.parse_args()
    for name in (args.output, args.cache_v5_replay):
        if name and not re.fullmatch(r'[a-zA-Z0-9_-]+', name):
            raise ValueError('safe_single_folder_names_required')
    output = RUNS / args.output
    if output.exists():
        raise ValueError('choose_new_immutable_output')
    sealed(CATALOG)
    controls = read(CATALOG / 'controls.json')
    inputs = read(CATALOG / 'input_sha256.json')
    for relative, digest in inputs.items():
        if hashed(inside(RUNS / relative, RUNS)) != digest:
            raise ValueError('historical_passing_witness_changed')
    core, cache, cache_rows, cache_protocol = binding(), None, {}, None
    if args.cache_v5_replay:
        cache = RUNS / args.cache_v5_replay
        sealed(cache)
        cache_protocol = read(cache / 'protocol.json')
        if cache_protocol['implementation_sha256'] != core or cache_protocol['batch'] != 'real_system_experiment70_v5_20261128':
            raise ValueError('same_core_v5_cache_required')
        if read(cache / 'summary.json')['samples'] != 70:
            raise ValueError('complete_v5_replay_cache_required')
        cache_rows = {r['sample_id']: r for r in read(cache / 'results.json')}
    settings = load_settings(project_root=PROJECT, environ={})
    runtime = profile(settings)
    write_once(output / 'protocol.json', {
        'scope': 'historical_source_matched_passing_witnesses_not_pooled_pass_rate',
        'implementation_sha256': core, 'catalog_manifest_sha256': hashed(CATALOG / 'SHA256SUMS.txt'),
        'cache': args.cache_v5_replay,
        'cache_manifest_sha256': hashed(cache / 'SHA256SUMS.txt') if cache else None,
        'witnesses': sum(len(c['passing_witnesses']) for c in controls),
        'unique_components': len(controls), 'workers': 1, 'max_rule_proposals': 3,
        'real_model_calls': 0, 'cloud_database_access': False, 'unknown_responses_retried': False,
        'historical_results_reclassified': False, 'script_sha256': hashed(Path(__file__)),
        'helper_sha256': hashed(Path(replay_impl.__file__)), 'browser': runtime['browser']})
    for name, digest in core.items():
        write_once(output / 'implementation' / name, (PROJECT / name).read_bytes().decode('utf-8'))
        if hashed(output / 'implementation' / name) != digest:
            raise ValueError('core_snapshot_mismatch')
    results, batches = [], {}
    for control in controls:
        for witness in control['passing_witnesses']:
            batches.setdefault(witness['batch'], []).append((control, witness))
    for batch_name, entries in batches.items():
        batch = RUNS / batch_name
        samples = {s['id']: s for s in read(batch / 'samples.json')}
        replay_impl.BATCH = batch
        for control, witness in entries:
            sample = samples[control['sample_id']]
            artifact = inside(RUNS / witness['accepted_artifact'], batch)
            if hashed(artifact) != witness['sha256'] or sample['vue_sha256'] != control['source_sha256']:
                raise ValueError('source_parent_mismatch')
            cached = cache_rows.get(sample['id']) if cache and batch_name == cache_protocol['batch'] else None
            if cached:
                # Same frozen batch and full manifest guarantee the exact report,
                # SSM and request, in addition to the source/accepted-parent hash.
                if cached.get('parent_sha256') != witness['sha256']:
                    raise ValueError('cached_parent_differs_from_historical_witness')
                result = dict(cached)
                result['cache_result_file'] = args.cache_v5_replay + '/' + sample['slug'] + '/result.json'
                result['cache_result_sha256'] = hashed(cache / sample['slug'] / 'result.json')
                result['cache_used'] = True
                write_once(output / batch_name / sample['slug'] / 'result.json', result)
            else:
                try:
                    result = replay_impl.replay(sample, output / batch_name, settings, runtime)
                except Exception as exc:
                    result = {'sample_id': sample['id'], 'status': 'replay_error',
                        'effective_passed': False, 'error_type': type(exc).__name__, 'error': str(exc)}
                    write_once(output / batch_name / sample['slug'] / 'error.json', result)
                result['cache_used'] = False
            row = {'batch': batch_name, 'source_sha256': control['source_sha256'],
                'historical_parent_sha256': witness['sha256'], **result}
            results.append(row)
            write_once(output / 'progress' / f'{len(results):03d}.json', row)
            print(json.dumps({'completed_witnesses': len(results), 'batch': batch_name,
                'sample': sample['id'], 'status': row['status'], 'passed': row['effective_passed'],
                'cached': row['cache_used']}, ensure_ascii=True), flush=True)
    if binding() != core:
        raise ValueError('core_changed_during_historical_replay')
    for relative, digest in inputs.items():
        if hashed(RUNS / relative) != digest:
            raise ValueError('historical_input_changed_during_replay')
    summary = {'scope': 'historical_passing_witness_current_replay_not_new_generation_rate',
        'witnesses': len(results), 'unique_components': len(controls),
        'fresh_baseline_passed': sum(bool(r.get('fresh_baseline_passed')) for r in results),
        'effective_passed': sum(bool(r['effective_passed']) for r in results),
        'cached_same_core_v5_results': sum(r['cache_used'] for r in results),
        'status_counts': dict(Counter(r['status'] for r in results)),
        'not_currently_passed': [{'batch': r['batch'], 'sample': r['sample_id'],
            'status': r['status'], 'codes': r.get('effective_codes', [])} for r in results if not r['effective_passed']],
        'old_pass_now_fail_is_not_automatically_a_new_v18_regression': True,
        'same_input_old_core_comparison_still_required_for_failures': True,
        'real_model_calls': 0, 'cloud_database_access': False, 'historical_files_unchanged': len(inputs),
        'implementation_unchanged': True}
    write_once(output / 'results.json', results)
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps(summary, ensure_ascii=True), flush=True)
    return 0 if all(r['status'] != 'replay_error' for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
