"""Verify native follow-up without overwriting the first two harness failures."""
import importlib
import io
import json
from pathlib import Path
import sys
import unittest
from analyze_coverage import RUNS, read, write_once, hashed
from replay_general_repairs_v3 import PROJECT, binding
from card_migration_system.adapters.engine import verify_engine


def main():
    output = RUNS / 'native_fidelity_v19_verified_20261129'
    if output.exists():
        raise ValueError('immutable_output_required')
    initial = RUNS / 'native_fidelity_v19_20261129'
    baseline = read(initial / 'red/result.json')
    first = read(initial / 'green/result.json')
    if baseline['failures'] != 9 or baseline['errors'] or first['failures'] != 2 or first['errors']:
        raise ValueError('preserved_initial_attempt_required')
    module = 'test_native_fidelity_v19'
    test = PROJECT / 'tests' / (module + '.py')
    core = binding()
    write_once(output / 'protocol.json', {'scope':'native_source_proof_focused_not_model_rate',
        'initial_attempts_preserved': initial.name,
        'harness_correction':'Raw Vue AST contains binding:key, San uses trackby; use existing production SSM projection, keep exact DOM and live-state assertions, add static class check.',
        'same_assertion_RED_GREEN_claimed':False,
        'test_sha256':hashed(test), 'script_sha256':hashed(Path(__file__)),
        'implementation_sha256':core, 'engine':verify_engine(PROJECT / 'engine'),
        'real_model_calls':0, 'cloud_database_access':False})
    write_once(output / 'test.py', test.read_text(encoding='utf-8'))
    sys.path.insert(0,str(PROJECT / 'tests'))
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(module)))
    if core != binding():
        raise ValueError('core_changed_during_test')
    write_once(output / 'log.txt',stream.getvalue())
    report={'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'successful':result.wasSuccessful(),'implementation_sha256':core,'model_calls':0,'cloud_database_access':False}
    write_once(output / 'summary.json',report)
    write_once(output / 'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k:v for k,v in report.items() if k!='implementation_sha256'},ensure_ascii=True),flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':
    raise SystemExit(main())
