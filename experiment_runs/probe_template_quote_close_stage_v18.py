"""Isolated generic root-class proof, with the real frozen malformed parent."""
import json
import argparse
import subprocess
from analyze_coverage import RUNS, hashed, read, write_once
from replay_general_repairs_v3 import PROJECT, binding


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if not args.output.replace('_', '').isalnum():
        raise ValueError('safe_output_required')
    output = RUNS / args.output
    if output.exists():
        raise ValueError('immutable_output_required')
    core = binding()
    driver = RUNS / 'probe_template_quote_close_stage_v18.mjs'
    files = [driver, RUNS / 'staging_v18_template_quotes.mjs', RUNS / 'staging_v18_root_class_close.mjs']
    for path in files:
        write_once(output / 'implementation' / path.name, path.read_text(encoding='utf-8'))
    def run(source, code):
        value = subprocess.run(['node', str(driver)], input=json.dumps({
            'repository': str(PROJECT / 'engine'), 'browser': str(PROJECT / 'browser'),
            'source': source, 'code': code}).encode(), capture_output=True, timeout=30, check=True)
        return json.loads(value.stdout)
    source = '<template><div class="box" :class="{busy:loading}">hello</div></template><script>export default {props:{loading:{type:Boolean,default:false}}}</script>'
    target = '<template><div class="box{{this.data.get("loading") ? " busy" : ""}">hello</div></template><script>const san=require("san");module.exports=san.defineComponent({dataTypes:{loading:san.DataTypes.bool},initData(){return {loading:false}}})</script>'
    tests = [
        ('exact_root_prop', source, target, True),
        ('array_props', source.replace('props:{loading:{type:Boolean,default:false}}', 'props:["loading"]'), target, True),
        ('renamed_prop_and_classes', source.replace('loading','waiting').replace('box','pane').replace('busy','pending'), target.replace('loading','waiting').replace('box','pane').replace('busy','pending'), True),
        ('wrong_condition', source, target.replace('get("loading")','get("other")'), False),
        ('wrong_class', source, target.replace('" busy"','" other"'), False),
        ('merged_class_tokens', source, target.replace('" busy"','"busy"'), False),
        ('extra_fallback_class', source, target.replace(': ""}', ': "fallback"}'), False),
        ('source_unknown_prop', source.replace('props:{loading:', 'props:{unknown:'), target, False),
        ('duplicate_array_props', source.replace('props:{loading:{type:Boolean,default:false}}', 'props:["loading","loading"]'), target, False),
        ('target_unknown_prop', source, target.replace('dataTypes:{loading:', 'dataTypes:{unknown:'), False),
        ('source_dynamic_scope', source.replace('<div ', '<div v-if="visible" '), target, False),
        ('source_event_scope', source.replace('<div ', '<div @click="act" '), target, False),
        ('two_missing_braces', source, target.replace(': ""}', ': ""'), False),
    ]
    results = []
    for name, src, code, expected in tests:
        observed = run(src, code)
        passed = bool(observed['closes']) == expected
        if expected:
            passed = passed and all(r['status'] == 'pass' for r in observed['regions'])
            again = run(src, observed['code'])
            passed = passed and not again['closes'] and not again['quotes']
        results.append({'name': name, 'passed': passed})
        write_once(output / (name + '.json'), {'expected_close': expected, 'passed': passed, **observed})
    batch = RUNS / 'real_system_experiment70_v5_20261128'
    sample = next(s for s in read(batch / 'samples.json') if s['id'] == 'analytics_dashboard')
    path = RUNS / 'v5_syntax_parents_v18_first_20261128/051_analytics_dashboard/parent.san'
    observed = run((batch / sample['frozen_vue']).read_bytes().decode('utf-8'), path.read_text(encoding='utf-8'))
    write_once(output / 'real_parent.json', {'source_sha256': sample['vue_sha256'], 'input_sha256': hashed(path), **observed})
    if binding() != core or any(hashed(p) != hashed(output / 'implementation' / p.name) for p in files):
        raise ValueError('prototype_or_core_changed')
    summary = {'scope': 'isolated_source_class_close_not_production_integration_or_quality_pass',
        'successful': all(r['passed'] for r in results), 'tests': results,
        'implementation_sha256': core, 'real_parent_closes': len(observed['closes']),
        'real_parent_quotes': len(observed['quotes']), 'real_parent_regions': observed['regions'],
        'real_model_calls': 0, 'cloud_database_access': False}
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)
    return 0 if summary['successful'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
