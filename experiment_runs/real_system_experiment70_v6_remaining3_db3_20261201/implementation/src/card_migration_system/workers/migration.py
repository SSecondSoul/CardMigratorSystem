"""Single-machine real worker; shared OS guard fences checkpoint and paid calls."""
from threading import Event
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from ..application.migrations import MigrationService,binding
from ..application.service import ServiceError
from ..persistence.runtime_lock import execution_guard,RuntimeBusyError
from ..persistence.migrations import MigrationJob
from .migration_health import MigrationHeartbeat,report_event,safe_failure
from ..graph.migration import execute_migration
from ..reporting.identity import digest
from ..observability.failures import database_failure,recording_failed,record_interruption,RECORDING_FAILED


def _record_interruption(base,key,error):
    try:
        artifact=record_interruption(base.storage,key,error)
    except Exception as incident_error:
        error.add_note('migration_local_incident_write_failed')
        report_event('migration_local_incident_write_failed',**safe_failure(incident_error))
    else:
        report_event('migration_execution_interrupted',migration_id=key,
            local_incident=artifact,automatic_retry=False,**safe_failure(error))


class JobPollDisconnected(ServiceError):
    """Only the side-effect-free ID query failed; no job has been dispatched."""
    def __init__(self):
        super().__init__('migration_job_poll_disconnected')


def _poll_disconnect(engine,error):
    args=getattr(error.orig,'args',())
    return (error.connection_invalidated or
        (engine.dialect.name=='mysql' and args and type(args[0]) is int
         and args[0] in (2006,2013,2055)))


def next_job_id(engine):
    # This is observation, not ownership. The OS execution guard below and
    # existing business transactions still fence job execution and paid calls.
    # Never load large request/state JSON just to discover a job ID.
    try:
        with engine.connect() as connection:
            try:
                return connection.scalar(select(MigrationJob.id)
                    .where(MigrationJob.status.in_(('queued','running')))
                    .order_by(MigrationJob.created_at,MigrationJob.id).limit(1))
            except DBAPIError as error:
                if _poll_disconnect(engine,error):
                    try:connection.invalidate()
                    except Exception:pass
                raise
    except DBAPIError as error:
        if not _poll_disconnect(engine,error):raise
        raise JobPollDisconnected() from error


def run_migration_worker(base,*,once=False,stop_event=None,interval=1):
    stop=stop_event or Event()
    identity=digest(binding(base.settings))
    poll_failures=0
    with MigrationHeartbeat(base.engine,identity) as health:
        while not stop.is_set():
            health.require_not_failed()
            if health.can_claim():
                try:
                    result=work_once(base,claim_guard=health.can_claim)
                except JobPollDisconnected as error:
                    poll_failures+=1
                    report_event('migration_job_poll_failed',failures=poll_failures,
                        fatal=once or poll_failures>=3,read_only=True,
                        **safe_failure(error.__cause__))
                    if once or poll_failures>=3:raise
                    # Retry only a fresh read, never execute_migration or a
                    # business transaction. Stop/heartbeat gates apply again.
                    stop.wait(max(1,interval)*poll_failures)
                    continue
                if poll_failures and result['status'] not in ('busy','waiting_for_heartbeat'):
                    report_event('migration_job_poll_recovered',read_only=True)
                    poll_failures=0
                if once and result['status']!='waiting_for_heartbeat':return result
            stop.wait(interval)
    return {'status':'stopped'}


def work_once(base,*,service=None,interrupt_after=None,claim_guard=None):
    try:
        with execution_guard(base.settings.runtime_dir):
            if claim_guard and not claim_guard():return {'status':'waiting_for_heartbeat'}
            # A crashed worker's running row can replay committed receipts,
            # never resend an unknown call. No business lock for this read.
            key=next_job_id(base.engine)
            if claim_guard and not claim_guard():return {'status':'waiting_for_heartbeat'}
            if not key:return {'status':'idle'}
            ledger=service or MigrationService(base)
            try:return execute_migration(ledger,key,interrupt_after=interrupt_after)
            except Exception as error:
                if database_failure(error) or recording_failed(error):
                    _record_interruption(base,key,error)
                    raise
                try:
                    ledger.update(key,status='blocked',stop_reason=getattr(error,'code',type(error).__name__))
                    return ledger.report(key)
                except Exception as recording_error:
                    error.add_note(RECORDING_FAILED)
                    # Attach the recording error as a cause before writing the
                    # local evidence, without another cloud transaction.
                    error.__cause__=recording_error
                    _record_interruption(base,key,error)
                    raise error from recording_error
    except RuntimeBusyError:return {'status':'busy'}
