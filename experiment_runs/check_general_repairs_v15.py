"""Fixed full related suite and RED for owner metadata and CRLF transport."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import importlib,io,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from analyze_coverage import ROOT,write_once,hashed
from replay_general_repairs_v3 import binding
from check_general_repairs_v13 import MODULES as PREVIOUS
import check_general_repairs_v11 as helper

NEW=('test_event_method_ownership_v15','test_legacy_source_newlines_v15')
MODULES=(*PREVIOUS,'test_raw_prop_initialization_v14','test_raw_prop_initialization_loop_v14',*NEW)
DEST=ROOT/'migration_system/docs/verification/2026-11-26_full_v15'
OLD=ROOT/'experiment_runs/parent_initialization_v14_replay_20261126/implementation'


def red():
    sys.path.insert(0,str(ROOT/'migration_system/tests'))
    from card_migration_system.adapters.ssm import _environment
    with tempfile.TemporaryDirectory(prefix='cardmig-v15-old-') as temp:
        project=Path(temp)
        shutil.copytree(OLD/'engine',project/'engine')
        shutil.copytree(ROOT/'migration_system/engine/node_modules',project/'engine/node_modules')
        worker=OLD/'src/card_migration_system/adapters/legacy_worker.py'
        def old_stage(repository,action,*,source,code,ssm,errors=None,visual_errors=None):
            value={'action':action,'source':source,'code':code,'ssm':ssm,'errors':errors or [],'visual_errors':visual_errors or []}
            p=subprocess.run([sys.executable,'-s',str(worker),str(project/'engine')],
                input=json.dumps(value).encode(),capture_output=True,timeout=90,cwd=project,env=_environment(),check=True)
            r=json.loads(p.stdout)
            if r.get('status')!='completed':raise ValueError('old_worker_unavailable')
            return r['result']
        suite=unittest.TestSuite()
        for name in NEW:
            m=importlib.import_module(name);m.PROJECT=project;m.legacy_stage=old_stage
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(m))
        stream=io.StringIO();r=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
        write_once(DEST/'red/log.txt',stream.getvalue())
        write_once(DEST/'red/result.json',{'scope':'same_six_new_tests_on_frozen_v14_engine_AND_source_writer',
            'tests_run':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),'real_model_calls':0,
            'old_snapshot':str(OLD.relative_to(ROOT)),'old_worker_sha256':hashed(worker)})
        print(json.dumps({'phase':'RED','tests':r.testsRun,'failures':len(r.failures),'errors':len(r.errors)}),flush=True)
        if not r.failures or r.errors:raise ValueError('expected_RED_without_infrastructure_failure')


def main():
    if DEST.exists():raise ValueError('choose_new_immutable_output')
    core=binding();tests={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}
    write_once(DEST/'protocol.json',{'scope':'fixed_current_full_related_regressions_no_cloud_model_or_DB',
        'implementation_sha256':core,'tests_sha256':tests,'workers':2,'module_timeout_seconds':480,
        'production_budget_or_threshold_changed':False,'real_model_calls':0,'cloud_database_access':False,
        'script_sha256':hashed(Path(__file__)),'runner_helper_sha256':hashed(Path(helper.__file__))})
    for name in core:write_once(DEST/'implementation'/name,(ROOT/'migration_system'/name).read_bytes().decode('utf-8'))
    for n in MODULES:write_once(DEST/'tests'/(n+'.py'),(ROOT/'migration_system/tests'/(n+'.py')).read_bytes().decode('utf-8'))
    red();helper.DEST=DEST;entries=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for f in as_completed([pool.submit(helper.run,n) for n in MODULES]):entries.append(f.result())
    if binding()!=core or tests!={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}:raise ValueError('implementation_or_tests_changed')
    entries.sort(key=lambda r:MODULES.index(r['module']))
    result={'successful':all(r['exit_code']==0 for r in entries),'tests_run':sum(r['tests_run'] for r in entries),
        'module_results':entries,'implementation_sha256':core,'real_model_calls':0,'cloud_database_access':False}
    write_once(DEST/'test-results.json',result)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:result[k] for k in ('successful','tests_run','real_model_calls')}),flush=True)
    raise SystemExit(0 if result['successful'] else 1)


if __name__=='__main__':main()
