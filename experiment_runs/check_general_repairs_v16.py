"""Fixed-version regressions, with the same new tests against frozen v15."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from dataclasses import replace
import importlib,importlib.util,io,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from analyze_coverage import ROOT,write_once,hashed
from replay_general_repairs_v3 import binding
from check_general_repairs_v15 import MODULES as PREVIOUS
import check_general_repairs_v11 as helper

NEW=('test_event_binding_contract_v16','test_dom_state_context_v16','test_option_shapes_v16')
MODULES=(*PREVIOUS,*NEW)
DEST=ROOT/'migration_system/docs/verification/2026-11-27_full_v16_final'
OLD=ROOT/'experiment_runs/composed_v15_full_replay_20261126/implementation'


def red():
    sys.path.insert(0,str(ROOT/'migration_system/tests'))
    from card_migration_system.adapters.ssm import _environment
    from card_migration_system.config import load_settings
    settings=load_settings(project_root=ROOT/'migration_system',environ={})
    spec=importlib.util.spec_from_file_location('card_migration_system.prompts._frozen_v15_context',
        OLD/'src/card_migration_system/prompts/repair_context.py')
    context=importlib.util.module_from_spec(spec);spec.loader.exec_module(context)
    with tempfile.TemporaryDirectory(prefix='cardmig-v16-old-') as temp:
        project=Path(temp)
        for name in ('browser','engine'):shutil.copytree(OLD/name,project/name)
        for name in ('engine','browser'):
            shutil.copytree(ROOT/f'migration_system/{name}/node_modules',project/name/'node_modules')
        shutil.copytree(ROOT/'migration_system/frontend/node_modules/vue',project/'frontend/node_modules/vue')
        (project/'configs').mkdir()
        shutil.copyfile(ROOT/'migration_system/configs/system.toml',project/'configs/system.toml')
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
            m.load_settings=lambda **kw:replace(settings,project_root=project,repository_root=project/'engine')
            if name=='test_dom_state_context_v16':
                m.relevant_ssm=context.relevant_ssm;m.project_prompt=context.project_prompt
            suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(m))
        stream=io.StringIO();r=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
        write_once(DEST/'red/log.txt',stream.getvalue())
        write_once(DEST/'red/result.json',{'scope':'same_15_tests_on_frozen_v15_engine_browser_and_repair_context',
            'tests_run':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),'real_model_calls':0,
            'old_snapshot':str(OLD.relative_to(ROOT)),'old_context_sha256':hashed(Path(spec.origin))})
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
    if binding()!=core or tests!={n:hashed(ROOT/'migration_system/tests'/(n+'.py')) for n in MODULES}:
        raise ValueError('implementation_or_tests_changed')
    entries.sort(key=lambda r:MODULES.index(r['module']))
    result={'successful':all(r['exit_code']==0 for r in entries),'tests_run':sum(r['tests_run'] for r in entries),
        'module_results':entries,'implementation_sha256':core,'real_model_calls':0,'cloud_database_access':False}
    write_once(DEST/'test-results.json',result)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:result[k] for k in ('successful','tests_run','real_model_calls')}),flush=True)
    raise SystemExit(0 if result['successful'] else 1)


if __name__=='__main__':main()
