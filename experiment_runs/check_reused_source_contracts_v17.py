"""Seal supplemental reused legacy contract witnesses against this core."""
import argparse,json,re
from pathlib import Path
from analyze_coverage import ROOT,RUNS,write_once,hashed
from replay_general_repairs_v3 import binding
import check_general_repairs_v11 as helper


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',a.output):raise ValueError('safe_output_name_required')
    dest=RUNS/a.output
    if dest.exists():raise ValueError('choose_new_immutable_output')
    name='test_reused_source_contract_witnesses_v17';test=ROOT/'migration_system/tests'/(name+'.py')
    core=binding();test_hash=hashed(test)
    write_once(dest/'protocol.json',{'scope':'supplemental_reused_positive_negative_fixtures_not_all_legacy_tests',
        'implementation_sha256':core,'test_sha256':test_hash,'model_calls':0,'cloud_database_access':False,
        'script_sha256':hashed(Path(__file__)),'helper_sha256':hashed(Path(helper.__file__))})
    write_once(dest/'test.py',test.read_bytes().decode('utf-8'));helper.DEST=dest
    result=helper.run(name)
    if binding()!=core or hashed(test)!=test_hash:raise ValueError('implementation_or_test_changed')
    report={'successful':result['exit_code']==0,'tests_run':result['tests_run'],'module_results':[result],
        'implementation_sha256':core,'test_sha256':test_hash,'model_calls':0,'cloud_database_access':False}
    write_once(dest/'test-results.json',report)
    write_once(dest/'SHA256SUMS.txt',''.join(hashed(f)+'  '+f.relative_to(dest).as_posix()+'\n' for f in sorted(dest.rglob('*')) if f.is_file()))
    print(json.dumps({k:report[k] for k in ('successful','tests_run','model_calls')}),flush=True)
    return 0 if report['successful'] else 1


if __name__=='__main__':raise SystemExit(main())
