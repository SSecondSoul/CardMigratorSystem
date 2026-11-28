"""Focused engineering proof on frozen v4 and current code; no model/cloud DB."""
import argparse,importlib,io,json,re,shutil,sys,tempfile,unittest
from dataclasses import replace
from pathlib import Path
from analyze_coverage import ROOT,RUNS,write_once,hashed,read
from replay_general_repairs_v3 import binding,PROJECT
from card_migration_system.config import load_settings

MODULE='test_event_payload_v17'


def run(module,destination):
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(module))
    write_once(destination/'log.txt',stream.getvalue())
    record={'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'successful':result.wasSuccessful(),'cloud_model_calls':0,'cloud_database_access':False}
    write_once(destination/'result.json',record)
    return record


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',default='event_payload_v17_proof_20261127')
    parser.add_argument('--module',default=MODULE)
    args=parser.parse_args()
    if not args.output.replace('_','').isalnum():raise ValueError('single_safe_output_name_required')
    if not re.fullmatch(r'test_[a-z0-9_]+',args.module):raise ValueError('local_test_module_required')
    destination=RUNS/args.output
    if destination.exists():raise ValueError('choose_new_immutable_output')
    baseline=RUNS/'real_system_experiment70_v4_20261127'
    implementation=binding();test=PROJECT/'tests'/(args.module+'.py')
    frozen=read(baseline/'implementation_sha256.json')
    for relative,expected in frozen.items():
        if hashed(baseline/relative)!=expected:raise ValueError('frozen_v4_changed')
    write_once(destination/'protocol.json',{'scope':'focused_generic_repair_RED_frozen_v4_GREEN_current','module':args.module,
        'implementation_sha256':implementation,'test_sha256':hashed(test),'script_sha256':hashed(Path(__file__)),
        'frozen_v4_manifest_sha256':hashed(baseline/'implementation_sha256.json'),
        'cloud_model_calls':0,'cloud_database_access':False,'budget_or_threshold_changed':False})
    write_once(destination/'test.py',test.read_bytes().decode('utf-8'))
    sys.path.insert(0,str(PROJECT/'tests'));module=importlib.import_module(args.module)
    original_settings=module.load_settings;settings=load_settings(project_root=PROJECT,environ={})
    with tempfile.TemporaryDirectory(prefix='cardmig-event-v17-red-') as directory:
        project=Path(directory)
        for name in ('browser','engine'):
            shutil.copytree(baseline/'implementation'/name,project/name)
            shutil.copytree(PROJECT/name/'node_modules',project/name/'node_modules')
        module.PROJECT=project
        module.load_settings=lambda **kw:replace(settings,project_root=project,repository_root=project/'engine')
        red=run(module,destination/'red')
    module.PROJECT=PROJECT;module.load_settings=original_settings
    green=run(module,destination/'green')
    if binding()!=implementation or hashed(test)!=read(destination/'protocol.json')['test_sha256']:
        raise ValueError('implementation_or_tests_changed')
    write_once(destination/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(destination).as_posix()+'\n' for p in sorted(destination.rglob('*')) if p.is_file()))
    print(json.dumps({'RED':red,'GREEN':green,'output':destination.name},ensure_ascii=True))
    return 0 if red['failures'] and not red['errors'] and green['successful'] else 1


if __name__=='__main__':raise SystemExit(main())
