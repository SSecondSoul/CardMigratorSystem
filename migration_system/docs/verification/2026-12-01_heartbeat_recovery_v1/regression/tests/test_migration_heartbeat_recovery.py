"""Operational heartbeat recovery; no cloud calls, model calls or gate changes."""
from contextlib import contextmanager, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
from threading import Event, Thread
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'src'))
from sqlalchemy import select
from card_migration_system.application.service import ServiceError
from card_migration_system.persistence.database import engine_for
from card_migration_system.persistence.worker_health import metadata, workers, publish_presence
from card_migration_system.workers import migration, migration_health as health


class Clock:
    def __init__(self): self.value = 0
    def __call__(self): return self.value


class PresenceTests(unittest.TestCase):
    def test_publish_reuses_only_owned_row_and_stops(self):
        with tempfile.TemporaryDirectory() as root:
            engine = engine_for(Path(root) / 'health.sqlite')
            try:
                metadata.create_all(engine)
                for owner, state, stamp in [('a'*32, 'migration_worker', 1),
                                            ('b'*32, 'migration_worker', 2),
                                            ('a'*32, 'stopped', 3)]:
                    publish_presence(engine, owner, 123, 'c'*64, state=state, last_seen=stamp)
                with engine.connect() as connection:
                    rows = connection.execute(select(workers).order_by(workers.c.id)).mappings().all()
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]['state'], 'stopped')
                self.assertEqual(rows[0]['last_seen'], 3)
                self.assertEqual(rows[1]['state'], 'migration_worker')
                self.assertIsNone(rows[0]['run_id'])
            finally: engine.dispose()

    def test_presence_does_not_execute_get_lock_or_release_lock(self):
        connection = Mock()
        connection.execute.side_effect = [SimpleNamespace(rowcount=0), Mock()]
        engine = Mock()
        engine.begin.return_value.__enter__ = Mock(return_value=connection)
        engine.begin.return_value.__exit__ = Mock(return_value=False)
        publish_presence(engine, 'a'*32, 123, 'b'*64, state='migration_worker', last_seen=1)
        sql = [str(call.args[0]).upper() for call in connection.execute.call_args_list]
        self.assertEqual(len(sql), 2)
        self.assertTrue(sql[0].startswith('UPDATE WORKER_HEALTH'))
        self.assertTrue(sql[1].startswith('INSERT INTO WORKER_HEALTH'))
        self.assertFalse(any('GET_LOCK' in statement or 'RELEASE_LOCK' in statement for statement in sql))
        engine.connect.assert_not_called()


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.h = health.MigrationHeartbeat(Mock(), 'a'*64, clock=self.clock)
        self.publish = patch.object(health, 'publish_presence').start()
        self.log = patch.object(health, 'report_event').start()
        self.addCleanup(patch.stopall)

    def test_initial_presence_must_be_confirmed(self):
        self.assertFalse(self.h.can_claim())
        self.h.tick()
        self.assertTrue(self.h.can_claim())

    def test_first_failure_does_not_claim_or_immediately_die(self):
        self.publish.side_effect = OSError('private connection detail')
        self.h.tick()
        self.assertFalse(self.h.can_claim())
        self.assertFalse(self.h.failed.is_set())
        self.h.require_not_failed()

    def test_short_failure_pauses_dispatch_then_recovers(self):
        self.h.tick()
        self.publish.side_effect = OSError('private')
        self.clock.value = 5
        self.h.tick()
        self.assertFalse(self.h.can_claim())
        self.publish.side_effect = None
        self.clock.value = 10
        self.h.tick()
        self.assertTrue(self.h.can_claim())
        self.assertEqual(self.h.failures, 0)
        self.assertIsNone(self.h.last_error)

    def test_three_consecutive_failures_latch_failure(self):
        self.h.tick()
        self.publish.side_effect = OSError('private')
        for value in (5, 10, 15):
            self.clock.value = value
            self.h.tick()
        self.assertTrue(self.h.failed.is_set())
        with self.assertRaises(ServiceError) as caught:
            self.h.require_not_failed()
        self.assertEqual(caught.exception.code, 'migration_heartbeat_unavailable')
        self.assertIsInstance(caught.exception.__cause__, OSError)
        attempts = self.publish.call_count
        self.publish.side_effect = None
        self.h.tick()
        self.assertEqual(self.publish.call_count, attempts)
        self.assertFalse(self.h.can_claim())

    def test_failure_count_resets_after_confirmed_recovery(self):
        self.h.tick()
        for value in (5, 15, 25):
            self.clock.value = value
            self.publish.side_effect = OSError('private')
            self.h.tick()
            self.clock.value += 5
            self.publish.side_effect = None
            self.h.tick()
        self.assertTrue(self.h.can_claim())
        self.assertFalse(self.h.failed.is_set())

    def test_stale_presence_fences_even_without_three_failures(self):
        self.h.tick()
        self.clock.value = 25
        self.assertFalse(self.h.can_claim())
        with self.assertRaisesRegex(ServiceError, 'migration_heartbeat_unavailable'):
            self.h.require_not_failed()

    def test_initialization_cannot_wait_forever_without_first_success(self):
        self.clock.value = 25
        self.h.tick()
        self.publish.assert_not_called()
        self.assertTrue(self.h.failed.is_set())

    def test_delayed_success_does_not_revive_expired_worker(self):
        self.h.tick()
        self.clock.value = 5
        def delayed(*args, **kwargs): self.clock.value = 26
        self.publish.side_effect = delayed
        self.h.tick()
        self.assertFalse(self.h.can_claim())
        self.assertTrue(self.h.failed.is_set())

    def test_blocked_heartbeat_does_not_block_dispatch_freshness_check(self):
        self.h.tick()
        entered, release = Event(), Event()
        def pending(*args, **kwargs):
            entered.set()
            if not release.wait(2): raise AssertionError('test synchronization timeout')
        self.publish.side_effect = pending
        thread = Thread(target=self.h.tick)
        thread.start()
        try:
            self.assertTrue(entered.wait(1))
            self.clock.value = 25
            self.assertFalse(self.h.can_claim())
        finally:
            release.set()
            thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertTrue(self.h.failed.is_set())

    def test_cleanup_failure_preserves_original_job_exception(self):
        self.h.thread = Mock()
        self.publish.side_effect = OSError('cleanup private')
        original = RuntimeError('job failure')
        # __exit__ must not raise or suppress the caller's exception.
        self.assertIsNone(self.h.__exit__(type(original), original, None))
        self.h.thread.join.assert_called_once()
        self.assertTrue(self.h.stop.is_set())

    def test_stop_presence_uses_the_same_owner(self):
        self.h.thread = Mock()
        self.h.__exit__(None, None, None)
        self.assertEqual(self.publish.call_args.args[1], self.h.owner)
        self.assertEqual(self.publish.call_args.kwargs['state'], 'stopped')

    def test_stopped_worker_cannot_claim(self):
        self.h.tick()
        self.h.stop.set()
        self.assertFalse(self.h.can_claim())

    def test_invalid_policy_rejected(self):
        for options in ({'interval':0}, {'stale_after':5}, {'max_failures':0}, {'max_failures':True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                health.MigrationHeartbeat(Mock(), 'a'*64, **options)


class WorkerDispatchTests(unittest.TestCase):
    def test_persistent_loss_finishes_inflight_job_but_never_claims_next(self):
        h = Mock()
        h.can_claim.return_value = True
        h.require_not_failed.side_effect = [None, ServiceError('migration_heartbeat_unavailable')]
        context = Mock()
        context.__enter__ = Mock(return_value=h)
        context.__exit__ = Mock(return_value=False)
        completed = []
        def job(*args, **kwargs):
            completed.append('receipts_preserved')
            return {'status':'finished'}
        with patch.object(migration, 'binding', return_value={}), \
             patch.object(migration, 'MigrationHeartbeat', return_value=context), \
             patch.object(migration, 'work_once', side_effect=job) as work:
            with self.assertRaisesRegex(ServiceError, 'migration_heartbeat_unavailable'):
                migration.run_migration_worker(SimpleNamespace(engine=Mock(), settings=Mock()), interval=0)
        self.assertEqual(completed, ['receipts_preserved'])
        work.assert_called_once()
        self.assertIs(work.call_args.kwargs['claim_guard'], h.can_claim)

    def test_unconfirmed_startup_never_runs_work_once(self):
        stop = Event()
        h = Mock()
        def unavailable(): stop.set(); return False
        h.can_claim.side_effect = unavailable
        context = Mock()
        context.__enter__ = Mock(return_value=h)
        context.__exit__ = Mock(return_value=False)
        with patch.object(migration, 'binding', return_value={}), \
             patch.object(migration, 'MigrationHeartbeat', return_value=context), \
             patch.object(migration, 'work_once') as work:
            result = migration.run_migration_worker(SimpleNamespace(engine=Mock(),settings=Mock()), stop_event=stop)
        work.assert_not_called()
        self.assertEqual(result['status'], 'stopped')

    def test_claim_guard_rechecked_after_database_wait(self):
        guard = Mock(side_effect=[True, False])
        session = Mock()
        session.scalar.return_value = SimpleNamespace(id='a'*32)
        @contextmanager
        def transaction(*args): yield session
        @contextmanager
        def execution_guard(*args): yield
        with patch.object(migration, 'transaction', transaction), \
             patch.object(migration, 'execution_guard', execution_guard), \
             patch.object(migration, 'execute_migration') as execute:
            result = migration.work_once(SimpleNamespace(settings=SimpleNamespace(runtime_dir=Path('.')),engine=Mock()),
                                         claim_guard=guard)
        self.assertEqual(result['status'], 'waiting_for_heartbeat')
        execute.assert_not_called()
        self.assertEqual(guard.call_count, 2)

    def test_no_database_claim_when_guard_already_unhealthy(self):
        @contextmanager
        def execution_guard(*args): yield
        with patch.object(migration, 'execution_guard', execution_guard), \
             patch.object(migration, 'transaction') as transaction:
            result = migration.work_once(SimpleNamespace(settings=SimpleNamespace(runtime_dir=Path('.'))),
                                         claim_guard=lambda:False)
        self.assertEqual(result['status'], 'waiting_for_heartbeat')
        transaction.assert_not_called()


class DiagnosticTests(unittest.TestCase):
    def test_error_fields_never_contain_raw_messages(self):
        error = RuntimeError('password=secret SQL parameters source')
        error.orig = Exception(1045, 'password=secret')
        fields = health.safe_failure(error)
        self.assertEqual(fields, {'error_type':'RuntimeError','driver_code':1045})
        with StringIO() as output, redirect_stderr(output):
            health.report_event('test', **fields)
            data = output.getvalue()
        self.assertNotIn('secret', data)
        self.assertEqual(json.loads(data)['driver_code'], 1045)

    def test_broken_logging_does_not_throw(self):
        with patch.object(health, 'print', side_effect=OSError('broken stdout'), create=True):
            health.report_event('test')


if __name__ == '__main__': unittest.main()
