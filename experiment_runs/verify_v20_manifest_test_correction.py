"""Retest only the corrected provenance expectation; retain the full failed run."""
import json
from pathlib import Path
from analyze_coverage import ROOT,read,write_once,hashed
from replay_general_repairs_v3 import binding
import check_general_repairs_v11 as helper

PRIOR=ROOT/'migration_system/docs/verification/2026-11-29_full_v20_source_options'
DEST=ROOT/'migration_system/docs/verification/2026-11-29_v20_manifest_test_correction'
NAME='test_refactor_reuse'


def main():
    if DEST.exists():raise ValueError('immutable_output_required')
    old=read(PRIOR/'test-results.json');protocol=read(PRIOR/'protocol.json');core=binding()
    if core!=old['implementation_sha256'] or old['tests_run']!=460:
        raise ValueError('unchanged_core_full_run_required')
    failures=[r['module'] for r in old['module_results'] if r['exit_code']!=0]
    if failures!=[NAME]:raise ValueError('only_manifest_expectation_failure_expected')
    tests={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in protocol['test_sha256']}
    if [n for n in tests if tests[n]!=protocol['test_sha256'][n]]!=[NAME]:
        raise ValueError('only_one_test_expectation_change_allowed')
    write_once(DEST/'protocol.json',{'scope':'same_core_combined_regression_with_explicit_provenance_test_correction',
        'prior_manifest_sha256':hashed(PRIOR/'SHA256SUMS.txt'),'implementation_sha256':core,
        'test_sha256':tests,'prior_untouched_tests':455,'retested_tests':5,
        'correction':'three_declared_source_option_evolutions_reduce_byte_identical_files_85_to_82_no_behavior_assertion_removed',
        'real_model_calls':0,'cloud_database_access':False,'script_sha256':hashed(Path(__file__))})
    write_once(DEST/'corrected-test.py',(ROOT/'migration_system/tests'/(NAME+'.py')).read_text(encoding='utf-8'))
    helper.DEST=DEST;result=helper.run(NAME)
    if core!=binding() or tests!={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in tests}:
        raise ValueError('core_or_tests_changed')
    rows=[result if r['module']==NAME else r for r in old['module_results']]
    report={'successful':all(r['exit_code']==0 for r in rows),'tests_run':sum(r['tests_run'] for r in rows),
        'module_results':rows,'implementation_sha256':core,'real_model_calls':0,'cloud_database_access':False,
        'same_core_455_previous_tests_plus_5_retested':True,'original_full_failure_preserved':True}
    write_once(DEST/'test-results.json',report)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:v for k,v in report.items() if k not in ('module_results','implementation_sha256')},ensure_ascii=True))
    return 0 if report['successful'] and report['tests_run']==460 else 1


if __name__=='__main__':raise SystemExit(main())
