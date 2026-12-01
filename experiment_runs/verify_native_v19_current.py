"""One-core v18/v19 focused suite plus the corrected legacy semantic assertion."""
import importlib
import io
import json
from pathlib import Path
import sys
import unittest
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding
from verify_v18_codec_focused import MODULES as EARLIER
from card_migration_system.adapters.engine import verify_engine

NEW=('test_native_fidelity_v19','test_native_ownership_v19','test_native_checked_v19',
    'test_native_computed_class_v19','test_native_computed_capture_v19','test_native_shared_contract_v19')
MODULES=(*EARLIER,*NEW,'test_general_repairs_v3')


def main():
    output=RUNS/'native_v19_current_20261129'
    if output.exists():
        raise ValueError('immutable_output_required')
    core=binding()
    tests={n:hashed(PROJECT/'tests'/(n+'.py')) for n in MODULES}
    write_once(output/'protocol.json',{'scope':'same_core_focused_regressions_not_model_rate',
        'implementation_sha256':core,'test_sha256':tests,'engine':verify_engine(PROJECT/'engine'),
        'module_count':len(MODULES),'expected_tests':95,'script_sha256':hashed(Path(__file__)),
        'legacy_class_text_assertion_replaced_by_complete_static_token_condition_proof':True,
        'native_checked_extra_source_default_attribute_rejection_cases_added_after_initial_GREEN':True,
        'prior_literal_and_native_harness_failures_preserved':True,
        'partial_full_attempt_preserved':'migration_system/docs/verification/2026-11-29_full_v19_native/interrupted.json',
        'real_model_calls':0,'cloud_database_access':False})
    for name in core:
        write_once(output/'implementation'/name,(PROJECT/name).read_bytes().decode('utf-8'))
    sys.path.insert(0,str(PROJECT/'tests'))
    suite=unittest.TestSuite()
    for name in MODULES:
        write_once(output/'tests'/(name+'.py'),(PROJECT/'tests'/(name+'.py')).read_text(encoding='utf-8'))
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)))
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    if core!=binding() or tests!={n:hashed(PROJECT/'tests'/(n+'.py')) for n in MODULES}:
        raise ValueError('implementation_or_tests_changed_during_suite')
    write_once(output/'log.txt',stream.getvalue())
    report={'tests':result.testsRun,'successful':result.wasSuccessful(),'failures':len(result.failures),'errors':len(result.errors),
        'implementation_sha256':core,'model_calls':0,'cloud_database_access':False}
    write_once(output/'summary.json',report)
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k:v for k,v in report.items() if k!='implementation_sha256'},ensure_ascii=True),flush=True)
    return 0 if result.wasSuccessful() and result.testsRun==95 else 1


if __name__=='__main__':
    raise SystemExit(main())
