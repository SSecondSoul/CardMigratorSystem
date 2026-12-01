"""Apply new syntax rules even to passing parents; do not hide behind early pass.

The normal batch replay stops when a parent already passes. This complementary
audit forces the browser normalizer on every historical passing witness. Exact
same-source/same-code pairs share one parser-only result, never a quality rate.
Changed candidates require a later full semantic/browser assessment.
"""
from collections import Counter
import argparse
from hashlib import sha256
import json
import re
from pathlib import Path
from analyze_coverage import RUNS, hashed, inside, read, write_once
from replay_general_repairs_v3 import PROJECT, binding
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='v1_v5_forced_syntax_audit_v18_20261128')
    args = parser.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9_-]+', args.output):
        raise ValueError('safe_output_name_required')
    catalog = RUNS / 'v1_v5_passing_controls_v18_20261128'
    output = RUNS / args.output
    if output.exists():
        raise ValueError('immutable_output_required')
    for line in (catalog / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        if hashed(inside(catalog / relative, catalog)) != digest:
            raise ValueError('catalog_changed')
    inputs = read(catalog / 'input_sha256.json')
    for relative, digest in inputs.items():
        if hashed(inside(RUNS / relative, RUNS)) != digest:
            raise ValueError('historical_input_changed')
    core, settings, seen, rows = binding(), load_settings(project_root=PROJECT, environ={}), {}, []
    write_once(output / 'protocol.json', {'scope': 'forced_parser_normalization_of_passing_witnesses_not_quality_pass',
        'implementation_sha256': core, 'catalog_manifest_sha256': hashed(catalog / 'SHA256SUMS.txt'),
        'force_on_passed_parent': True, 'dedup_key': 'exact_source_sha256_and_accepted_code_sha256',
        'changed_candidates_require_full_assessment': True, 'script_sha256': hashed(Path(__file__)),
        'real_model_calls': 0, 'cloud_database_access': False})
    for control in read(catalog / 'controls.json'):
        for witness in control['passing_witnesses']:
            pair = (control['source_sha256'], witness['sha256'])
            identity = sha256(('\n'.join(pair)).encode()).hexdigest()
            if pair not in seen:
                source = inside(RUNS / witness['source'], RUNS).read_bytes().decode('utf-8')
                original = inside(RUNS / witness['accepted_artifact'], RUNS).read_bytes().decode('utf-8')
                observed = target_syntax(settings, source, original, normalize=True)
                changed = observed['code'] != original
                result = {'pair_id': identity, 'changed': changed,
                    'before_status': observed['before']['status'], 'after_status': observed['after']['status'],
                    'source_sha256': pair[0], 'parent_sha256': pair[1],
                    'candidate_sha256': sha256(observed['code'].encode()).hexdigest(),
                    'introduced_syntax_failure': observed['before']['status'] == 'pass' and observed['after']['status'] != 'pass',
                    'changes': observed['changes']}
                write_once(output / 'pairs' / identity / 'normalization.json', observed)
                write_once(output / 'pairs' / identity / 'result.json', result)
                seen[pair] = result
            row = {'sample_id': control['sample_id'], 'component': control['component'],
                'batch': witness['batch'], 'historical_source': witness['source'],
                'historical_parent': witness['accepted_artifact'], **seen[pair]}
            rows.append(row)
            write_once(output / 'progress' / f'{len(rows):03d}.json', row)
            print(json.dumps({'witnesses': len(rows), 'unique_pairs': len(seen), 'sample': row['sample_id'],
                'changed': row['changed'], 'introduced_syntax_failure': row['introduced_syntax_failure']}, ensure_ascii=True), flush=True)
    if binding() != core:
        raise ValueError('shipping_core_changed')
    for relative, digest in inputs.items():
        if hashed(RUNS / relative) != digest:
            raise ValueError('historical_input_changed_during_audit')
    summary = {'scope': 'forced_syntax_normalization_not_full_quality_replay',
        'witnesses': len(rows), 'unique_source_code_pairs': len(seen),
        'changed_unique_pairs': sum(r['changed'] for r in seen.values()),
        'introduced_syntax_failure_pairs': [r['pair_id'] for r in seen.values() if r['introduced_syntax_failure']],
        'changed_candidates_still_require_full_assessment': [r['pair_id'] for r in seen.values() if r['changed']],
        'rule_counts': dict(Counter(c['rule'] for r in seen.values() for c in r['changes'])),
        'implementation_unchanged': True, 'historical_files_verified_unchanged': len(inputs),
        'real_model_calls': 0, 'cloud_database_access': False}
    write_once(output / 'rows.json', rows)
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps(summary, ensure_ascii=True), flush=True)
    return 0 if not summary['introduced_syntax_failure_pairs'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
