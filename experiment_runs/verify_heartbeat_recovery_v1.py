"""Immutable operational regression and isolated cloud-lock verification.

Cloud phase writes only a new diagnostic presence row, left stopped for audit.
No task/model-call rows are created, updated, retried or deleted.
"""
import argparse
import json
from pathlib import Path
import time
from uuid import uuid4

from analyze_coverage import ROOT, read, write_once, hashed
from replay_general_repairs_v3 import binding as source_binding
import check_general_repairs_v11 as helper

PROJECT = ROOT / 'migration_system'
DEST = PROJECT / 'docs/verification/2026-12-01_heartbeat_recovery_v1'
BASELINE = ROOT / 'experiment_runs/real_system_experiment70_v6_20261130'
CHANGED = {
    'src/card_migration_system/workers/migration.py',
    'src/card_migration_system/workers/migration_health.py',
    'src/card_migration_system/persistence/worker_health.py',
}


def changes():
    before = read(BASELINE / 'implementation_sha256.json')
    current = source_binding()
    changed = {name for name, digest in current.items()
               if before.get('implementation/' + name) != digest}
    removed = {name.removeprefix('implementation/') for name in before
               if name.removeprefix('implementation/') not in current
               and Path(name).parts[1] in ('src', 'browser', 'engine')
               and Path(name).suffix in ('.py', '.mjs', '.cjs', '.js', '.json')}
    if changed != CHANGED or removed:
        raise ValueError('unexpected_non_heartbeat_implementation_change')
    return {name: {'old': before.get('implementation/' + name), 'new': current[name]}
            for name in sorted(changed)}


def seal(folder):
    write_once(folder / 'SHA256SUMS.txt', ''.join(
        hashed(p) + '  ' + p.relative_to(folder).as_posix() + '\n'
        for p in sorted(folder.rglob('*')) if p.is_file()))


def regression():
    output = DEST / 'regression'
    if output.exists(): raise ValueError('immutable_output_required')
    previous = read(PROJECT / 'docs/verification/2026-11-30_full_v20_guard/test-results.json')
    modules = [row['module'] for row in previous['module_results']]
    modules += ['test_migration_heartbeat_recovery', 'test_mysql_runtime', 'test_operations']
    assert len(set(modules)) == len(modules)
    core = source_binding()
    tests = {name: hashed(PROJECT / 'tests' / (name + '.py')) for name in modules}
    write_once(output / 'protocol.json', {
        'scope': 'v20_migration_regression_plus_heartbeat_and_mysql_operations',
        'implementation_sha256': core, 'changes_from_v6': changes(),
        'test_sha256': tests, 'module_count': len(modules),
        'workers': 1, 'module_timeout_seconds': 480,
        'model_calls': 0, 'cloud_database_access': False,
        'script_sha256': hashed(Path(__file__)), 'helper_sha256': hashed(Path(helper.__file__)),
    })
    for name in core:
        write_once(output / 'implementation' / name, (PROJECT / name).read_text(encoding='utf-8'))
    for name in modules:
        write_once(output / 'tests' / (name + '.py'), (PROJECT / 'tests' / (name + '.py')).read_text(encoding='utf-8'))
    helper.DEST = output
    results = [helper.run(name) for name in modules]
    if core != source_binding() or tests != {name: hashed(PROJECT / 'tests' / (name + '.py')) for name in modules}:
        raise ValueError('implementation_or_tests_changed_during_verification')
    report = {'successful': all(row['exit_code'] == 0 for row in results),
              'tests_run': sum(row['tests_run'] for row in results),
              'module_results': results, 'implementation_sha256': core,
              'model_calls': 0, 'cloud_database_access': False}
    write_once(output / 'test-results.json', report)
    seal(output)
    print(json.dumps({key:report[key] for key in ('successful','tests_run','model_calls')}), flush=True)
    return 0 if report['successful'] else 1


def cloud():
    from sqlalchemy import text
    from card_migration_system.config import load_settings
    from card_migration_system.persistence.database import engine_for_settings, require_schema, transaction
    from card_migration_system.persistence.worker_health import publish_presence
    from card_migration_system.application.migrations import binding
    from card_migration_system.reporting.identity import digest
    output = DEST / 'cloud'
    if output.exists(): raise ValueError('immutable_output_required')
    report = read(DEST / 'regression/test-results.json')
    if not report['successful'] or report['implementation_sha256'] != source_binding():
        raise ValueError('same_version_full_regression_required')
    settings = load_settings(config_file='configs/mysql_multi_user.local.toml')
    engine = engine_for_settings(settings)
    owner, probe_lock = uuid4().hex, 'cardmig-health-test:' + uuid4().hex
    result = {'scope':'isolated_mutex_probe_not_model_migration', 'model_calls':0,
              'diagnostic_presence_owner':owner, 'changes_from_v6':changes(),
              'business_rows_modified':False, 'unknown_calls_retried':False,
              'expected_worker_binding_sha256':digest(binding(settings))}
    try:
        require_schema(engine)
        with engine.connect() as reader:
            active = reader.execute(text("SELECT COUNT(*) FROM migration_jobs WHERE status IN ('queued','running')")).scalar()
            calls_before = reader.execute(text('SELECT COUNT(*) FROM migration_model_calls')).scalar()
        if active: raise ValueError('active_jobs_prevent_cloud_probe')
        original_lock = engine._cardmig_mysql_lock
        engine._cardmig_mysql_lock = probe_lock
        with engine.connect() as holder:
            acquired = holder.execute(text('SELECT GET_LOCK(:name, 0)'), {'name':probe_lock}).scalar()
            holder.commit()
            if acquired != 1: raise ValueError('isolated_probe_lock_not_acquired')
            try:
                started = time.monotonic()
                try:
                    with transaction(engine): pass
                except ValueError as error:
                    if str(error) != 'mysql_transaction_lock_unavailable': raise
                    result['original_mutex_path_under_contention'] = str(error)
                else: raise ValueError('isolated_lock_did_not_reproduce_contention')
                result['original_mutex_wait_seconds'] = round(time.monotonic() - started, 3)
                started = time.monotonic()
                publish_presence(engine, owner, __import__('os').getpid(), result['expected_worker_binding_sha256'],
                                 state='diagnostic_probe', last_seen=time.time())
                result['independent_presence_committed_while_mutex_held'] = True
                result['presence_write_seconds'] = round(time.monotonic() - started, 3)
            finally:
                holder.rollback()
                released = holder.execute(text('SELECT RELEASE_LOCK(:name)'), {'name':probe_lock}).scalar()
                holder.commit()
                result['isolated_probe_lock_released'] = released == 1
                engine._cardmig_mysql_lock = original_lock
        publish_presence(engine, owner, __import__('os').getpid(), result['expected_worker_binding_sha256'],
                         state='diagnostic_stopped', last_seen=time.time())
        with engine.connect() as reader:
            calls_after = reader.execute(text('SELECT COUNT(*) FROM migration_model_calls')).scalar()
            state = reader.execute(text('SELECT state FROM worker_health WHERE id=:id'), {'id':owner}).scalar()
        if calls_before != calls_after or state != 'diagnostic_stopped' or not result['isolated_probe_lock_released']:
            raise ValueError('cloud_probe_invariant_failed')
        result.update(status='verified', model_call_count_unchanged=True,
                      diagnostic_row_left_stopped=True, schema_changed=False)
        write_once(output / 'result.json', result)
        seal(output)
        print(json.dumps(result, ensure_ascii=True), flush=True)
        return 0
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('regression', 'cloud'))
    return {'regression':regression, 'cloud':cloud}[parser.parse_args().phase]()


if __name__ == '__main__': raise SystemExit(main())
