"""Current complete associated regression suite, preserving interrupted evidence."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed,inside
from replay_general_repairs_v3 import binding
from check_general_repairs_v19 import MODULES as PREVIOUS
import check_general_repairs_v11 as helper

MODULES=(*PREVIOUS,'test_native_ownership_v19','test_native_checked_v19',
    'test_native_computed_class_v19','test_native_computed_capture_v19','test_native_shared_contract_v19')
DEST=ROOT/'migration_system/docs/verification/2026-11-29_full_v19_coordinated'


def main():
    if DEST.exists():
        raise ValueError('immutable_output_required')
    core=binding();focused=RUNS/'native_v19_current_20261129'
    for line in (focused/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest,relative=line.split('  ',1)
        if hashed(inside(focused/relative,focused))!=digest:
            raise ValueError('focused_changed')
    proof=read(focused/'summary.json')
    if not proof['successful'] or proof['tests']!=95 or proof['implementation_sha256']!=core:
        raise ValueError('same_core_95_focused_pass_required')
    tests={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}
    write_once(DEST/'protocol.json',{'scope':'same_core_complete_associated_regression_not_real_model_rate',
        'module_count':len(MODULES),'expected_tests':450,'implementation_sha256':core,'test_sha256':tests,
        'workers':1,'module_timeout_seconds':480,'real_model_calls':0,'cloud_database_access':False,
        'focused_manifest_sha256':hashed(focused/'SHA256SUMS.txt'),
        'interrupted_attempt_preserved':'2026-11-29_full_v19_native/interrupted.json',
        'old_text_assertion_now_checks_complete_source_static_class_token_condition_proof':True,
        'v8_v18_tests_version_assertions_updated_to_shared_policy_v10_behavior_assertions_retained':True,
        'script_sha256':hashed(Path(__file__)),'helper_sha256':hashed(Path(helper.__file__))})
    for name in core:
        write_once(DEST/'implementation'/name,(ROOT/'migration_system'/name).read_bytes().decode('utf-8'))
    for name in MODULES:
        write_once(DEST/'tests'/(name+'.py'),(ROOT/'migration_system/tests'/(name+'.py')).read_text(encoding='utf-8'))
    helper.DEST=DEST;rows=[]
    with ThreadPoolExecutor(max_workers=1) as pool:
        for future in as_completed([pool.submit(helper.run,n) for n in MODULES]):
            rows.append(future.result())
    if core!=binding() or tests!={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}:
        raise ValueError('core_or_tests_changed_during_complete_suite')
    rows.sort(key=lambda r:MODULES.index(r['module']))
    report={'successful':all(r['exit_code']==0 for r in rows),'tests_run':sum(r['tests_run'] for r in rows),
        'module_results':rows,'implementation_sha256':core,'real_model_calls':0,'cloud_database_access':False}
    write_once(DEST/'test-results.json',report)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:v for k,v in report.items() if k not in ('module_results','implementation_sha256')},ensure_ascii=True),flush=True)
    return 0 if report['successful'] and report['tests_run']==450 else 1


if __name__=='__main__':
    raise SystemExit(main())
