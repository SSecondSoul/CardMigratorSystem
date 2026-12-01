"""Native MySQL UPDATE shape/rowcount check without changing any task row.

Only a pre-verified nonexistent ID is passed to the real update method. No
tables, jobs, accounts, quotas or model-call rows are created or altered.
"""
import json
from uuid import uuid4
import time

from verify_execution_db_recovery_v3 import DEST,PROJECT,BATCH,KEY,source_binding
from analyze_coverage import read,write_once,hashed
from verify_heartbeat_recovery_v1 import seal
import run_experiment as runner
from run_worker_diagnostic import diagnostic


def main():
    from sqlalchemy import select,text,event
    from pymysql.constants import CLIENT
    from card_migration_system.application.migrations import MigrationService,binding
    from card_migration_system.application.service import ServiceError
    from card_migration_system.persistence.worker_health import workers
    from card_migration_system.reporting.identity import digest
    report=read(DEST/'regression/test-results.json')
    if not report['successful'] or report['implementation_sha256']!=source_binding():
        raise ValueError('same_version_associated_regression_required')
    output=DEST/'cloud'
    if output.exists():raise ValueError('immutable_output_required')
    load,Service,*_=runner.imports()
    settings=load(config_file=read(BATCH/'protocol.json')['system_config'])
    base=Service(settings)
    service=MigrationService(base)
    sql=[]
    missing=uuid4().hex
    def snapshot():
        with base.engine.connect() as c:
            job=c.execute(text('SELECT status,stage,stop_reason,updated_at,SHA2(CAST(state AS CHAR),256) AS state_sha256,SHA2(CAST(request AS CHAR),256) AS request_sha256,SHA2(CAST(binding AS CHAR),256) AS binding_sha256 FROM migration_jobs WHERE id=:id'),{'id':KEY}).mappings().one()
            calls=c.execute(text('SELECT ordinal,status,request_sha256 FROM migration_model_calls WHERE job_id=:id ORDER BY ordinal'),{'id':KEY}).mappings().all()
            total=c.scalar(text('SELECT COUNT(*) FROM migration_model_calls'))
            return {'job':dict(job),'calls':[dict(x) for x in calls],'total_call_rows':total}
    try:
        with base.engine.connect() as c:
            if c.scalar(select(workers.c.id).where(workers.c.state=='migration_worker',workers.c.last_seen>time.time()-35).limit(1)):
                raise ValueError('stop_worker_before_cloud_probe')
            active=c.execute(text("SELECT id FROM migration_jobs WHERE status IN ('queued','running')")).scalars().all()
            if active!=[KEY]:raise ValueError('unexpected_active_job_inventory')
            if c.scalar(text('SELECT id FROM migration_jobs WHERE id=:id'),{'id':missing}):
                raise ValueError('probe_identifier_already_exists')
            found_rows=bool(c.connection.driver_connection.client_flag & CLIENT.FOUND_ROWS)
        before=snapshot()
        def observed(conn,cursor,statement,parameters,context,many):sql.append(statement)
        event.listen(base.engine,'before_cursor_execute',observed)
        started=time.monotonic()
        try:
            try:service.update(missing,stage='diagnostic_no_matching_row')
            except ServiceError as error:
                if error.code!='not_found' or error.status!=404:raise
            else:raise ValueError('nonexistent_id_was_not_rejected')
        finally:event.remove(base.engine,'before_cursor_execute',observed)
        after=snapshot()
        upper=[statement.upper() for statement in sql]
        if (before!=after or not found_rows
                or sum(s.startswith('UPDATE MIGRATION_JOBS') for s in upper)!=1
                or any(s.startswith('SELECT') and 'MIGRATION_JOBS' in s for s in upper)):
            raise ValueError('cloud_update_or_preservation_invariant_failed')
        for item in read(DEST/'before/database_metadata.json')['files']:
            base.storage.read(item['relative_path'],item['sha256'])
        for name,fingerprint in read(DEST/'before/batch_files_sha256.json').items():
            if hashed(BATCH/name)!=fingerprint:raise ValueError('original_batch_changed')
        result={'status':'verified','scope':'native_nonexistent_row_update_and_preservation',
            'single_update_without_job_select':True,'mysql_found_rows_enabled':found_rows,
            'not_found_status':404,'elapsed_seconds':round(time.monotonic()-started,3),
            'original_job_and_calls_unchanged':True,'original_batch_files_unchanged':True,
            'model_calls':0,'model_call_rows_unchanged':True,'business_rows_modified':False,
            'ddl_executed':False,'expected_new_worker_binding_sha256':digest(binding(settings)),
            'old_job_admission_changed':False,'replay_authorized':False}
        write_once(output/'result.json',result);seal(output)
        print(json.dumps(result),flush=True)
    finally:base.close()


if __name__=='__main__':
    try:main()
    except Exception as error:
        print(json.dumps({'status':'blocked','diagnostic':diagnostic(error)}),flush=True)
        raise SystemExit(2)
