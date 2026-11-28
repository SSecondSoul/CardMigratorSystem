"""Verify JS-container-aware mapping before touching the shipping implementation."""
import json
import subprocess
from analyze_coverage import RUNS, hashed, write_once
from replay_general_repairs_v3 import PROJECT, binding


def main():
    output = RUNS / 'template_literal_offsets_v18_staged_20261128'
    if output.exists():
        raise ValueError('immutable_output_required')
    files = [RUNS / n for n in ('probe_template_literal_offsets_v18.mjs',
        'staging_v18_template_literal_offsets.mjs', 'staging_v18_template_quotes.mjs')]
    core = binding()
    for path in files:
        write_once(output / 'implementation' / path.name, path.read_text(encoding='utf-8'))
    process = subprocess.run(['node', str(files[0])], input=json.dumps({
        'repository': str(PROJECT / 'engine')}).encode(), capture_output=True, timeout=30)
    if process.returncode:
        write_once(output / 'failure.json', {'stage': 'isolated_driver', 'returncode': process.returncode,
            'stderr': process.stderr.decode('utf-8', errors='replace'), 'production_core_changed': False})
        print(json.dumps({'status': 'prototype_failed_preserved', 'returncode': process.returncode}), flush=True)
        return 1
    results = json.loads(process.stdout)
    write_once(output / 'results.json', results)
    if binding() != core:
        raise ValueError('shipping_core_changed')
    summary = {'scope': 'static_literal_map_and_cooked_San_AST_not_production_or_quality_pass',
        'successful': results['successful'], 'decoder_cases': len(results['decoded']),
        'mapped_quote_cases': len(results['edits']), 'mid_escape_boundary_refused': results['reject_mid_surrogate_escape_boundary'],
        'implementation_sha256': core, 'real_model_calls': 0, 'cloud_database_access': False,
        'production_integration': False}
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)
    return 0 if summary['successful'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
