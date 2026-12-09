"""Outage boundaries and receipt replay; all models/DBs here are local fixtures."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'src'))
from sqlalchemy import event,select
from sqlalchemy.exc import OperationalError
from card_migration_system.application.service import ServiceError
from card_migration_system.application.storage import Storage
from card_migration_system.persistence.database import transaction
from card_migration_system.persistence.migrations import ModelCall
from card_migration_system.observability import failures
from card_migration_system.graph import migration as graph
from card_migration_system.workers import migration as worker
from test_modular_system import ModularFixture


KEY='a'*32


def outage(code=2013):
    return OperationalError('SQL source secret',{'password':'secret'},
        Exception(code,'credentials private'),connection_invalidated=True)


class DiagnosticTests(unittest.TestCase):
    def test_database_categories_include_locks_and_graph_sqlite(self):
        for error in (outage(),outage(2003),sqlite3.OperationalError('private'),
                      *[ValueError(code) for code in failures.LOCK_ERRORS]):
            self.assertTrue(failures.database_failure(error))

    def test_model_unknown_and_regular_business_error_are_not_database_errors(self):
        for error in (ServiceError('model_response_unknown_no_automatic_retry'),
                      ValueError('invalid_source'),RuntimeError('business')):
            self.assertFalse(failures.database_failure(error))

    def test_diagnostic_has_no_sql_messages_parameters_or_credentials(self):
        diagnostic=failures.safe_diagnostic(outage())
        self.assertEqual(diagnostic['driver_code'],2013)
        self.assertNotIn('secret',json.dumps(diagnostic))
        self.assertNotIn('private',json.dumps(diagnostic))
        self.assertNotIn('password',json.dumps(diagnostic))

    def test_local_incidents_are_immutable_distinct_and_not_quality_failures(self):
        with TemporaryDirectory() as temp:
            store=Storage(Path(temp))
            first=failures.record_interruption(store,KEY,outage())
            second=failures.record_interruption(store,KEY,outage(2003))
            self.assertNotEqual(first['relative_path'],second['relative_path'])
            content=json.loads(store.read(first['relative_path'],first['sha256']))
            self.assertEqual(content['diagnostics'][0]['driver_code'],2013)
            self.assertFalse(content['automatic_retry'])
            self.assertEqual(content['kind'],'execution_interrupted_not_quality_verdict')

    def test_incident_path_rejects_invalid_identifier(self):
        store=Mock()
        with self.assertRaisesRegex(ValueError,'invalid_incident_job_id'):
            failures.record_interruption(store,'../../other',outage())
        store.put.assert_not_called()

    def test_diagnostic_handles_cause_cycles_without_dumping_messages(self):
        primary=ServiceError('model_response_unknown_no_automatic_retry')
        secondary=outage(2003)
        primary.__cause__=secondary;secondary.__context__=primary
        primary.add_note(failures.RECORDING_FAILED)
        with TemporaryDirectory() as temp:
            store=Storage(Path(temp));artifact=failures.record_interruption(store,KEY,primary)
            data=json.loads(store.read(artifact['relative_path'],artifact['sha256']))
        self.assertEqual(len(data['diagnostics']),2)
        self.assertTrue(data['failure_recording_failed'])


class GraphFailureTests(unittest.TestCase):
    def invoke(self,error,recording_error=None):
        service=Mock()
        service.settings=Mock()
        service.guard.return_value=SimpleNamespace(status='queued',request={'runtime':{}},request_sha256='b'*64)
        service.update.side_effect=[None,recording_error] if recording_error else None
        compiled=Mock()
        compiled.get_state.return_value=SimpleNamespace(values={})
        compiled.invoke.side_effect=error
        caught=None
        with patch.object(graph,'Tracer'),patch.object(graph,'build_migration_graph',return_value=compiled), \
             patch.object(graph.SqliteSaver,'from_conn_string'):
            try:graph.execute_migration(service,KEY)
            except Exception as value:caught=value
        return service,compiled,caught

    def test_database_failure_does_not_write_blocked_or_failure_report(self):
        original=outage()
        service,compiled,caught=self.invoke(original)
        self.assertIs(caught,original)
        service.update.assert_called_once_with(KEY,status='running')
        service.put_json.assert_not_called();service.report.assert_not_called()
        compiled.invoke.assert_called_once()

    def test_lock_failure_has_the_same_no_further_writes_boundary(self):
        original=ValueError('mysql_transaction_lock_unavailable')
        service,_,caught=self.invoke(original)
        self.assertIs(caught,original);self.assertEqual(service.update.call_count,1)

    def test_error_recording_failure_preserves_original_semantic_error(self):
        original=ServiceError('model_response_unknown_no_automatic_retry')
        secondary=outage(2003)
        service,_,caught=self.invoke(original,secondary)
        self.assertIs(caught,original);self.assertIs(caught.__cause__,secondary)
        self.assertTrue(failures.recording_failed(caught))
        self.assertEqual(service.update.call_count,2)
        service.put_json.assert_not_called()

    def test_regular_business_failure_still_persists_when_database_is_healthy(self):
        service,_,caught=self.invoke(ServiceError('source_baseline_blocked'))
        self.assertIsNone(caught)
        self.assertEqual(service.update.call_count,2)
        service.put_json.assert_called_once();service.report.assert_called_once()


class WorkerFailureTests(unittest.TestCase):
    def invoke(self,error,*,recording_error=None,storage_failure=False):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        base=SimpleNamespace(settings=SimpleNamespace(runtime_dir=Path(temp.name)),engine=Mock(),storage=Storage(Path(temp.name)/'artifacts'))
        ledger=Mock()
        if recording_error:ledger.update.side_effect=recording_error
        if storage_failure:base.storage=Mock(put=Mock(side_effect=OSError('disk secret')))
        @contextmanager
        def guard(*args):yield
        with patch.object(worker,'execution_guard',guard),patch.object(worker,'next_job_id',return_value=KEY), \
             patch.object(worker,'execute_migration',side_effect=error) as execute,patch.object(worker,'report_event') as log:
            with self.assertRaises(type(error)) as caught:worker.work_once(base,service=ledger)
        return base,ledger,execute,log,caught.exception

    def test_worker_stops_on_database_error_and_only_writes_local_evidence(self):
        original=outage()
        base,ledger,execute,_,caught=self.invoke(original)
        self.assertIs(caught,original)
        ledger.update.assert_not_called();ledger.report.assert_not_called();execute.assert_called_once()
        paths=list((base.storage.root/'worker-incidents'/KEY).glob('*.json'))
        self.assertEqual(len(paths),1)
        self.assertEqual(json.loads(paths[0].read_text())['diagnostics'][0]['driver_code'],2013)

    def test_failed_graph_error_recording_is_not_attempted_again_by_worker(self):
        original=ServiceError('model_response_unknown_no_automatic_retry')
        original.__cause__=outage(2003);original.add_note(failures.RECORDING_FAILED)
        _,ledger,_,_,caught=self.invoke(original)
        self.assertIs(caught,original)
        ledger.update.assert_not_called();ledger.report.assert_not_called()

    def test_worker_error_recording_failure_preserves_primary_and_stops(self):
        original=RuntimeError('business secret')
        _,ledger,execute,_,caught=self.invoke(original,recording_error=outage(2003))
        self.assertIs(caught,original);self.assertTrue(failures.recording_failed(caught))
        ledger.update.assert_called_once();ledger.report.assert_not_called();execute.assert_called_once()

    def test_local_disk_failure_does_not_hide_database_error_or_retry_writes(self):
        original=outage()
        _,ledger,_,log,caught=self.invoke(original,storage_failure=True)
        self.assertIs(caught,original);ledger.update.assert_not_called()
        self.assertIn('migration_local_incident_write_failed',caught.__notes__)
        self.assertNotIn('secret',str(log.call_args_list))


class DurableRecoveryTests(ModularFixture,unittest.TestCase):
    def test_status_update_is_one_update_without_json_select(self):
        key=self.enqueue();self.service.update(key,state={'retained':[1,2]})
        statements=[]
        def observed(conn,cursor,sql,parameters,context,many):statements.append(sql)
        event.listen(self.base.engine,'before_cursor_execute',observed)
        try:
            with patch.object(self.base,'get',side_effect=AssertionError('must not fetch full row')):
                self.service.update(key,stage='repair')
        finally:event.remove(self.base.engine,'before_cursor_execute',observed)
        self.assertFalse(any(s.lstrip().upper().startswith('SELECT') for s in statements))
        self.assertEqual(sum(s.lstrip().upper().startswith('UPDATE MIGRATION_JOBS') for s in statements),1)
        row=self.service.job(key)
        self.assertEqual(row.state,{'retained':[1,2]});self.assertEqual(row.stage,'repair')

    def test_update_keeps_not_found_behavior(self):
        with self.assertRaises(ServiceError) as caught:self.service.update(KEY,status='running')
        self.assertEqual(caught.exception.code,'not_found');self.assertEqual(caught.exception.status,404)

    def test_post_response_db_failure_never_replays_model_or_marks_unknown_again(self):
        key=self.enqueue();original=outage()
        writes=[]
        def fail_settlement(conn,cursor,sql,parameters,context,many):
            if sql.lstrip().upper().startswith('UPDATE MIGRATION_MODEL_CALLS'):
                writes.append(sql);raise original
        event.listen(self.base.engine,'before_cursor_execute',fail_settlement)
        try:
            with self.assertRaises(OperationalError) as caught:self.service.invoke(key,0,[{'role':'user','content':'test'}])
        finally:event.remove(self.base.engine,'before_cursor_execute',fail_settlement)
        self.assertIs(caught.exception,original);self.assertEqual(len(writes),1);self.assertEqual(self.model.calls,1)
        with transaction(self.base.engine) as session:status=session.scalar(select(ModelCall.status).where(ModelCall.job_id==key))
        self.assertEqual(status,'started')
        self.assertTrue(self.service.cached(key,'calls/0/receipt.json'))
        with self.assertRaisesRegex(ServiceError,'model_response_unknown_no_automatic_retry'):
            self.service.invoke(key,0,[{'role':'user','content':'test'}])
        self.assertEqual(self.model.calls,1)

    def test_model_unknown_plus_marking_outage_keeps_unknown_error_and_no_resend(self):
        key=self.enqueue();self.model.fail=True;writes=[]
        def fail_unknown(conn,cursor,sql,parameters,context,many):
            if sql.lstrip().upper().startswith('UPDATE MIGRATION_MODEL_CALLS'):
                writes.append(sql);raise outage(2003)
        event.listen(self.base.engine,'before_cursor_execute',fail_unknown)
        try:
            with self.assertRaises(ServiceError) as caught:self.service.invoke(key,0,[{'role':'user','content':'test'}])
        finally:event.remove(self.base.engine,'before_cursor_execute',fail_unknown)
        self.assertEqual(caught.exception.code,'model_response_unknown_no_automatic_retry')
        self.assertTrue(failures.recording_failed(caught.exception));self.assertEqual(len(writes),1)
        with self.assertRaises(ServiceError):self.service.invoke(key,0,[{'role':'user','content':'test'}])
        self.assertEqual(self.model.calls,1)

    def test_checkpoint_resume_reuses_returned_call_after_state_write_failure(self):
        key=self.enqueue();original=self.service.update;failed=[]
        def fail_after_generation(job,**values):
            if not failed and 'current' in values.get('state',{}):
                failed.append(True);raise outage()
            return original(job,**values)
        with patch.object(self.service,'update',side_effect=fail_after_generation):
            with self.assertRaises(OperationalError):self.run_graph(key)
        self.assertEqual(self.model.calls,1)
        self.assertEqual(self.service.job(key).status,'running')
        receipt=self.service.cached(key,'calls/0/receipt.json')
        result=self.run_graph(key)
        self.assertEqual(result['status'],'finished');self.assertEqual(self.model.calls,1)
        self.assertEqual(self.service.cached(key,'calls/0/receipt.json'),receipt)
        self.assertTrue(list((self.base.storage.root/'worker-incidents'/key).glob('*.json')))


if __name__=='__main__':unittest.main()
