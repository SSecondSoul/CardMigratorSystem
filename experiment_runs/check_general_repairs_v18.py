"""Full related regressions on one frozen v18 implementation, without real calls."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
from analyze_coverage import ROOT, RUNS, read, write_once, hashed
from replay_general_repairs_v3 import binding
from check_general_repairs_v17_scoped import MODULES as PREVIOUS
import check_general_repairs_v11 as helper

MODULES = (*PREVIOUS, 'test_reused_source_contract_witnesses_v17',
    'test_repair_context_catalog_v18', 'test_repair_context_followup_v18',
    'test_class_branch_factor_v18', 'test_template_receiver_modifier_v18', 'test_single_reparent_v18')
DEST = ROOT / 'migration_system/docs/verification/2026-11-28_full_v18_intermediate'


def main():
    if DEST.exists():
        raise ValueError('choose_new_immutable_verification_directory')
    core = binding()
    proof = RUNS / 'v18_followup_focused_verified_20261128'
    focused = read(proof / 'summary.json')
    if not focused['successful'] or focused['implementation_sha256'] != core:
        raise ValueError('same_version_focused_pass_required')
    for line in (proof / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        if hashed(proof / relative) != digest:
            raise ValueError('focused_proof_changed')
    tests = {name: hashed(ROOT / 'migration_system/tests' / (name + '.py')) for name in MODULES}
    write_once(DEST / 'protocol.json', {
        'scope': 'intermediate_v18_full_related_regressions_not_new_real_batch',
        'implementation_sha256': core, 'tests_sha256': tests, 'modules': len(MODULES),
        'workers': 1, 'module_timeout_seconds': 480, 'real_model_calls': 0, 'cloud_database_access': False,
        'historical_failures_or_thresholds_changed': False, 'all_problem_families_resolved': False,
        'focused_manifest_sha256': hashed(proof / 'SHA256SUMS.txt'),
        'script_sha256': hashed(Path(__file__)), 'helper_sha256': hashed(Path(helper.__file__))})
    for name in core:
        write_once(DEST / 'implementation' / name, (ROOT / 'migration_system' / name).read_bytes().decode('utf-8'))
    for name in MODULES:
        write_once(DEST / 'tests' / (name + '.py'), (ROOT / 'migration_system/tests' / (name + '.py')).read_text(encoding='utf-8'))
    helper.DEST = DEST
    entries = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        for future in as_completed([pool.submit(helper.run, name) for name in MODULES]):
            entries.append(future.result())
    if binding() != core or tests != {name: hashed(ROOT / 'migration_system/tests' / (name + '.py')) for name in MODULES}:
        raise ValueError('implementation_or_tests_changed_during_full_run')
    entries.sort(key=lambda row: MODULES.index(row['module']))
    result = {'successful': all(row['exit_code'] == 0 for row in entries),
        'tests_run': sum(row['tests_run'] for row in entries), 'module_results': entries,
        'implementation_sha256': core, 'real_model_calls': 0, 'cloud_database_access': False,
        'next_real_batch_submitted': False}
    write_once(DEST / 'test-results.json', result)
    write_once(DEST / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(DEST).as_posix() + '\n'
        for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in result.items() if k not in ('implementation_sha256', 'module_results')}, ensure_ascii=True), flush=True)
    return 0 if result['successful'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
