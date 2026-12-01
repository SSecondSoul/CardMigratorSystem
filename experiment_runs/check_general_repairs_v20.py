"""Current coordinated suite, including source extraction/validation agreement."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding
from check_general_repairs_v19_coordinated import MODULES as PREVIOUS
import check_general_repairs_v11 as helper

MODULES=(*PREVIOUS,'test_source_option_resolution_v20','test_source_option_validation_v20')
DEST=ROOT/'migration_system/docs/verification/2026-11-29_full_v20_source_options'


def main():
    if DEST.exists():raise ValueError('immutable_output_required')
    core=binding()
    focused=RUNS/'source_option_validation_v20_20261129'
    proof=read(focused/'green/result.json')
    if not proof['successful'] or proof['implementation_sha256']!=core:
        raise ValueError('same_core_focused_green_required')
    tests={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}
    write_once(DEST/'protocol.json',{'scope':'same_core_complete_regression_not_model_rate',
        'module_count':len(MODULES),'expected_tests':460,'implementation_sha256':core,'test_sha256':tests,
        'workers':1,'module_timeout_seconds':480,'real_model_calls':0,'cloud_database_access':False,
        'prior_v19_450_pass_preserved':True,'focused_manifest_sha256':hashed(focused/'SHA256SUMS.txt'),
        'script_sha256':hashed(Path(__file__)),'helper_sha256':hashed(Path(helper.__file__))})
    for name in core:write_once(DEST/'implementation'/name,(ROOT/'migration_system'/name).read_bytes().decode('utf-8'))
    for name in MODULES:write_once(DEST/'tests'/(name+'.py'),(ROOT/'migration_system/tests'/(name+'.py')).read_text(encoding='utf-8'))
    helper.DEST=DEST;rows=[]
    with ThreadPoolExecutor(max_workers=1) as pool:
        for future in as_completed([pool.submit(helper.run,n) for n in MODULES]):rows.append(future.result())
    if core!=binding() or tests!={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}:
        raise ValueError('core_or_tests_changed_during_complete_suite')
    rows.sort(key=lambda r:MODULES.index(r['module']))
    report={'successful':all(r['exit_code']==0 for r in rows),'tests_run':sum(r['tests_run'] for r in rows),
        'module_results':rows,'implementation_sha256':core,'real_model_calls':0,'cloud_database_access':False}
    write_once(DEST/'test-results.json',report)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:v for k,v in report.items() if k not in ('module_results','implementation_sha256')},ensure_ascii=True),flush=True)
    return 0 if report['successful'] and report['tests_run']==460 else 1


if __name__=='__main__':raise SystemExit(main())
