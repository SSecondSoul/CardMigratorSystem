"""Inspect errors revealed by staged syntax recovery; no browser pass claim."""
from collections import Counter
import json
from analyze_coverage import RUNS, hashed, inside, read, write_once
from replay_general_repairs_v3 import PROJECT, binding
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.prompts.repair_context import relevant_ssm


def main():
    output = RUNS / 'analytics_quote_v18_staged_static_20261128'
    if output.exists():
        raise ValueError('immutable_output_required')
    stage = RUNS / 'template_quote_close_directives_v18_staged_20261128'
    for line in (stage / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        if hashed(inside(stage / relative, stage)) != digest:
            raise ValueError('staged_evidence_changed')
    stage_result = read(stage / 'real_parent.json')
    batch = RUNS / 'real_system_experiment70_v5_20261128'
    sample = next(s for s in read(batch / 'samples.json') if s['id'] == 'analytics_dashboard')
    source_path = batch / sample['frozen_vue']
    if hashed(source_path) != stage_result['source_sha256']:
        raise ValueError('staged_source_changed')
    source = source_path.read_bytes().decode('utf-8')
    ssm = read(batch / 'samples' / sample['slug'] / 'artifacts/ssm.json')['ssm']
    code, core = stage_result['code'], binding()
    settings = load_settings(project_root=PROJECT, environ={})
    syntax = target_syntax(settings, source, code)
    if syntax['status'] != 'pass':
        raise ValueError('staged_candidate_did_not_unlock_syntax')
    static = legacy_stage(settings.repository_root, 'validate', source=source, code=code, ssm=ssm)
    evaluation = {'dimensions': {'static': 'fail', 'visual': 'not_run'},
        'diagnostics': static['validation_errors']}
    _, context = relevant_ssm(ssm, evaluation)
    write_once(output / 'syntax.json', syntax)
    write_once(output / 'static.json', static)
    summary = {'scope': 'staged_syntax_unlock_then_static_only_not_component_quality_pass',
        'source_sha256': hashed(source_path), 'stage_manifest_sha256': hashed(stage / 'SHA256SUMS.txt'),
        'implementation_sha256': core,
        'diagnostic_counts': dict(Counter(d['code'] for d in static['validation_errors'])),
        'repair_context_selection': context, 'shipping_quote_integration': False,
        'browser_evaluation': 'not_run', 'model_calls': 0, 'cloud_database_access': False}
    if binding() != core:
        raise ValueError('shipping_core_changed')
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.name + '\n'
        for p in sorted(output.iterdir()) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    main()
