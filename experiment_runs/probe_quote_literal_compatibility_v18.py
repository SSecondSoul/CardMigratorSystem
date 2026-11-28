"""Seal discovered incompatibilities; a green syntax-only prototype is not ship-ready."""
import json
from pathlib import Path
import subprocess
from analyze_coverage import RUNS, hashed, write_once
from replay_general_repairs_v3 import PROJECT, binding


def main():
    output = RUNS / 'template_quote_literal_compatibility_v18_20261128'
    if output.exists():
        raise ValueError('immutable_output_required')
    core = binding()
    driver = RUNS / 'probe_quote_literal_compatibility_v18.mjs'
    helper = RUNS / 'staging_v18_template_quotes.mjs'
    for file in (driver, helper):
        write_once(output / 'implementation' / file.name, file.read_text(encoding='utf-8'))
    proc = subprocess.run(['node', str(driver)], input=json.dumps({
        'repository': str(PROJECT / 'engine'), 'browser': str(PROJECT / 'browser')}).encode(),
        capture_output=True, check=True, timeout=30)
    result = json.loads(proc.stdout)
    write_once(output / 'observations.json', result)
    rows = {r['name']: r for r in result['observations']}
    findings = {
        'backtick_cooking_invalidates_the_unencoded_escape': any(t['status'] == 'fail' for t in rows['backtick_value_quote']['after']['templates']),
        'single_quoted_js_container_is_broken_by_raw_single_quote': rows['single_js_literal']['after']['script'] == 'fail',
        'escaped_invalid_child_is_missed_by_current_inspector': rows['escaped_invalid_child']['current_inspector_before']['status'] == 'pass'
            and any(t['status'] == 'fail' for t in rows['escaped_invalid_child']['before']['templates']),
        'san_expression_entities_are_not_an_equivalent_quote_encoder': result['entityTests'][0]['tree']['children'][0]['props'][0]['expr']['value'] != 'a"b',
    }
    if binding() != core:
        raise ValueError('shipping_core_changed')
    summary = {'scope': 'compatibility_defect_discovery_not_successful_quote_integration',
        'findings': findings, 'all_expected_defects_reproduced': all(findings.values()),
        'safe_to_integrate_current_quote_prototype': False,
        'required_followup': ['validate every static cooked inline template, including escaped literals',
            'map decoded template offsets to raw JS source boundaries',
            'encode replacement fragments for the actual JS literal container',
            'retest DOM, strings, props, events and existing syntax repair composition'],
        'implementation_sha256': core, 'production_core_changed': False,
        'model_calls': 0, 'cloud_database_access': False}
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)
    return 0 if all(findings.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
