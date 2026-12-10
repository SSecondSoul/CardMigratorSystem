"""Offline API/browser regression with receipts; refuses external Python sockets."""
import argparse
from hashlib import sha256
import ipaddress
import json
from pathlib import Path
import socket
import sys
import time
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT / 'tests'), str(PROJECT / 'src')]
MODULES = (
    'test_fastapi_contract', 'test_browser_session', 'test_multi_user',
    'test_vertical_slice', 'test_workbench_api', 'test_production_scope',
    'test_ssm_workbench', 'test_registered_generation', 'test_registered_ssm_graph',
    'test_operations', 'test_reporting', 'test_modular_system',
    'test_modular_workbench', 'test_multi_user_workbench',
)


def hashes():
    paths = list((PROJECT / 'src/card_migration_system/interfaces').rglob('*.py'))
    paths += [PROJECT / 'requirements.lock', PROJECT / 'requirements-mysql.lock', PROJECT / 'pyproject.toml']
    paths += [p for p in (PROJECT / 'tests').glob('*.py')]
    return {p.relative_to(PROJECT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in paths}


def flatten(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(PROJECT / 'var'):
        raise ValueError('Choose a NEW output directory below migration_system/var')
    output.mkdir(parents=True)
    initial = hashes()
    tests = {}
    for module in MODULES:
        for test in flatten(unittest.defaultTestLoader.loadTestsFromName(module)):
            tests.setdefault(test.id(), test)
    (output / 'protocol.json').write_text(json.dumps({
        'modules': MODULES, 'case_ids': sorted(tests), 'hashes': initial,
        'scope': 'temporary_sqlite_native_asgi_browser_no_cloud_model_or_cloud_database',
        'not_full_migration_quality_regression': True,
    }, indent=2), encoding='utf8')
    original_connect = socket.socket.connect
    def loopback_only(sock, address):
        if isinstance(address, tuple):
            try:
                allowed = ipaddress.ip_address(address[0]).is_loopback
            except ValueError:
                allowed = address[0] == 'localhost'
            if not allowed:
                raise AssertionError('verification_external_network_forbidden')
        return original_connect(sock, address)
    print(json.dumps({'status': 'testing', 'cases': len(tests), 'output': str(output)}), flush=True)
    started = time.monotonic()
    with (output / 'test.log').open('w', encoding='utf8') as stream, patch('socket.socket.connect', loopback_only):
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.TestSuite(tests.values()))
    report = {
        'successful': result.wasSuccessful() and initial == hashes(),
        'tests_run': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'skipped': len(result.skipped), 'elapsed_seconds': round(time.monotonic() - started, 3),
        'implementation_and_tests_unchanged': initial == hashes(),
        'failure_ids': [test.id() for test, _ in result.failures + result.errors],
        'actual_cloud_model_calls': 0, 'cloud_database_access': False,
        'scope': 'api_contract_and_local_browser_regression_not_new70_migration',
    }
    (output / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print(json.dumps(report), flush=True)
    return 0 if report['successful'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
