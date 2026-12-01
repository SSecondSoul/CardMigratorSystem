"""Seal focused RED before production edits, then GREEN in a fresh process."""
import argparse
import importlib
import io
import json
import re
import sys
import unittest
from pathlib import Path

from analyze_coverage import RUNS, hashed, read, write_once
from replay_general_repairs_v3 import PROJECT, binding


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', choices=('red', 'green'), required=True)
    parser.add_argument('--module', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--baseline-checkpoint', help='RED only: a sealed earlier v18 summary with the same core')
    parser.add_argument('--capture-current-baseline', action='store_true', help='RED only: freeze the current implementation before changing it')
    args = parser.parse_args()
    if not re.fullmatch(r'test_[a-z0-9_]+', args.module) or not re.fullmatch(r'[a-z0-9_]+', args.output):
        raise ValueError('local_safe_module_and_output_required')
    output = RUNS / args.output
    test = PROJECT / 'tests' / (args.module + '.py')
    before = binding()
    if args.capture_current_baseline and (args.phase!='red' or args.baseline_checkpoint):
        raise ValueError('capture_current_is_RED_only_and_exclusive')
    if args.phase == 'red':
        if output.exists():
            raise ValueError('choose_new_immutable_output')
        if args.capture_current_baseline:
            for relative,digest in before.items():
                dest=output/'implementation'/relative
                write_once(dest,(PROJECT/relative).read_bytes().decode('utf-8'))
                if hashed(dest)!=digest:
                    raise ValueError('captured_current_baseline_changed')
        elif args.baseline_checkpoint:
            if not re.fullmatch(r'[a-z0-9_]+', args.baseline_checkpoint):
                raise ValueError('safe_baseline_checkpoint_required')
            checkpoint = RUNS / args.baseline_checkpoint
            if not (checkpoint / 'SHA256SUMS.txt').is_file():
                raise ValueError('sealed_baseline_checkpoint_required')
            for line in (checkpoint / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
                digest, relative = line.split('  ', 1)
                if hashed(checkpoint / relative) != digest:
                    raise ValueError('baseline_checkpoint_changed')
            prior = checkpoint / 'summary.json'
            if not prior.is_file():
                prior = checkpoint / 'green/result.json'
            if read(prior)['implementation_sha256'] != before:
                raise ValueError('RED_requires_same_core_as_prior_checkpoint')
        else:
            frozen = read(RUNS / 'real_system_experiment70_v5_20261128/implementation_sha256.json')
            if any(frozen.get('implementation/' + k) != v for k, v in before.items()):
                raise ValueError('RED_requires_unchanged_v5_baseline')
        write_once(output / 'protocol.json', {'scope': 'generic_focused_RED_GREEN_not_model_rate',
            'module': args.module, 'red_implementation_sha256': before, 'test_sha256': hashed(test),
            'baseline_checkpoint': args.baseline_checkpoint,
            'current_baseline_captured_before_edits':args.capture_current_baseline,
            'script_sha256': hashed(Path(__file__)), 'real_model_calls': 0, 'cloud_database_access': False})
        write_once(output / 'test.py', test.read_bytes().decode('utf-8'))
    else:
        if not (output / 'red/result.json').is_file():
            raise ValueError('frozen_RED_required_first')
        if hashed(test) != read(output / 'protocol.json')['test_sha256']:
            raise ValueError('focused_test_changed_after_RED')
    sys.path.insert(0, str(PROJECT / 'tests'))
    module = importlib.import_module(args.module)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(module))
    if binding() != before:
        raise ValueError('implementation_changed_during_focused_test')
    record = {'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'successful': result.wasSuccessful(), 'implementation_sha256': before,
        'test_sha256': hashed(test), 'real_model_calls': 0, 'cloud_database_access': False}
    write_once(output / args.phase / 'log.txt', stream.getvalue())
    write_once(output / args.phase / 'result.json', record)
    if args.phase == 'green':
        write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
            for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in record.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)
    return 0 if ((not result.wasSuccessful() and not result.errors) if args.phase == 'red' else result.wasSuccessful()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
