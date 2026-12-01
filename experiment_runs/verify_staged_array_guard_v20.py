"""Verify a staged analyzer, without changing shipping code during other jobs."""
import importlib,io,json,subprocess,sys,unittest
from pathlib import Path
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding

STAGE=RUNS/'staging_v20_guard_20261130'
DEST=RUNS/'staged_array_guard_v20_20261130'
MODULES=('test_linear_reorder_v17','test_borrowed_array_copy_v20','test_borrowed_array_guard_v20')


def main():
    if DEST.exists():raise ValueError('immutable_output_required')
    core=binding();shipping=PROJECT/'engine/migration_pipeline/utils/source_array_transaction_semantics.cjs'
    red=read(RUNS/'borrowed_array_guard_v20_20261130/red/result.json')
    if red['errors'] or not red['failures'] or red['implementation_sha256']!=core:raise ValueError('same_core_genuine_red_required')
    files={p.name:hashed(p) for p in STAGE.iterdir() if p.is_file()};tests={n:hashed(PROJECT/'tests'/(n+'.py')) for n in MODULES}
    write_once(DEST/'protocol.json',{'scope':'staged_trusted_analyzer_compatibility_not_production_or_model_result',
        'shipping_implementation_sha256':core,'staged_sha256':files,'test_sha256':tests,
        'script_sha256':hashed(Path(__file__)),'real_model_calls':0,'cloud_database_access':False})
    for p in STAGE.iterdir():
        if p.is_file():write_once(DEST/p.name,p.read_text(encoding='utf-8'))
    sys.path.insert(0,str(PROJECT/'tests'))
    linear=importlib.import_module('test_linear_reorder_v17')
    def staged_rule(self,source=linear.SOURCE,code=linear.TARGET):
        process=subprocess.run(['node',str(STAGE/'cli.cjs'),str(STAGE/'source_array_transaction_semantics.cjs'),str(shipping)],
            input=json.dumps({'vue':source,'code':code,'repair':True}),text=True,encoding='utf-8',capture_output=True,check=True,timeout=20)
        result=json.loads(process.stdout);self.assertNotIn('error',result);return result
    linear.LinearReorderTests.rule=staged_rule
    suite=unittest.TestSuite()
    for name in MODULES:
        write_once(DEST/'tests'/(name+'.py'),(PROJECT/'tests'/(name+'.py')).read_text(encoding='utf-8'))
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)))
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    if core!=binding() or files!={p.name:hashed(p) for p in STAGE.iterdir() if p.is_file()}:
        raise ValueError('shipping_or_stage_changed')
    if tests!={n:hashed(PROJECT/'tests'/(n+'.py')) for n in MODULES}:raise ValueError('tests_changed')
    write_once(DEST/'log.txt',stream.getvalue())
    summary={'successful':result.wasSuccessful(),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'shipping_implementation_sha256':core,'staged_sha256':files,'real_model_calls':0,'cloud_database_access':False}
    write_once(DEST/'summary.json',summary)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:v for k,v in summary.items() if k not in ('shipping_implementation_sha256','staged_sha256')},ensure_ascii=True),flush=True)
    return 0 if result.wasSuccessful() and result.testsRun==13 else 1


if __name__=='__main__':raise SystemExit(main())
