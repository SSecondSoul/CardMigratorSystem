"""Freeze infrastructure-only regression and isolated cloud timeout evidence.

No task submission, paid model calls, production mutex takeover or automatic
write retries. Historical v6 and hb1 experiment directories remain untouched.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time
from uuid import uuid4

from analyze_coverage import ROOT,read,write_once,hashed
from replay_general_repairs_v3 import binding as source_binding
import check_general_repairs_v11 as helper
from verify_heartbeat_recovery_v1 import BASELINE,CHANGED as HB1_CHANGED,seal

PROJECT=ROOT/'migration_system'
DEST=PROJECT/'docs/verification/2026-12-01_worker_poll_recovery_v2'
CHANGED=HB1_CHANGED|{'src/card_migration_system/persistence/database.py'}
MODULES=('test_worker_poll_recovery','test_migration_heartbeat_recovery',
    'test_mysql_runtime','test_mysql_connection','test_mysql_archive',
    'test_mysql_app_provision','test_mysql_bootstrap_cli','test_mysql_handoff',
    'test_portable_database','test_operations','test_multi_user',
    'test_multi_user_workbench','test_modular_system','test_modular_safety',
    'test_dynamic_setter_production','test_reporting','test_vertical_slice')


def changes():
    before=read(BASELINE/'implementation_sha256.json')
    current=source_binding()
    changed={n for n,h in current.items() if before.get('implementation/'+n)!=h}
    removed={n for n in before if n.startswith(('implementation/src/',
        'implementation/browser/','implementation/engine/'))
        and n.removeprefix('implementation/') not in current}
    if changed!=CHANGED or removed:raise ValueError('non_infrastructure_source_drift')
    return {n:{'old':before.get('implementation/'+n),'new':current[n]} for n in sorted(changed)}


def regression():
    output=DEST/'regression'
    if output.exists():raise ValueError('immutable_output_required')
    core=source_binding()
    tests={n:hashed(PROJECT/'tests'/(n+'.py')) for n in MODULES}
    write_once(output/'protocol.json',{
        'scope':'impact_regression_not_repeat_of_hb1_full_531',
        'previous_full_suite':'2026-12-01_heartbeat_recovery_v1/regression',
        'implementation_sha256':core,'changes_from_v6':changes(),
        'test_sha256':tests,'module_count':len(MODULES),'workers':2,
        'model_calls':0,'cloud_database_access':False,
        'script_sha256':hashed(Path(__file__))})
    for n in CHANGED:write_once(output/'implementation'/n,(PROJECT/n).read_text(encoding='utf-8'))
    for n in MODULES:write_once(output/'tests'/(n+'.py'),(PROJECT/'tests'/(n+'.py')).read_text(encoding='utf-8'))
    helper.DEST=output
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(helper.run,MODULES))
    if core!=source_binding() or tests!={n:hashed(PROJECT/'tests'/(n+'.py')) for n in MODULES}:
        raise ValueError('source_or_test_changed_during_verification')
    report={'successful':all(r['exit_code']==0 for r in results),
        'tests_run':sum(r['tests_run'] for r in results),'module_results':results,
        'implementation_sha256':core,'model_calls':0,'cloud_database_access':False}
    write_once(output/'test-results.json',report)
    seal(output)
    print(json.dumps({k:report[k] for k in ('successful','tests_run','model_calls')}),flush=True)
    return 0 if report['successful'] else 1


def confirm():
    """Retain the initial document-drift failure and recheck unchanged tests."""
    previous=read(DEST/'regression/test-results.json')
    if previous['implementation_sha256']!=source_binding():
        raise ValueError('production_changed_after_regression')
    failed=[r['module'] for r in previous['module_results'] if r['exit_code']!=0]
    if failed!=['test_mysql_handoff']:raise ValueError('unexpected_failure_requires_review')
    output=DEST/'confirmed'
    if output.exists():raise ValueError('immutable_output_required')
    helper.DEST=output
    original=read(DEST/'regression/protocol.json')['test_sha256']
    if any(hashed(PROJECT/'tests'/(n+'.py'))!=h for n,h in original.items()):
        raise ValueError('tests_changed_after_regression')
    write_once(output/'protocol.json',{'scope':'recheck_generated_handoff_metadata_only',
        'initial_failure_preserved':True,'production_and_test_sha256_unchanged':True,
        'script_sha256':hashed(Path(__file__)),
        'refreshed_files':{str(p.relative_to(PROJECT)):hashed(p)
            for version in ('v1','v2') for p in (PROJECT/'docs/deployment'/('mysql_handoff_'+version)).iterdir()
            if p.is_file()},'model_calls':0,'cloud_database_access':False})
    fixed=helper.run('test_mysql_handoff')
    rows=[fixed if r['module']=='test_mysql_handoff' else r for r in previous['module_results']]
    result={**previous,'successful':all(r['exit_code']==0 for r in rows),
        'module_results':rows,'initial_failure_preserved':True,
        'handoff_recheck_tests_run':fixed['tests_run']}
    write_once(output/'test-results.json',result)
    seal(output)
    print(json.dumps({k:result[k] for k in ('successful','tests_run','model_calls')}),flush=True)
    return 0 if result['successful'] else 1


def cloud():
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError
    from card_migration_system.config import load_settings
    from card_migration_system.persistence.database import engine_for_settings,require_schema,transaction
    from card_migration_system.workers.migration import next_job_id
    from card_migration_system.application.migrations import binding
    from card_migration_system.reporting.identity import digest
    report=read(DEST/'confirmed/test-results.json')
    if not report['successful'] or report['implementation_sha256']!=source_binding():
        raise ValueError('same_version_impact_regression_required')
    output=DEST/'cloud'
    if output.exists():raise ValueError('immutable_output_required')
    settings=load_settings(config_file='configs/mysql_multi_user.local.toml')
    engine=engine_for_settings(settings)
    result={'scope':'own_session_timeout_and_fresh_read_not_model_migration',
        'model_calls':0,'business_rows_modified':False,'schema_changed':False,
        'expected_worker_binding_sha256':digest(binding(settings)),
        'changes_from_v6':changes()}
    try:
        require_schema(engine)
        with engine.connect() as reader:
            active=reader.scalar(text("SELECT COUNT(*) FROM migration_jobs WHERE status IN ('queued','running')"))
            calls=reader.scalar(text('SELECT COUNT(*) FROM migration_model_calls'))
        if active:raise ValueError('active_jobs_prevent_timeout_probe')
        # Only this diagnostic engine uses an isolated, randomly named lock.
        # Reproduce a DBAPI read timeout while holding our own session lock;
        # no application rows are written and no existing lock is released.
        original_lock=engine._cardmig_mysql_lock
        engine._cardmig_mysql_lock='cardmig-poll-test:'+uuid4().hex
        probe_lock=engine._cardmig_mysql_lock
        started=time.monotonic()
        try:
            with transaction(engine) as session:
                session.execute(text('SELECT SLEEP(12)')).scalar()
        except OperationalError as error:
            code=error.orig.args[0] if error.orig.args else None
            if code!=2013:raise
            result.update(original_driver_code_preserved=code,
                invalidated_connection=error.connection_invalidated,
                cleanup_note_present='mysql_transaction_lock_cleanup_failed' in getattr(error,'__notes__',()),
                timeout_seconds=round(time.monotonic()-started,3))
        else:raise ValueError('probe_did_not_reproduce_expected_read_timeout')
        finally:engine._cardmig_mysql_lock=original_lock
        # The sleeping statement may briefly outlive the disconnected client;
        # wait only on our randomly named diagnostic lock, never force release.
        released=False
        for _ in range(6):
            with engine.connect() as reader:
                released=reader.scalar(text('SELECT IS_USED_LOCK(:name)'),{'name':probe_lock}) is None
            if released:break
            time.sleep(1)
        if not released:raise ValueError('own_diagnostic_session_not_yet_closed')
        result['fresh_read_job_id']=next_job_id(engine)
        with engine.connect() as reader:
            after=reader.scalar(text('SELECT COUNT(*) FROM migration_model_calls'))
        if calls!=after or result['fresh_read_job_id'] is not None:
            raise ValueError('cloud_state_changed_during_probe')
        result.update(status='verified',isolated_lock_released=True,
            model_call_count_unchanged=True,fresh_poll_succeeded=True)
        write_once(output/'result.json',result)
        seal(output)
        print(json.dumps(result,ensure_ascii=True),flush=True)
        return 0
    finally:engine.dispose()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('regression','confirm','cloud'))
    raise SystemExit({'regression':regression,'confirm':confirm,'cloud':cloud}[parser.parse_args().phase]())
