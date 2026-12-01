"""Freeze the interrupted attempt; verify database-outage handling without models."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import importlib.util
import io
from pathlib import Path
import sqlite3
import time
import types
import unittest
from unittest.mock import patch

import run_experiment as runner
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding as source_binding
from verify_heartbeat_recovery_v1 import seal
import check_general_repairs_v11 as helper

PROJECT=runner.SYSTEM
DEST=PROJECT/'docs/verification/2026-12-01_execution_db_recovery_v3'
BATCH=runner.batch_dir('real_system_experiment70_v6_remaining8_hb2_20261201')
KEY='d79441fb5c20480d8084df0a46d84b01'
MODULES=('test_execution_db_recovery','test_worker_poll_recovery',
    'test_migration_heartbeat_recovery','test_mysql_runtime','test_mysql_connection',
    'test_modular_system','test_modular_safety','test_dynamic_setter_production',
    'test_operations','test_multi_user','test_multi_user_workbench','test_reporting',
    'test_vertical_slice','test_mysql_handoff','test_mysql_archive','test_production_scope')


def freeze():
    from sqlalchemy import text,select
    from card_migration_system.persistence.worker_health import workers
    load,Service,*_=runner.imports()
    output=DEST/'before'
    if output.exists():raise ValueError('immutable_evidence_already_exists')
    settings=load(config_file=read(BATCH/'protocol.json')['system_config'])
    runner.assert_frozen(BATCH,settings)
    base=Service(settings)
    try:
        with base.engine.connect() as c:
            online=c.scalar(select(workers.c.id).where(workers.c.state=='migration_worker',workers.c.last_seen>time.time()-35).limit(1))
            if online:raise ValueError('stop_worker_before_source_changes')
            job=c.execute(text('SELECT id,status,stage,stop_reason,OCTET_LENGTH(state) AS state_bytes FROM migration_jobs WHERE id=:id'),{'id':KEY}).mappings().one()
            calls=c.execute(text('SELECT ordinal,status,request_sha256 FROM migration_model_calls WHERE job_id=:id ORDER BY ordinal'),{'id':KEY}).mappings().all()
            files=c.execute(text('SELECT relative_path,sha256,kind FROM migration_files WHERE job_id=:id'),{'id':KEY}).mappings().all()
        if [x['status'] for x in calls]!=['returned']*3:
            raise ValueError('call_inventory_changed_requires_review')
        for item in files:
            content=base.storage.read(item['relative_path'],item['sha256'])
            runner.write_once(output/'artifacts'/item['relative_path'],content)
        # Copy only this job's checkpoints and pending writes, not other users'
        # graph records. BLOB values are encoded, never unpickled or executed.
        db=sqlite3.connect(settings.graph_database.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            checkpoints={}
            for table in ('checkpoints','writes'):
                columns=[x[1] for x in db.execute('PRAGMA table_info('+table+')')]
                if not columns:continue
                rows=db.execute('SELECT * FROM '+table+' WHERE thread_id=?',('migration:'+KEY,)).fetchall()
                schema=db.execute('SELECT sql FROM sqlite_master WHERE name=?',(table,)).fetchone()[0]
                checkpoints[table]={'columns':columns,'schema':schema,'rows':[
                    [{'base64':base64.b64encode(v).decode()} if isinstance(v,bytes) else v for v in row] for row in rows]}
        finally:db.close()
        write_once(output/'graph_checkpoints.json',checkpoints)
        for name in ('checkpoint.json','summary.json','protocol.json','continuation.json'):
            runner.write_once(output/'batch'/name,(BATCH/name).read_bytes())
        write_once(output/'batch_files_sha256.json',{
            p.relative_to(BATCH).as_posix():hashed(p) for p in BATCH.rglob('*') if p.is_file()})
        write_once(output/'implementation_sha256.json',source_binding())
        write_once(output/'database_metadata.json',{'job':dict(job),
            'calls':[dict(x) for x in calls],'files':[dict(x) for x in files],
            'model_calls_made_by_freeze':0,'database_rows_modified':False})
        for rel in ('src/card_migration_system/application/migrations.py',
                    'src/card_migration_system/graph/migration.py',
                    'src/card_migration_system/workers/migration.py'):
            runner.write_once(output/'implementation'/rel,(PROJECT/rel).read_bytes())
        seal(output)
        print(json.dumps({'status':'interrupted_attempt_frozen','calls_returned':len(calls),
            'artifacts_verified':len(files),'models_called':0}),flush=True)
    finally:base.close()


def regression():
    output=DEST/'regression'
    if output.exists():raise ValueError('immutable_output_required')
    core=source_binding()
    before=read(DEST/'before/implementation_sha256.json')
    changed={n for n,h in core.items() if before.get(n)!=h}
    expected={'src/card_migration_system/application/migrations.py',
        'src/card_migration_system/graph/migration.py','src/card_migration_system/workers/migration.py',
        'src/card_migration_system/observability/failures.py'}
    if changed!=expected or set(before)-set(core):raise ValueError('unexpected_migration_core_change')
    tests={n:hashed(PROJECT/'tests'/(n+'.py')) for n in MODULES}
    write_once(output/'protocol.json',{'scope':'execution_database_failure_associated_regression',
        'implementation_sha256':core,'test_sha256':tests,'workers':2,
        'changed_files':sorted(changed),'model_calls':0,'cloud_database_access':False,
        'script_sha256':hashed(Path(__file__))})
    for n in changed:runner.write_once(output/'implementation'/n,(PROJECT/n).read_bytes())
    for n in MODULES:runner.write_once(output/'tests'/(n+'.py'),(PROJECT/'tests'/(n+'.py')).read_bytes())
    helper.DEST=output
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(helper.run,MODULES))
    if core!=source_binding() or any(hashed(PROJECT/'tests'/(n+'.py'))!=h for n,h in tests.items()):
        raise ValueError('implementation_or_test_changed_during_verification')
    for name,digest in read(DEST/'before/batch_files_sha256.json').items():
        if hashed(BATCH/name)!=digest:raise ValueError('original_batch_mutated')
    report={'successful':all(r['exit_code']==0 for r in results),
        'tests_run':sum(r['tests_run'] for r in results),'module_results':results,
        'implementation_sha256':core,'model_calls':0,'cloud_database_access':False,
        'frozen_interrupted_batch_unchanged':True}
    write_once(output/'test-results.json',report)
    seal(output)
    print(json.dumps({k:report[k] for k in ('successful','tests_run','model_calls')}),flush=True)
    return 0 if report['successful'] else 1


def red():
    """Run the same five boundary assertions with the frozen hb2 handlers.

    Only the old function/module bodies are loaded in memory. Imports use the
    installed dependencies; this is not a full old-version production replay.
    """
    import sys
    sys.path.insert(0,str(PROJECT/'tests'))
    import test_execution_db_recovery as tests
    from card_migration_system.application.migrations import MigrationService
    output=DEST/'red'
    if output.exists():raise ValueError('immutable_output_required')
    old={}
    for kind,package in (('graph','graph'),('workers','workers'),('application','application')):
        path=DEST/'before/implementation/src/card_migration_system'/package/'migration.py'
        if kind=='application':path=path.with_name('migrations.py')
        module=types.ModuleType('card_migration_system.'+package+'._frozen_hb2')
        module.__package__='card_migration_system.'+package
        exec(compile(path.read_text(encoding='utf-8'),str(path),'exec'),module.__dict__)
        old[kind]=module
    selected=[tests.GraphFailureTests('test_database_failure_does_not_write_blocked_or_failure_report'),
        tests.GraphFailureTests('test_error_recording_failure_preserves_original_semantic_error'),
        tests.WorkerFailureTests('test_worker_stops_on_database_error_and_only_writes_local_evidence'),
        tests.WorkerFailureTests('test_failed_graph_error_recording_is_not_attempted_again_by_worker'),
        tests.DurableRecoveryTests('test_status_update_is_one_update_without_json_select')]
    stream=io.StringIO()
    with patch.object(tests,'graph',old['graph']),patch.object(tests,'worker',old['workers']), \
         patch.object(MigrationService,'update',old['application'].MigrationService.update):
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.TestSuite(selected))
    write_once(output/'log.txt',stream.getvalue())
    report={'scope':'five_same_boundary_assertions_on_frozen_hb2_handlers_with_current_dependencies',
        'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'expected_red':result.testsRun==5 and len(result.failures)==5 and not result.errors,
        'model_calls':0,'cloud_database_access':False,'old_production_modified':False}
    write_once(output/'result.json',report);seal(output)
    print(json.dumps(report),flush=True)
    return 0 if report['expected_red'] else 1


def archive_log(path):
    output=DEST/'user_diagnostic'
    if output.exists():raise ValueError('immutable_log_archive_exists')
    content=Path(path).read_bytes()
    lines=content.decode('utf-8-sig').splitlines()
    records=[json.loads(line) for line in lines if line.strip()]
    if not all(isinstance(x,dict) for x in records):raise ValueError('expected_structured_log')
    runner.write_once(output/'terminal.jsonl',content)
    write_once(output/'provenance.json',{'source':'user_supplied_attachment',
        'sha256':hashed(Path(path)),'records':len(records),'model_calls':0})
    seal(output)
    print(json.dumps({'status':'user_log_archived','records':len(records)}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('freeze','red','regression','archive-log'))
    parser.add_argument('--log-file')
    args=parser.parse_args()
    if args.phase=='archive-log':
        if not args.log_file:parser.error('--log-file required')
        raise SystemExit(archive_log(args.log_file))
    raise SystemExit({'freeze':freeze,'red':red,'regression':regression}[args.phase]())
