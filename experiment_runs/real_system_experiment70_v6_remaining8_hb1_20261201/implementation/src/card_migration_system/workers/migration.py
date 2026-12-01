"""Single-machine real worker; shared OS guard fences checkpoint and paid calls."""
from threading import Event
from sqlalchemy import select

from ..application.migrations import MigrationService,binding
from ..persistence.database import transaction
from ..persistence.runtime_lock import execution_guard,RuntimeBusyError
from ..persistence.migrations import MigrationJob
from .migration_health import MigrationHeartbeat
from ..graph.migration import execute_migration
from ..reporting.identity import digest


def run_migration_worker(base,*,once=False,stop_event=None,interval=1):
    stop=stop_event or Event()
    identity=digest(binding(base.settings))
    with MigrationHeartbeat(base.engine,identity) as health:
        while not stop.is_set():
            health.require_not_failed()
            if health.can_claim():
                result=work_once(base,claim_guard=health.can_claim)
                if once and result['status']!='waiting_for_heartbeat':return result
            stop.wait(interval)
    return {'status':'stopped'}


def work_once(base,*,service=None,interrupt_after=None,claim_guard=None):
    try:
        with execution_guard(base.settings.runtime_dir):
            if claim_guard and not claim_guard():return {'status':'waiting_for_heartbeat'}
            with transaction(base.engine) as s:
                # A crashed worker's 'running' row can replay committed receipts, never resend an unknown call.
                row=s.scalar(select(MigrationJob).where(MigrationJob.status.in_(('queued','running'))).order_by(MigrationJob.created_at).limit(1))
                key=row.id if row else None
            if claim_guard and not claim_guard():return {'status':'waiting_for_heartbeat'}
            if not key:return {'status':'idle'}
            ledger=service or MigrationService(base)
            try:return execute_migration(ledger,key,interrupt_after=interrupt_after)
            except Exception as error:
                ledger.update(key,status='blocked',stop_reason=getattr(error,'code',type(error).__name__))
                return ledger.report(key)
    except RuntimeBusyError:return {'status':'busy'}
