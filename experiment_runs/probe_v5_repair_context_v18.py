"""Rebuild semantic repair evidence offline against v17 and v18 projection.

Uses the same full builder input for both policies. Syntax-focused tasks are
explicitly excluded: they do not use this semantic SSM transmission path.
Characters are not tokens, and no provider request or retry is performed.
"""
from collections import Counter
import argparse
import importlib.util
import json
from pathlib import Path

from analyze_coverage import RUNS, read, write_once, hashed
from replay_general_repairs_v3 import PROJECT, binding
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.prompts import repair_context as current

BATCH = RUNS / 'real_system_experiment70_v5_20261128'
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if not args.output.replace('_', '').isalnum():
        raise ValueError('single_safe_output_name_required')
    output = RUNS / args.output
    if output.exists():
        raise ValueError('choose_new_immutable_output')
    frozen = BATCH / 'implementation/src/card_migration_system/prompts/repair_context.py'
    spec = importlib.util.spec_from_file_location('card_migration_system.prompts._frozen_v17_projection', frozen)
    previous = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(previous)
    core = binding()
    catalog = RUNS / 'v5_failure_catalog_v18_20261128'
    codes = {r['code'] for r in read(catalog / 'coverage.json')}
    missing = codes - (current.TEMPLATE_CODES | current.SCRIPT_CODES | current.STYLE_CODES | {'visual_mismatch'})
    if missing:
        raise ValueError('known_catalog_detectors_still_unmapped:' + ','.join(sorted(missing)))
    write_once(output / 'protocol.json', {'scope': 'offline_rebuilt_semantic_repair_context_not_provider_usage',
        'implementation_sha256': core, 'previous_projection_sha256': hashed(frozen),
        'source_catalog_manifest_sha256': hashed(catalog / 'SHA256SUMS.txt'),
        'script_sha256': hashed(Path(__file__)), 'known_detector_codes_covered': sorted(codes),
        'model_calls': 0, 'cloud_database_access': False, 'threshold_or_budget_changed': False})
    samples = {s['id']: s for s in read(BATCH / 'samples.json')}
    rows = []
    for case in read(catalog / 'cases.json'):
        if case['passed']:
            continue
        sample = samples[case['sample_id']]
        folder = BATCH / 'samples' / sample['slug']
        report = read(folder / 'report.json')
        assessment = report.get('assessment') or {}
        if assessment.get('syntax', {}).get('status') == 'fail':
            rows.append({'sample_id': sample['id'], 'status': 'syntax_focused_path_not_reprojected'})
            continue
        parent = report['final_artifact']
        code_path = folder / 'artifacts/revisions' / Path(parent['relative_path']).name
        if hashed(code_path) != parent['sha256']:
            raise ValueError('accepted_parent_changed')
        source_path = BATCH / sample['frozen_vue']
        ssm_path = folder / 'artifacts/ssm.json'
        ssm = read(ssm_path)['ssm']
        errors, visuals = current.model_evidence(assessment)
        if (errors, visuals) != previous.model_evidence(assessment):
            raise ValueError('compaction_changed_not_a_controlled_projection_comparison')
        built = legacy_stage(PROJECT / 'engine', 'repair_prompt',
            source=source_path.read_bytes().decode('utf-8'), code=code_path.read_bytes().decode('utf-8'),
            ssm=ssm, errors=errors, visual_errors=visuals)['prompt']
        before, old_manifest = previous.project_prompt(built, ssm, assessment)
        after, new_manifest = current.project_prompt(built, ssm, assessment)
        if old_manifest['ssm_projection_applied'] != new_manifest['ssm_projection_applied']:
            raise ValueError('projection_boundary_disagrees')
        if not new_manifest['ssm_projection_applied'] and '--- SSM ---\n' in built:
            raise ValueError('full_SSM_boundary_not_projected')
        status = ('semantic_projection_compared' if new_manifest['ssm_projection_applied']
                  else 'existing_focused_builder_compared')
        dest = output / sample['slug']
        for name, value in (('before-prompt.txt', before), ('after-prompt.txt', after),
                            ('before-context.json', old_manifest), ('after-context.json', new_manifest)):
            write_once(dest / name, value)
        row = {'sample_id': sample['id'], 'status': status,
            'before_chars': len(before), 'after_chars': len(after),
            'before_selection': old_manifest['ssm_selection']['selection'],
            'after_selection': new_manifest['ssm_selection']['selection'],
            'old_unknown_codes': old_manifest['ssm_selection'].get('unknown_codes', []),
            'new_unknown_codes': new_manifest['ssm_selection'].get('unknown_codes', []),
            'source_sha256': hashed(source_path), 'parent_sha256': parent['sha256'],
            'ssm_file_sha256': hashed(ssm_path), 'evaluation_sha256': current.fingerprint(assessment)}
        rows.append(row)
        print(json.dumps(row, ensure_ascii=True), flush=True)
    if binding() != core:
        raise ValueError('implementation_changed_during_context_probe')
    compared = [r for r in rows if r['status'] in ('semantic_projection_compared', 'existing_focused_builder_compared')]
    summary = {'scope': 'offline_rebuilt_context_not_real_token_or_quality_improvement',
        'cases': len(rows), 'semantic_cases_compared': len(compared),
        'status_counts': dict(Counter(r['status'] for r in rows)),
        'before_characters': sum(r['before_chars'] for r in compared),
        'after_characters': sum(r['after_chars'] for r in compared),
        'known_catalog_codes_covered': len(codes),
        'remaining_full_fallback_cases': [r['sample_id'] for r in compared
                                         if r['after_selection'] == 'full_ssm_fallback'],
        'character_increase_cases': [r['sample_id'] for r in compared if r['after_chars'] > r['before_chars']],
        'actual_model_calls': 0, 'cloud_database_access': False,
        'unknown_model_calls_retried': False, 'historical_results_reclassified': False}
    write_once(output / 'results.json', rows)
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps(summary, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    main()
