"""All related legacy regressions and v18 additions under the final codec core."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
from analyze_coverage import ROOT, RUNS, read, write_once, hashed, inside
from replay_general_repairs_v3 import binding
from check_general_repairs_v18 import MODULES as PREVIOUS
import check_general_repairs_v11 as helper

MODULES = (*PREVIOUS, 'test_template_quote_encoding_v18', 'test_static_template_offsets_v18',
    'test_quote_lexical_scope_v18', 'test_component_registry_tags_v18',
    'test_repair_context_unlocked_v18', 'test_san_contract_v18')
DEST = ROOT / 'migration_system/docs/verification/2026-11-29_full_v18_codec'


def main():
    if DEST.exists():
        raise ValueError('immutable_verification_required')
    core = binding()
    focused = RUNS / 'v18_codec_focused_current_20261129'
    for line in (focused / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        if hashed(inside(focused / relative, focused)) != digest:
            raise ValueError('focused_payload_changed')
    proof = read(focused / 'summary.json')
    if not proof['successful'] or proof['implementation_sha256'] != core:
        raise ValueError('same_core_focused_pass_required')
    tests = {name: hashed(ROOT / 'migration_system/tests' / (name + '.py')) for name in MODULES}
    write_once(DEST / 'protocol.json', {'scope': 'same_core_full_related_regressions_not_real_model_rate',
        'implementation_sha256': core, 'tests_sha256': tests, 'module_count': len(MODULES),
        'workers': 1, 'module_timeout_seconds': 480, 'real_model_calls': 0, 'cloud_database_access': False,
        'focused_manifest_sha256': hashed(focused / 'SHA256SUMS.txt'),
        'initialization_v8_test_change': 'policy version assertion v8 to v9; all behavioral assertions preserved',
        'source_prompts_and_historical_results_not_overwritten': True,
        'script_sha256': hashed(Path(__file__)), 'helper_sha256': hashed(Path(helper.__file__))})
    for name in core:
        write_once(DEST / 'implementation' / name, (ROOT / 'migration_system' / name).read_bytes().decode('utf-8'))
    for name in MODULES:
        write_once(DEST / 'tests' / (name + '.py'), (ROOT / 'migration_system/tests' / (name + '.py')).read_text(encoding='utf-8'))
    helper.DEST = DEST
    results = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        for future in as_completed([pool.submit(helper.run, name) for name in MODULES]):
            results.append(future.result())
    if binding() != core or tests != {name: hashed(ROOT / 'migration_system/tests' / (name + '.py')) for name in MODULES}:
        raise ValueError('implementation_or_tests_changed_during_full_verification')
    results.sort(key=lambda row: MODULES.index(row['module']))
    report = {'successful': all(r['exit_code'] == 0 for r in results),
        'tests_run': sum(r['tests_run'] for r in results), 'module_results': results,
        'implementation_sha256': core, 'real_model_calls': 0, 'cloud_database_access': False}
    write_once(DEST / 'test-results.json', report)
    write_once(DEST / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(DEST).as_posix() + '\n'
        for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in report.items() if k not in ('module_results', 'implementation_sha256')}, ensure_ascii=True), flush=True)
    return 0 if report['successful'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
