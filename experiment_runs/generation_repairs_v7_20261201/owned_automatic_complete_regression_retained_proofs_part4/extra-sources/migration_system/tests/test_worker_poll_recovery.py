"""Read-only polling recovery and original-error retention; no cloud/model calls."""
from contextlib import contextmanager
from pathlib import Path
import sys
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/'src'))
from sqlalchemy.exc import OperationalError
from card_migration_system.persistence import database
from card_migration_system.workers import migration
from card_migration_system.application.service import ServiceError


def disconnected(code=2013,invalidated=True):
    return OperationalError('SELECT private',{},Exception(code,'private credentials'),
                            connection_invalidated=invalidated)


def connection_engine():
    connection=Mock()
    connection.invalidated=False
    connection.__enter__=Mock(return_value=connection)
    connection.__exit__=Mock(return_value=False)
    engine=SimpleNamespace(dialect=SimpleNamespace(name='mysql'),
        _cardmig_mysql_lock='test-lock',connect=Mock(return_value=connection))
    return connection,engine


class CleanupTests(unittest.TestCase):
    def exercise(self,primary=None,release=0,invalidated=False,commit_error=None):
        connection,engine=connection_engine()
        connection.execute.side_effect=[Mock(scalar=lambda:1),Mock(scalar=lambda:release)]
        @contextmanager
        def session(*args,**kwargs):
            @contextmanager
            def begin():
                yield
                if commit_error:raise commit_error
            yield SimpleNamespace(begin=begin)
        caught=None
        try:
            with patch.object(database,'Session',session):
                with database.transaction(engine):
                    connection.invalidated=invalidated
                    if primary:raise primary
        except BaseException as error:caught=error
        return connection,engine,caught

    def test_2013_not_masked_by_release_failure(self):
        original=disconnected()
        connection,engine,error=self.exercise(original)
        self.assertIs(error,original)
        self.assertEqual(error.orig.args[0],2013)
        self.assertIn('mysql_transaction_lock_cleanup_failed',error.__notes__)
        self.assertEqual(connection.execute.call_count,2)
        engine.connect.assert_called_once()
        connection.invalidate.assert_called_once()

    def test_invalidated_connection_never_reconnects_to_release_old_lock(self):
        original=disconnected()
        connection,engine,error=self.exercise(original,invalidated=True)
        self.assertIs(error,original)
        self.assertEqual(connection.execute.call_count,1)
        connection.rollback.assert_not_called()
        engine.connect.assert_called_once()

    def test_commit_failure_not_masked_or_replayed(self):
        original=disconnected()
        connection,engine,error=self.exercise(commit_error=original)
        self.assertIs(error,original)
        self.assertEqual(connection.execute.call_count,2)
        engine.connect.assert_called_once()

    def test_successful_write_with_failed_release_still_fails(self):
        connection,engine,error=self.exercise()
        self.assertIsInstance(error,ValueError)
        self.assertEqual(str(error),'mysql_transaction_lock_release_failed')
        connection.invalidate.assert_called_once()

    def test_original_keyboard_interrupt_is_preserved(self):
        original=KeyboardInterrupt()
        _,_,error=self.exercise(original)
        self.assertIs(error,original)

    def test_release_query_failure_preserves_primary(self):
        connection,engine=connection_engine()
        original=disconnected()
        connection.execute.side_effect=[Mock(scalar=lambda:1),RuntimeError('cleanup private')]
        @contextmanager
        def session(*args,**kwargs):
            @contextmanager
            def begin():yield
            yield SimpleNamespace(begin=begin)
        with patch.object(database,'Session',session),self.assertRaises(OperationalError) as caught:
            with database.transaction(engine):raise original
        self.assertIs(caught.exception,original)

    def test_acquisition_failure_discards_unknown_lock_outcome_no_body(self):
        connection,engine=connection_engine()
        original=disconnected()
        connection.execute.side_effect=original
        with patch.object(database,'Session') as session,self.assertRaises(OperationalError) as caught:
            with database.transaction(engine):self.fail('must not enter body')
        self.assertIs(caught.exception,original)
        session.assert_not_called()
        connection.invalidate.assert_called_once()
        self.assertEqual(connection.execute.call_count,1)

    def test_acquisition_commit_failure_discards_session(self):
        connection,engine=connection_engine()
        connection.execute.return_value.scalar.return_value=1
        original=disconnected()
        connection.commit.side_effect=original
        with patch.object(database,'Session') as session,self.assertRaises(OperationalError) as caught:
            with database.transaction(engine):self.fail('must not enter body')
        self.assertIs(caught.exception,original)
        session.assert_not_called()
        connection.invalidate.assert_called_once()
        self.assertEqual(connection.execute.call_count,1)


class PollTests(unittest.TestCase):
    def test_projection_only_id_no_business_lock_or_large_state(self):
        connection,engine=connection_engine()
        connection.scalar.return_value='a'*32
        self.assertEqual(migration.next_job_id(engine),'a'*32)
        statement=connection.scalar.call_args.args[0]
        self.assertEqual([c.name for c in statement.selected_columns],['id'])
        sql=str(statement)
        self.assertNotIn('GET_LOCK',sql)
        self.assertNotIn('state',sql)
        self.assertNotIn('request',sql)
        connection.execute.assert_not_called()

    def test_no_row_is_idle_not_an_error(self):
        connection,engine=connection_engine()
        connection.scalar.return_value=None
        self.assertIsNone(migration.next_job_id(engine))

    def test_driver_disconnect_codes_are_read_only_recoverable(self):
        for code in (2006,2013,2055):
            with self.subTest(code=code):
                connection,engine=connection_engine()
                original=disconnected(code,invalidated=False)
                connection.scalar.side_effect=original
                with self.assertRaises(migration.JobPollDisconnected) as caught:
                    migration.next_job_id(engine)
                self.assertIs(caught.exception.__cause__,original)
                connection.invalidate.assert_called_once()
                engine.connect.assert_called_once()

    def test_auth_syntax_deadlock_and_non_driver_errors_are_not_retried(self):
        for original in (disconnected(1045,False),disconnected(1064,False),
                         disconnected(1213,False),ValueError('schema_mismatch')):
            connection,engine=connection_engine()
            connection.scalar.side_effect=original
            with self.assertRaises(type(original)) as caught:migration.next_job_id(engine)
            self.assertIs(caught.exception,original)
            connection.invalidate.assert_not_called()

    def test_connect_failure_can_be_classified_without_running_any_query(self):
        connection,engine=connection_engine()
        original=disconnected(2006,False)
        engine.connect.side_effect=original
        with self.assertRaises(migration.JobPollDisconnected):migration.next_job_id(engine)
        connection.scalar.assert_not_called()

    def test_lost_heartbeat_after_read_does_not_dispatch_job(self):
        @contextmanager
        def guard(*args):yield
        base=SimpleNamespace(settings=SimpleNamespace(runtime_dir=Path('.')),engine=Mock())
        with patch.object(migration,'execution_guard',guard), \
             patch.object(migration,'next_job_id',return_value='a'*32), \
             patch.object(migration,'execute_migration') as execute:
            result=migration.work_once(base,claim_guard=Mock(side_effect=[True,False]))
        self.assertEqual(result['status'],'waiting_for_heartbeat')
        execute.assert_not_called()


class LoopTests(unittest.TestCase):
    def run_loop(self,outcomes,*,once=False,health_error=None,stop=None):
        h=Mock()
        h.can_claim.return_value=True
        if health_error:h.require_not_failed.side_effect=health_error
        context=Mock()
        context.__enter__=Mock(return_value=h)
        context.__exit__=Mock(return_value=False)
        stop=stop or Mock(is_set=Mock(return_value=False))
        work=Mock(side_effect=outcomes)
        with patch.object(migration,'MigrationHeartbeat',return_value=context), \
             patch.object(migration,'binding',return_value={}), \
             patch.object(migration,'work_once',work), \
             patch.object(migration,'report_event') as log:
            try:result=migration.run_migration_worker(SimpleNamespace(settings=Mock(),engine=Mock()),once=once,stop_event=stop,interval=0)
            except Exception as error:result=error
        return result,work,log,stop

    def error(self):
        error=migration.JobPollDisconnected()
        error.__cause__=disconnected()
        return error

    def test_three_failures_stop_bounded_not_endless_restart(self):
        errors=[self.error() for _ in range(3)]
        result,work,log,stop=self.run_loop(errors)
        self.assertIs(result,errors[-1])
        self.assertEqual(work.call_count,3)
        self.assertEqual(stop.wait.call_count,2)
        self.assertTrue(log.call_args.kwargs['fatal'])
        self.assertNotIn('private',str(log.call_args_list))

    def test_short_disconnect_recovers_fresh_read_then_dispatches_once(self):
        stop=Mock()
        stop.is_set.side_effect=[False,False,True]
        result,work,log,_=self.run_loop([self.error(),{'status':'finished'}],stop=stop)
        self.assertEqual(result,{'status':'stopped'})
        self.assertEqual(work.call_count,2)
        self.assertEqual([c.args[0] for c in log.call_args_list],
                         ['migration_job_poll_failed','migration_job_poll_recovered'])

    def test_once_does_not_hide_failure_or_retry(self):
        original=self.error()
        result,work,_,stop=self.run_loop([original],once=True)
        self.assertIs(result,original)
        work.assert_called_once()
        stop.wait.assert_not_called()

    def test_non_poll_error_never_retried(self):
        original=disconnected()
        result,work,_,_=self.run_loop([original])
        self.assertIs(result,original)
        work.assert_called_once()

    def test_heartbeat_failure_fences_retry(self):
        failure=ServiceError('migration_heartbeat_unavailable')
        result,work,_,_=self.run_loop([self.error()],health_error=[None,failure])
        self.assertIs(result,failure)
        work.assert_called_once()

    def test_success_resets_consecutive_failure_budget(self):
        stop=Mock()
        stop.is_set.side_effect=[False]*5+[True]
        result,work,_,_=self.run_loop([self.error(),self.error(),{'status':'idle'},
                                      self.error(),{'status':'finished'}],stop=stop)
        self.assertEqual(result,{'status':'stopped'})
        self.assertEqual(work.call_count,5)

    def test_business_or_model_failure_not_reexecuted(self):
        @contextmanager
        def guard(*args):yield
        base=SimpleNamespace(settings=SimpleNamespace(runtime_dir=Path('.')),engine=Mock())
        ledger=Mock()
        ledger.report.return_value={'status':'blocked'}
        with patch.object(migration,'execution_guard',guard), \
             patch.object(migration,'next_job_id',return_value='a'*32), \
             patch.object(migration,'execute_migration',side_effect=ServiceError('model_response_unknown_no_automatic_retry')) as execute:
            result=migration.work_once(base,service=ledger)
        self.assertEqual(result,{'status':'blocked'})
        execute.assert_called_once()
        ledger.update.assert_called_once()


if __name__=='__main__':unittest.main()
