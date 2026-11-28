"""Freeze all real v5 findings and every previously passing control before v18.

Local evidence only: no model, cloud connection, artifact edit or result waiver.
The two real regressions and all unresolved codes remain explicit work items.
"""
from collections import Counter
import json
from pathlib import Path

from analyze_coverage import RUNS, collect, diagnostic_family, hashed, read, write_once

BATCH = 'real_system_experiment70_v5_20261128'
PREVIOUS = 'real_system_experiment70_v4_20261127'
OUTPUT = RUNS / 'v5_failure_catalog_v18_20261128'


def main():
    if OUTPUT.exists():
        raise ValueError('choose_new_immutable_catalog')
    rows, details, inputs, stats, protocols = collect(batches=(BATCH,))
    if len(rows) != 70 or stats[0]['status'] != 'completed':
        raise ValueError('complete_v5_required')
    previous = read(RUNS / 'analysis_real_v5_vs_v4_20261128/sample_records.json')
    old = {r['sample_id']: r for r in previous if r['batch'] == PREVIOUS}
    pairs = {r['sample_id']: r for r in read(RUNS / 'analysis_real_v5_vs_v4_20261128/pairs.json')}
    cases, codes, controls = [], {}, []
    for row in rows:
        item = details[row['run_key']]
        report = item['report']
        assessment = report.get('assessment') or {}
        case = {**row, 'transition_from_v4': pairs[row['sample_id']]['transition'],
                'diagnostics': assessment.get('diagnostics', []),
                'repair_candidates': report.get('state', {}).get('decisions', []),
                'final_artifact': report.get('final_artifact'),
                'review_scope': 'passing_control' if row['passed'] else 'root_cause_and_general_repair_required'}
        cases.append(case)
        if not row['passed']:
            for code in row['final_diagnostic_codes']:
                group = codes.setdefault(code, {'code': code, 'family': diagnostic_family(code),
                    'samples': [], 'status': 'unresolved_pending_frozen_replay_and_root_proof',
                    'component_name_specific_production_patch_allowed': False})
                group['samples'].append(row['sample_id'])
        witnesses = []
        for candidate in (old[row['sample_id']], row):
            if not candidate['passed']:
                continue
            path = RUNS / candidate['report']
            value = read(path)
            parent = value.get('final_artifact')
            if not parent:
                raise ValueError('passing_control_requires_accepted_artifact')
            artifact = path.parent / 'artifacts/revisions' / Path(parent['relative_path']).name
            if hashed(artifact) != parent['sha256']:
                raise ValueError('passing_control_artifact_hash_mismatch')
            inputs[path.relative_to(RUNS).as_posix()] = hashed(path)
            inputs[artifact.relative_to(RUNS).as_posix()] = hashed(artifact)
            witnesses.append({'batch': candidate['batch'], 'report': candidate['report'],
                'accepted_artifact': artifact.relative_to(RUNS).as_posix(), 'sha256': parent['sha256']})
        if witnesses:
            controls.append({'sample_id': row['sample_id'], 'source_sha256': row['source_sha256'],
                             'passing_witnesses': witnesses, 'any_prior_pass_is_not_waived': True})
    for subfolder in ('operational_decisions', 'operational_incidents'):
        for path in sorted((RUNS / BATCH / subfolder).glob('*.json')):
            inputs[path.relative_to(RUNS).as_posix()] = hashed(path)
    project = RUNS.parent / 'migration_system'
    frozen = read(RUNS / BATCH / 'implementation_sha256.json')
    for relative, digest in frozen.items():
        if hashed(project / Path(relative).relative_to('implementation')) != digest:
            raise ValueError('v18_catalog_must_precede_production_changes')
    for relative, digest in inputs.items():
        if hashed(RUNS / relative) != digest:
            raise ValueError('historical_evidence_changed')
    summary = {'scope': 'complete_real_v5_findings_before_v18_not_new_model_results',
        'cases': len(cases), 'passing_v5_controls': sum(r['passed'] for r in rows),
        'prior_passing_unique_components': len(controls),
        'prior_passing_artifact_witnesses': sum(len(r['passing_witnesses']) for r in controls),
        'not_passed_or_review': sum(not r['passed'] for r in rows),
        'distinct_diagnostic_codes': len(codes),
        'diagnostic_families': dict(Counter(r['family'] for r in codes.values())),
        'real_regressions_from_v4': [r['sample_id'] for r in cases if r['transition_from_v4'] == 'lost_pass'],
        'stop_reasons': stats[0]['stop_reasons'], 'all_70_and_all_final_findings_included': True,
        'historical_results_unchanged': True, 'unknown_calls_retried': False,
        'actual_model_calls': 0, 'cloud_database_access': False,
        'before_repair_binding': protocols[BATCH]['binding'],
        'frozen_implementation_files': len(frozen), 'script_sha256': hashed(Path(__file__))}
    for filename, value in (('summary.json', summary), ('cases.json', cases),
                            ('coverage.json', list(codes.values())),
                            ('prior_passing_controls.json', controls), ('input_sha256.json', inputs)):
        write_once(OUTPUT / filename, value)
    write_once(OUTPUT / 'SHA256SUMS.txt', ''.join(
        hashed(path) + '  ' + path.relative_to(OUTPUT).as_posix() + '\n'
        for path in sorted(OUTPUT.rglob('*')) if path.is_file()))
    print(json.dumps(summary, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    main()
