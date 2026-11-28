"""Run unchanged shipping RED assertions against an isolated syntax prototype.

Only target_syntax is routed to the staged CLI. Actual browser capture remains
the installed production evaluator, so cooked JS strings and DOM are real.
"""
import importlib
import argparse
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from analyze_coverage import RUNS, hashed, read, write_once
from replay_general_repairs_v3 import PROJECT, binding
from card_migration_system.adapters.ssm import _environment


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if not args.output.replace('_', '').isalnum():
        raise ValueError('safe_output_required')
    output = RUNS / args.output
    if output.exists():
        raise ValueError('immutable_output_required')
    stage = RUNS / 'staging_v18_codec/browser'
    files = {p.name: hashed(p) for p in stage.glob('*.mjs')}
    core = binding()
    modules = {'test_quote_lexical_scope_v18': 'quote_lexical_scope_v18_20261128',
               'test_template_quote_encoding_v18': 'template_quote_encoding_container_proof_v18_20261128',
               'test_static_template_offsets_v18': 'static_template_offsets_v18_20261128'}
    sys.path.insert(0, str(PROJECT / 'tests'))
    def staged(settings, source, code, *, normalize=False):
        process = subprocess.run(['node', str(stage / 'syntax-cli.mjs')], input=json.dumps({
            'repository': str(settings.repository_root), 'source': source, 'code': code,
            'action': 'normalize' if normalize else 'inspect'}).encode(), capture_output=True,
            timeout=30, cwd=settings.project_root, env=_environment())
        if process.returncode:
            raise RuntimeError(process.stderr.decode('utf-8', errors='replace')[:1500])
        return json.loads(process.stdout)
    suite = unittest.TestSuite()
    for name, evidence in modules.items():
        test = PROJECT / 'tests' / (name + '.py')
        prior = read(RUNS / evidence / 'protocol.json')
        if hashed(test) != prior['test_sha256']:
            raise ValueError('test_changed_after_RED')
        module = importlib.import_module(name)
        module.target_syntax = staged
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
        write_once(output / 'tests' / (name + '.py'), test.read_text(encoding='utf-8'))
    for name in files:
        write_once(output / 'implementation' / name, (stage / name).read_text(encoding='utf-8'))
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    if binding() != core or files != {p.name: hashed(p) for p in stage.glob('*.mjs')}:
        raise ValueError('shipping_or_staged_core_changed')
    summary = {'scope': 'isolated_parser_with_real_installed_browser_not_production_integration',
        'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'successful': result.wasSuccessful(), 'staged_sha256': files,
        'shipping_implementation_sha256': core, 'production_core_changed': False,
        'real_model_calls': 0, 'cloud_database_access': False}
    write_once(output / 'log.txt', log.getvalue())
    write_once(output / 'summary.json', summary)
    write_once(output / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(output).as_posix() + '\n'
        for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k not in ('shipping_implementation_sha256', 'staged_sha256')}, ensure_ascii=True), flush=True)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
