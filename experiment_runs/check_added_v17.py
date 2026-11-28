"""Compare identical tests against frozen v17 and a proposed project, no model/DB."""
import argparse,json,re,shutil,subprocess,sys,tempfile
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT

BASE=PROJECT/'docs/verification/2026-11-27_full_v17'
DRIVER='''import importlib,io,json,sys,unittest
from pathlib import Path
project=Path(sys.argv[1]);sys.path.insert(0,str(project/'src'));sys.path.insert(1,sys.argv[2])
# Bind the tested package before the shared fixture adds the working checkout
# to sys.path. Otherwise a frozen Python comparison would silently test HEAD.
import card_migration_system.config
m=importlib.import_module(sys.argv[3]);m.PROJECT=project
# Imported test utilities also own their Node helper roots. Updating only the
# selected test's PROJECT would silently run an unchanged checkout helper.
for helper in list(sys.modules.values()):
 if getattr(helper,'__name__','').startswith('test_') and hasattr(helper,'PROJECT'):helper.PROJECT=project
stream=io.StringIO();r=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(m))
loaded={n:str(Path(v.__file__).resolve()) for n,v in sys.modules.items() if n.startswith('card_migration_system') and getattr(v,'__file__',None)}
assert loaded and all(Path(p).is_relative_to(project) for p in loaded.values()),'tested_package_escaped_project'
print(json.dumps({'tests':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),'successful':r.wasSuccessful(),'log':stream.getvalue(),
 'loaded_system_modules_inside_project':True,'test_helper_projects':{getattr(v,'__name__',''):str(v.PROJECT) for v in list(sys.modules.values()) if getattr(v,'__name__','').startswith('test_') and hasattr(v,'PROJECT')}},ensure_ascii=True))
'''


def run(project,module,dest):
    proc=subprocess.run([sys.executable,'-c',DRIVER,str(project),str(PROJECT/'tests'),module],
        capture_output=True,timeout=480,cwd=ROOT)
    if proc.returncode:raise ValueError('test_driver_failed:'+proc.stderr.decode(errors='replace')[:500])
    result=json.loads(proc.stdout);write_once(dest/'log.txt',result.pop('log'))
    write_once(dest/'result.json',{**result,'model_calls':0,'cloud_database_access':False});return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--project',default=str(PROJECT));p.add_argument('--module',required=True)
    p.add_argument('--output',required=True);a=p.parse_args()
    if not re.fullmatch(r'test_[a-z0-9_]+',a.module) or not re.fullmatch(r'[A-Za-z0-9_-]+',a.output):raise ValueError('safe_local_names_required')
    dest=RUNS/a.output;project=Path(a.project).resolve()
    if dest.exists():raise ValueError('choose_new_immutable_output')
    baseline=read(BASE/'test-results.json')
    if not baseline['successful']:raise ValueError('frozen_passing_v17_required')
    def binding(where):return {str(f.relative_to(where)).replace('\\','/'):hashed(f) for root in ('browser','engine','src/card_migration_system')
        for f in sorted((where/root).rglob('*')) if f.is_file() and f.suffix in ('.py','.mjs','.cjs','.js','.json')
        and 'node_modules' not in f.parts and '__pycache__' not in f.parts}
    core=binding(project);test=PROJECT/'tests'/(a.module+'.py')
    write_once(dest/'protocol.json',{'scope':'identical_generic_tests_RED_frozen_v17_GREEN_candidate',
        'project':str(project),'core_sha256':core,'test_sha256':hashed(test),
        'frozen_tests_manifest_sha256':hashed(BASE/'SHA256SUMS.txt'),'script_sha256':hashed(Path(__file__)),
        'model_calls':0,'cloud_database_access':False,'production_project':project==PROJECT})
    write_once(dest/'test.py',test.read_bytes().decode('utf-8'))
    with tempfile.TemporaryDirectory(prefix='cardmig-v17-added-red-') as directory:
        old=Path(directory)
        shutil.copytree(BASE/'implementation',old,dirs_exist_ok=True)
        for name in ('browser','engine'):shutil.copytree(PROJECT/name/'node_modules',old/name/'node_modules')
        shutil.copytree(PROJECT/'frontend/node_modules/vue',old/'frontend/node_modules/vue')
        (old/'configs').mkdir()
        for name in ('system.toml','development.toml'):shutil.copyfile(PROJECT/'configs'/name,old/'configs'/name)
        for relative,digest in baseline['implementation_sha256'].items():
            if hashed(old/relative)!=digest:raise ValueError('frozen_core_changed')
        red=run(old,a.module,dest/'red')
    green=run(project,a.module,dest/'green')
    if binding(project)!=core or hashed(test)!=read(dest/'protocol.json')['test_sha256']:raise ValueError('candidate_or_test_changed')
    write_once(dest/'SHA256SUMS.txt',''.join(hashed(f)+'  '+f.relative_to(dest).as_posix()+'\n' for f in sorted(dest.rglob('*')) if f.is_file()))
    print(json.dumps({'RED':red,'GREEN':green,'output':a.output},ensure_ascii=True),flush=True)
    return 0 if red['failures'] and not red['errors'] and green['successful'] else 1


if __name__=='__main__':raise SystemExit(main())
