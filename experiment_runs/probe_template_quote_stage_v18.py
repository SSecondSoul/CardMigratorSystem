"""Exercise an isolated quote serializer; no shipping core changes or execution."""
import json
import argparse
import subprocess
from analyze_coverage import RUNS, hashed, write_once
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
    driver = RUNS / 'probe_template_quote_stage_v18.mjs'
    helper = RUNS / 'staging_v18_template_quotes.mjs'
    for path in (driver, helper):
        write_once(output / 'implementation' / path.name, path.read_text(encoding='utf-8'))
    def run(code):
        value = subprocess.run(['node', str(driver)], input=json.dumps({
            'repository': str(PROJECT / 'engine'), 'browser': str(PROJECT / 'browser'), 'code': code}).encode(),
            capture_output=True, timeout=30, check=True)
        return json.loads(value.stdout)
    def sfc(template):
        return '<template>' + template + '</template><script>const san=require("san");module.exports=san.defineComponent({})</script>'
    tests = [
        ('double_attribute', '<div title="{{label === "on" ? "yes" : "no"}}"></div>', True),
        ('string_value_contains_html_quote', '<div title="{{"a\\\"b"}}"></div>', True),
        ('single_attribute', "<div title='{{label === 'on' ? 'yes' : 'no'}}'></div>", True),
        ('braces_inside_string', '<div title="{{label + "}}"}}"></div>', True),
        ('object_literal', '<div title="{{{text:"ok"}.text}}"></div>', True),
        ('raw_if', '<div s-if="caption === "ok"">ok</div>', True),
        ('raw_for', '<div s-for="row, index in this.data.get("rows") trackby row.id">ok</div>', True),
        ('raw_event', '<div on-click="stop:fire("picked", row)">ok</div>', True),
        ('raw_if_safe', '<div s-if="caption === \'ok\'">ok</div>', False),
        ('broken_directive', '<div s-if="caption === "ok" +">bad</div>', False),
        ('static_literal_not_guessed', '<div title="text "quote"">bad</div>', False),
        ('literal_comment', '<!-- <div title="{{"not markup"}}"> --><div>ok</div>', False),
        ('already_safe', '<div title="{{label === \'on\' ? \'yes\' : \'no\'}}"></div>', False),
        ('missing_brace', '<div title="{{label === "on" ? "yes" : "no"}"></div>', False),
        ('bad_expression', '<div title="{{label + "on" +}}"></div>', False),
        ('template_literal_quote', '<div title="{{`contains"quote`}}"></div>', False),
    ]
    results = []
    for name, template, expected in tests:
        observed = run(sfc(template))
        passed = bool(observed['plans']) == expected
        if expected:
            passed = passed and all(r['status'] == 'pass' for r in observed['regions'])
            passed = passed and not run(observed['code'])['plans']
        write_once(output / (name + '.json'), {'expected_edit': expected, 'passed': passed, **observed})
        results.append({'name': name, 'passed': passed})
    target = RUNS / 'v5_syntax_parents_v18_first_20261128/051_analytics_dashboard/parent.san'
    actual = run(target.read_text(encoding='utf-8'))
    write_once(output / 'real_parent.json', {'input_sha256': hashed(target), **actual})
    if binding() != core:
        raise ValueError('shipping_core_changed')
    summary = {'scope': 'isolated_quote_encoding_not_production_integration_or_quality_pass',
        'successful': all(r['passed'] for r in results), 'tests': results,
        'helper_sha256': hashed(helper), 'driver_sha256': hashed(driver),
        'implementation_sha256': core, 'real_parent_changes': len(actual['plans']),
        'real_parent_regions': actual['regions'], 'real_model_calls': 0, 'cloud_database_access': False}
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)
    return 0 if summary['successful'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
