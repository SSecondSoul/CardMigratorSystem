"""Seal all source-matched v1-v5 passing witnesses without merging rates.

Historic success is a regression witness, not a waiver of current checks.
Partial v1 remains partial; unknown/failed results are never reclassified.
"""
from collections import Counter
import json
from pathlib import Path

from analyze_coverage import RUNS, read, write_once, hashed, inside

BATCHES = (
    'real_system_experiment70_v1_20261118',
    'real_system_experiment70_v2_generation_probe_20261118',
    'real_system_experiment70_v2_remaining21_20261119',
    'real_system_experiment70_v3_general_repairs_20261119',
    'real_system_experiment70_v4_20261127',
    'real_system_experiment70_v5_20261128',
)
OUTPUT = RUNS / 'v1_v5_passing_controls_v18_20261128'


def main():
    if OUTPUT.exists():
        raise ValueError('choose_new_immutable_catalog')
    current = {s['id']: s for s in read(RUNS / BATCHES[-1] / 'samples.json')}
    controls, stats, inputs = {}, [], {}
    def verify(path, expected=None):
        digest = hashed(path)
        if expected is not None and expected != digest:
            raise ValueError('historical_control_hash_mismatch')
        inputs[path.relative_to(RUNS).as_posix()] = digest
    for name in BATCHES:
        folder = RUNS / name
        checkpoint, samples = read(folder / 'checkpoint.json'), read(folder / 'samples.json')
        for path in ('checkpoint.json', 'samples.json', 'protocol.json'):
            verify(folder / path)
        passing = []
        for sample in samples:
            state = checkpoint['results'].get(sample['id'])
            if not state or not state['passed']:
                continue
            now = current.get(sample['id'])
            if not now or now['vue_sha256'] != sample['vue_sha256']:
                raise ValueError('historical_passing_source_differs_from_current_dataset')
            export = folder / 'samples' / sample['slug']
            verify(export / 'SHA256SUMS.txt')
            for line in (export / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
                digest, relative = line.split('  ', 1)
                verify(inside(export / relative, export), digest)
            report = read(export / 'report.json')
            if report['status'] != 'finished' or not report['assessment']['passed']:
                raise ValueError('passing_checkpoint_report_disagrees')
            verify(folder / sample['frozen_vue'], sample['vue_sha256'])
            final = report['final_artifact']
            code = export / 'artifacts/revisions' / Path(final['relative_path']).name
            verify(code, final['sha256'])
            item = controls.setdefault(sample['id'], {
                'sample_id': sample['id'], 'component': sample['component_name'],
                'source_sha256': sample['vue_sha256'], 'complexity': sample['complexity'],
                'passing_witnesses': [], 'historical_pass_does_not_waive_current_checks': True})
            item['passing_witnesses'].append({'batch': name, 'migration_id': report['migration_id'],
                'report': (export / 'report.json').relative_to(RUNS).as_posix(),
                'source': (folder / sample['frozen_vue']).relative_to(RUNS).as_posix(),
                'accepted_artifact': code.relative_to(RUNS).as_posix(), 'sha256': final['sha256']})
            passing.append(sample['id'])
        stats.append({'batch': name, 'status': checkpoint['status'], 'configured': len(samples),
                      'collected': len(checkpoint['results']), 'passing_controls': len(passing)})
    for relative, digest in inputs.items():
        if hashed(RUNS / relative) != digest:
            raise ValueError('historical_input_changed_during_control_catalog')
    rows = sorted(controls.values(), key=lambda r: r['sample_id'])
    older_only = [r['sample_id'] for r in rows if not any(
        w['batch'] in BATCHES[-2:] for w in r['passing_witnesses'])]
    summary = {'scope': 'historical_source_matched_regression_controls_not_a_pooled_pass_rate',
        'unique_components': len(rows), 'passing_artifact_witnesses': sum(len(r['passing_witnesses']) for r in rows),
        'batches': stats, 'only_older_than_v4_v5': older_only,
        'complexity_counts': dict(Counter(r['complexity'] for r in rows)),
        'prior_partial_batches_not_completed_or_reclassified': True,
        'current_replay_not_yet_performed': True, 'no_claim_all_witnesses_currently_pass': True,
        'historical_files_verified_unchanged': len(inputs), 'model_calls': 0,
        'cloud_database_access': False, 'script_sha256': hashed(Path(__file__))}
    for name, value in (('summary.json', summary), ('controls.json', rows), ('input_sha256.json', inputs)):
        write_once(OUTPUT / name, value)
    write_once(OUTPUT / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(OUTPUT).as_posix() + '\n'
        for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    main()
