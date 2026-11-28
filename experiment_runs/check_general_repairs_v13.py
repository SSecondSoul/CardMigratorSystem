"""Fixed v13 local suite and RED on frozen v12; never calls a model/DB."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from dataclasses import replace
import importlib,io,json,shutil,sys,tempfile,unittest
from pathlib import Path
from analyze_coverage import ROOT,write_once,hashed
from replay_general_repairs_v3 import binding
import check_general_repairs_v12 as previous
import check_general_repairs_v11 as helper

NEW=('test_inline_literal_initial_state_v13','test_inline_prop_initial_state_v13')
MODULES=(*previous.MODULES,*NEW)
DEST=ROOT/'migration_system/docs/verification/2026-11-26_followup_v13'
OLD=ROOT/'experiment_runs/composed_v12_followup_replay_20261126/implementation'


def red(settings):
    sys.path.insert(0,str(ROOT/'migration_system/tests'))
    with tempfile.TemporaryDirectory(prefix='cardmig-v13-old-browser-') as temp:
        project=Path(temp)
        for folder in ('browser','engine'):shutil.copytree(OLD/folder,project/folder)
        for folder in ('engine/node_modules','browser/node_modules','frontend/node_modules/vue'):
            shutil.copytree(ROOT/'migration_system'/folder,project/folder)
        (project/'configs').mkdir();shutil.copyfile(ROOT/'migration_system/configs/system.toml',project/'configs/system.toml')
        suite=unittest.TestSuite()
        for name in NEW:
            module=importlib.import_module(name);module.PROJECT=project
            module.load_settings=lambda **kw:replace(settings,project_root=project,repository_root=project/'engine')
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
        stream=io.StringIO();r=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
        write_once(DEST/'red/log.txt',stream.getvalue())
        write_once(DEST/'red/result.json',{'scope':'same_seven_new_tests_on_frozen_v12_not_current_production',
            'tests_run':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),
            'old_snapshot':str(OLD.relative_to(ROOT)),'old_snapshot_browser_sha256':{p.name:hashed(p) for p in (OLD/'browser').glob('*.mjs')},
            'installed_dependencies_copied':True,'real_model_calls':0})
        print(json.dumps({'phase':'RED','tests':r.testsRun,'failures':len(r.failures),'errors':len(r.errors)}),flush=True)
        if not r.failures or r.errors:raise ValueError('expected_RED_without_infrastructure_failure')


def main():
    from card_migration_system.config import load_settings
    if DEST.exists():raise ValueError('choose_new_immutable_output')
    core=binding();tests={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}
    write_once(DEST/'protocol.json',{'scope':'fixed_version_local_related_regressions_NOT_live_model_calls',
        'implementation_sha256':core,'tests_sha256':tests,'workers':2,'module_timeout_seconds':480,
        'production_timeout_or_budget_changed':False,'real_model_calls':0,'cloud_database_access':False,
        'script_sha256':hashed(Path(__file__)),'test_runner_helper_sha256':hashed(Path(helper.__file__))})
    for relative in core:write_once(DEST/'implementation'/relative,(ROOT/'migration_system'/relative).read_bytes().decode('utf-8'))
    for n in MODULES:write_once(DEST/'tests'/(n+'.py'),(ROOT/'migration_system/tests'/(n+'.py')).read_bytes().decode('utf-8'))
    red(load_settings(project_root=ROOT/'migration_system',environ={}))
    helper.DEST=DEST;entries=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for f in as_completed([pool.submit(helper.run,n) for n in MODULES]):entries.append(f.result())
    if binding()!=core or tests!={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}:raise ValueError('implementation_or_tests_changed')
    entries.sort(key=lambda r:MODULES.index(r['module']))
    report={'successful':all(r['exit_code']==0 for r in entries),'tests_run':sum(r['tests_run'] for r in entries),
        'module_results':entries,'implementation_sha256':core,'real_model_calls':0,'cloud_database_access':False}
    write_once(DEST/'test-results.json',report)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:report[k] for k in ('successful','tests_run','real_model_calls')}),flush=True)
    raise SystemExit(0 if report['successful'] else 1)


if __name__=='__main__':main()
