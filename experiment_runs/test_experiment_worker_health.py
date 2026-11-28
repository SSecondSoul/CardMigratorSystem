"""Heartbeat observation must not acquire the business write/quota lock."""
from types import SimpleNamespace
from unittest.mock import patch
import json,tempfile
from pathlib import Path
import unittest
from sqlalchemy import create_engine,event
import run_experiment as runner
from card_migration_system.persistence.worker_health import metadata,workers


class WorkerHealthObservationTests(unittest.TestCase):
    def setUp(self):
        self.engine=create_engine('sqlite:///:memory:');metadata.create_all(self.engine)
        self.base=SimpleNamespace(engine=self.engine);self.statements=[]
        with self.engine.begin() as connection:
            connection.execute(workers.insert(),[
                {'id':'a','pid':1,'state':'migration_worker','last_seen':99.,'binding_sha256':'current'},
                {'id':'b','pid':2,'state':'migration_worker','last_seen':50.,'binding_sha256':'expired'},
                {'id':'c','pid':3,'state':'development_worker','last_seen':99.,'binding_sha256':'fixture'},
                {'id':'d','pid':4,'state':'migration_worker','last_seen':65.,'binding_sha256':'boundary'},
            ])
        event.listen(self.engine,'before_cursor_execute',self.observe)

    def observe(self,connection,cursor,statement,parameters,context,many):
        self.statements.append(statement)

    def tearDown(self):self.engine.dispose()

    def test_only_recent_matching_real_worker_is_accepted(self):
        with patch.object(runner.time,'time',return_value=100):
            self.assertTrue(runner.worker_available(self.base,'current'))
            for name in ('expired','fixture','boundary','other'):
                self.assertFalse(runner.worker_available(self.base,name))

    def test_observation_uses_only_select_without_business_transaction(self):
        with patch('card_migration_system.persistence.database.transaction',side_effect=AssertionError('business lock used')):
            with patch.object(runner.time,'time',return_value=100):
                self.assertTrue(runner.worker_available(self.base,'current'))
        self.assertEqual(len(self.statements),1)
        self.assertTrue(self.statements[0].lstrip().upper().startswith('SELECT'))
        self.assertNotIn('GET_LOCK',self.statements[0].upper())
        self.assertNotIn('FOR UPDATE',self.statements[0].upper())


class RunnerFreezeTests(unittest.TestCase):
    def assert_protocol(self,extra):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'protocol.json').write_text(json.dumps({'binding':{'system':'fixed'},'runtime_profile':{'model':'fixed'},**extra}),encoding='utf-8')
            (folder/'samples.json').write_text('[]',encoding='utf-8')
            with patch.object(runner,'imports',return_value=(None,None,None,lambda _: {'system':'fixed'},lambda _: {'model':'fixed'},lambda _: 'expected')):
                return runner.assert_frozen(folder,object())

    def test_matching_runner_identity_is_accepted(self):
        self.assertEqual(self.assert_protocol({'runner_sha256':runner.file_hash(Path(runner.__file__))}),'expected')

    def test_changed_runner_stops_without_submission(self):
        with self.assertRaisesRegex(ValueError,'experiment_runner_changed_stop_batch_create_new_version'):
            self.assert_protocol({'runner_sha256':'0'*64})

    def test_legacy_protocol_without_new_field_is_not_rewritten(self):
        self.assertEqual(self.assert_protocol({}),'expected')


if __name__=='__main__':unittest.main()
