"""Same-core aggregate of all v18 focused tests, with honest RED provenance."""
import importlib
import io
import json
from pathlib import Path
import sys
import unittest
from analyze_coverage import RUNS, hashed, read, write_once
from replay_general_repairs_v3 import PROJECT, binding
from card_migration_system.adapters.engine import verify_engine

MODULES = ('test_repair_context_catalog_v18', 'test_repair_context_followup_v18',
    'test_class_branch_factor_v18', 'test_template_receiver_modifier_v18', 'test_single_reparent_v18',
    'test_template_quote_encoding_v18', 'test_static_template_offsets_v18', 'test_quote_lexical_scope_v18',
    'test_component_registry_tags_v18', 'test_repair_context_unlocked_v18', 'test_san_contract_v18')


def main():
    output = RUNS / 'v18_codec_focused_current_20261129'
    if output.exists():
        raise ValueError('immutable_output_required')
    core = binding()
    tests = {name: hashed(PROJECT / 'tests' / (name + '.py')) for name in MODULES}
    write_once(output / 'protocol.json', {'scope': 'same_core_v18_focused_aggregate_not_real_model_rate',
        'implementation_sha256': core, 'tests_sha256': tests, 'model_calls': 0, 'cloud_database_access': False,
        'single_reparent_initial_RED_harness_corrections_preserved': 'v18_followup_focused_verified_20261128',
        'quote_initial_fixture_and_staged_compatibility_failures_preserved': True,
        'old_partial_attempts_not_reclassified_as_current_GREEN': True,
        'engine': verify_engine(PROJECT / 'engine'), 'script_sha256': hashed(Path(__file__))})
    sys.path.insert(0, str(PROJECT / 'tests'))
    suite = unittest.TestSuite()
    for name in MODULES:
        write_once(output / 'tests' / (name + '.py'), (PROJECT / 'tests' / (name + '.py')).read_text(encoding='utf-8'))
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)))
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    if binding() != core or tests != {n: hashed(PROJECT / 'tests' / (n + '.py')) for n in MODULES}:
        raise ValueError('core_or_tests_changed')
    summary = {'scope': 'same_core_focused_tests_not_complete_regression_or_component_rate',
        'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'successful': result.wasSuccessful(), 'implementation_sha256': core,
        'model_calls': 0, 'cloud_database_access': False, 'new_real_batch_submitted': False}
    write_once(output / 'log.txt', stream.getvalue())
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
