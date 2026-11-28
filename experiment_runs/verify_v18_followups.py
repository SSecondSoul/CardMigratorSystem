"""Verify current v18 focused modules, preserving the failed test-harness attempt."""
import importlib
import io
import json
import sys
import unittest
from analyze_coverage import RUNS, hashed, write_once
from replay_general_repairs_v3 import PROJECT, binding


def main():
    output = RUNS / 'v18_followup_focused_verified_20261128'
    if output.exists():
        raise ValueError('choose_new_immutable_output')
    core = binding()
    modules = ['test_repair_context_catalog_v18', 'test_repair_context_followup_v18',
               'test_class_branch_factor_v18', 'test_template_receiver_modifier_v18', 'test_single_reparent_v18']
    sys.path.insert(0, str(PROJECT / 'tests'))
    suite = unittest.TestSuite()
    for name in modules:
        write_once(output / 'tests' / (name + '.py'), (PROJECT / 'tests' / (name + '.py')).read_text(encoding='utf-8'))
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)))
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    if binding() != core:
        raise ValueError('core_changed_during_verification')
    summary = {'scope': 'generic_focused_tests_not_real_model_rate', 'tests': result.testsRun,
        'failures': len(result.failures), 'errors': len(result.errors), 'successful': result.wasSuccessful(),
        'implementation_sha256': core, 'real_model_calls': 0, 'cloud_database_access': False,
        'preserved_initial_attempt': 'single_reparent_v18_20261128',
        'test_harness_corrections': ['styles live on each browser snapshot, not top-level result',
            'idempotence concerns the move; preexisting class reflection can run after restored ownership'],
        'old_RED_is_not_relabelled_as_the_corrected_test': True}
    write_once(output / 'log.txt', log.getvalue())
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
