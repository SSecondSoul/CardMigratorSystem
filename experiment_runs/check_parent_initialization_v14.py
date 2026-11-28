"""Focused current recovery suite and frozen v13 RED, no cloud/model calls."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from dataclasses import replace
import importlib,io,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from analyze_coverage import ROOT,write_once,hashed
from replay_general_repairs_v3 import binding
import check_general_repairs_v11 as helper

NEW=('test_raw_prop_initialization_v14','test_raw_prop_initialization_loop_v14')
MODULES=(*NEW,'test_initialization_phase_v8','test_initialization_recovery_v9','test_refactor_reuse')
DEST=ROOT/'migration_system/docs/verification/2026-11-26_parent_initialization_v14'
OLD=ROOT/'experiment_runs/composed_v13_followup_replay_20261126/implementation'


def red(settings):
    sys.path.insert(0,str(ROOT/'migration_system/tests'))
    with tempfile.TemporaryDirectory(prefix='cardmig-v14-old-') as temp:
        project=Path(temp)
        for folder in ('browser','engine'):shutil.copytree(OLD/folder,project/folder)
        for folder in ('engine/node_modules','browser/node_modules','frontend/node_modules/vue'):
            shutil.copytree(ROOT/'migration_system'/folder,project/folder)
        (project/'configs').mkdir();shutil.copyfile(ROOT/'migration_system/configs/system.toml',project/'configs/system.toml')
        def inspect(source,code,repair=False):
            p=subprocess.run(['node',str(project/'engine/migration_pipeline/utils/bounded_semantics.cjs')],
                input=json.dumps({'vue':source,'code':code,'repair':repair}).encode(),capture_output=True,timeout=30,check=True)
            return json.loads(p.stdout)
        suite=unittest.TestSuite()
        for name in NEW:
            module=importlib.import_module(name);module.PROJECT=project;module.inspect=inspect
            module.load_settings=lambda **kw:replace(settings,project_root=project,repository_root=project/'engine')
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
        stream=io.StringIO();r=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
        write_once(DEST/'red/log.txt',stream.getvalue())
        write_once(DEST/'red/result.json',{'scope':'same_four_new_tests_on_frozen_v13',
            'tests_run':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),'old_snapshot':str(OLD.relative_to(ROOT)),
            'real_model_calls':0})
        print(json.dumps({'phase':'RED','tests':r.testsRun,'failures':len(r.failures),'errors':len(r.errors)}),flush=True)
        if not r.failures or r.errors:raise ValueError('expected_RED_without_infrastructure_failure')


def main():
    from card_migration_system.config import load_settings
    if DEST.exists():raise ValueError('choose_new_immutable_output')
    core=binding();tests={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}
    # This version differs from v13 only in the declared-prop guard and its
    # explicit reuse manifest. Do not sum v13 288 and current focused test counts.
    delta={name for name,value in core.items() if hashed(OLD/name)!=value}
    expected={'engine/migration_pipeline/utils/bounded_semantics.cjs','engine/MANIFEST.json'}
    if delta!=expected:raise ValueError('unexpected_production_delta')
    write_once(DEST/'protocol.json',{'scope':'focused_current_initialization_regressions_not_full_suite',
        'implementation_sha256':core,'tests_sha256':tests,'workers':2,'module_timeout_seconds':480,
        'real_model_calls':0,'cloud_database_access':False,'script_sha256':hashed(Path(__file__)),
        'test_runner_helper_sha256':hashed(Path(helper.__file__)),'changed_production_files':sorted(delta),
        'v13_288_tests_are_prior_version_not_current_test_total':True})
    for relative in core:write_once(DEST/'implementation'/relative,(ROOT/'migration_system'/relative).read_bytes().decode('utf-8'))
    for n in MODULES:write_once(DEST/'tests'/(n+'.py'),(ROOT/'migration_system/tests'/(n+'.py')).read_bytes().decode('utf-8'))
    red(load_settings(project_root=ROOT/'migration_system',environ={}))
    helper.DEST=DEST;entries=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for f in as_completed([pool.submit(helper.run,n) for n in MODULES]):entries.append(f.result())
    if binding()!=core or tests!={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}:raise ValueError('implementation_or_tests_changed')
    report={'successful':all(r['exit_code']==0 for r in entries),'tests_run':sum(r['tests_run'] for r in entries),
        'module_results':entries,'implementation_sha256':core,'real_model_calls':0,'cloud_database_access':False}
    write_once(DEST/'test-results.json',report)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:report[k] for k in ('successful','tests_run','real_model_calls')}),flush=True)
    raise SystemExit(0 if report['successful'] else 1)


if __name__=='__main__':main()
