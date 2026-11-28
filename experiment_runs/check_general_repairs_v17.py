"""Same-version complete related regressions for the frozen v17 implementation."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
import json
from analyze_coverage import ROOT,read,write_once,hashed
from replay_general_repairs_v3 import binding
from check_general_repairs_v16 import MODULES as PREVIOUS
import check_general_repairs_v11 as helper

NEW=('test_event_payload_v17','test_missing_class_v17','test_linear_reorder_v17',
     'test_quoted_shorthand_v17','test_unquoted_model_v17')
MODULES=(*PREVIOUS,*NEW)
DEST=ROOT/'migration_system/docs/verification/2026-11-27_full_v17'
PROOFS=('event_payload_v17_verified_20261127','missing_class_v17_final_20261127',
        'linear_reorder_v17_native_20261127','quoted_shorthand_v17_final_20261127',
        'unquoted_model_v17_composed_20261127')


def main():
    if DEST.exists():raise ValueError('choose_new_immutable_output')
    core=binding();tests={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}
    evidence={}
    for name in PROOFS:
        path=ROOT/'experiment_runs'/name;red=read(path/'red/result.json');green=read(path/'green/result.json')
        for line in (path/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest,relative=line.split('  ',1)
            if hashed(path/relative)!=digest:raise ValueError('focused_evidence_changed')
        if red['errors'] or not red['failures'] or not green['successful']:
            raise ValueError('focused_red_green_proof_required')
        evidence[name]={'manifest_sha256':hashed(path/'SHA256SUMS.txt'),'red':red,'green':green,
            'scope':'incremental_focused_proof_core_may_predate_final_aggregate'}
    write_once(DEST/'protocol.json',{'scope':'same_version_full_related_regressions_NOT_new_model_experiment',
        'implementation_sha256':core,'tests_sha256':tests,'workers':2,'module_timeout_seconds':480,
        'real_model_calls':0,'cloud_database_access':False,'production_budget_or_threshold_changed':False,
        'focused_proofs':evidence,'script_sha256':hashed(Path(__file__)),
        'runner_helper_sha256':hashed(Path(helper.__file__))})
    for name in core:write_once(DEST/'implementation'/name,(ROOT/'migration_system'/name).read_bytes().decode('utf-8'))
    for n in MODULES:write_once(DEST/'tests'/(n+'.py'),(ROOT/'migration_system/tests'/(n+'.py')).read_bytes().decode('utf-8'))
    helper.DEST=DEST;entries=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in as_completed([pool.submit(helper.run,n) for n in MODULES]):entries.append(future.result())
    if binding()!=core or tests!={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}:
        raise ValueError('implementation_or_tests_changed')
    entries.sort(key=lambda r:MODULES.index(r['module']))
    result={'successful':all(r['exit_code']==0 for r in entries),'tests_run':sum(r['tests_run'] for r in entries),
        'module_results':entries,'implementation_sha256':core,'real_model_calls':0,'cloud_database_access':False}
    write_once(DEST/'test-results.json',result)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:result[k] for k in ('successful','tests_run','real_model_calls')}),flush=True)
    return 0 if result['successful'] else 1


if __name__=='__main__':raise SystemExit(main())
