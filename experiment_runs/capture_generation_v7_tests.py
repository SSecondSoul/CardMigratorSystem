"""Immutable offline regression receipt for a named v7 repair phase."""
import argparse
import importlib
import json
import sys
import unittest

from repair_v7_corpus import DEST
from run_experiment import ROOT, SYSTEM, write_once as write_bytes
from analyze_coverage import hashed, write_once
from replay_general_repairs_v3 import binding


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase')
    parser.add_argument('modules', nargs='+')
    parser.add_argument('--extra-source',action='append',default=[])
    args = parser.parse_args()
    if not args.phase.replace('_', '').isalnum():
        raise ValueError('invalid_phase')
    folder = DEST / args.phase
    if folder.exists():
        raise ValueError('immutable_phase_exists')
    sys.path.insert(0, str(SYSTEM / 'tests'))
    core = binding()
    tests = {name: hashed(SYSTEM / 'tests' / (name + '.py')) for name in args.modules}
    extras={}
    for name in args.extra_source:
        path=(ROOT/name).resolve()
        if not path.is_relative_to(ROOT.resolve()) or path.suffix not in ('.py','.mjs','.cjs','.js','.json') or not path.is_file():
            raise ValueError('invalid_extra_source')
        extras[path.relative_to(ROOT.resolve()).as_posix()]=hashed(path)
    write_once(folder / 'protocol.json', {'implementation_sha256': core,
        'test_sha256': tests,'extra_source_sha256':extras, 'model_calls': 0, 'cloud_database_access': False})
    for name in args.modules:
        write_bytes(folder / 'tests' / (name + '.py'), (SYSTEM / 'tests' / (name + '.py')).read_bytes())
    for name in extras:
        write_bytes(folder/'extra-sources'/name,(ROOT/name).read_bytes())
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name)) for name in args.modules)
    with (folder / 'test.log').open('x', encoding='utf-8') as log:
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    unchanged = core == binding() and all(hashed(SYSTEM / 'tests' / (name + '.py')) == sha for name, sha in tests.items())
    extras_unchanged=all(hashed(ROOT/name)==sha for name,sha in extras.items())
    unchanged=unchanged and extras_unchanged
    receipt = {'successful': result.wasSuccessful() and unchanged, 'tests_run': result.testsRun,
        'failures': len(result.failures), 'errors': len(result.errors),
        'implementation_unchanged': unchanged,'extra_sources_unchanged':extras_unchanged,
        'model_calls': 0, 'cloud_database_access': False}
    write_once(folder / 'result.json', receipt)
    write_once(folder / 'SHA256SUMS.json', {p.relative_to(folder).as_posix(): hashed(p) for p in folder.rglob('*') if p.is_file()})
    print(json.dumps(receipt), flush=True)
    if not receipt['successful']:
        sys.exit(1)


if __name__ == '__main__':
    main()
