"""Alternate owner contracts require complete initialization and cleanup proof."""
import json
import subprocess
import re
import unittest
from unittest.mock import patch
from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual
import test_source_owner_artifact as artifacts

PACKAGE=PROJECT/'engine/migration_pipeline/utils/owners'
STAGE=PROJECT.parent/'experiment_runs/source_owner_validation_plan.cjs'


def analyze(source,code):
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(dict(source=source,code=code)).encode(),
        capture_output=True,cwd=PROJECT,timeout=120)
    if proc.returncode:
        raise AssertionError(proc.stderr.decode('utf8','replace')[:600])
    return json.loads(proc.stdout)


class OwnedValidationPlanTests(unittest.TestCase):
    def test_actual_watch_factory_and_transaction_contracts_are_source_bound(self):
        for name in ('TaskManager','MonitoringDashboard'):
            with self.subTest(sample=name):
                source,target=actual(name)
                with patch.object(artifacts,'STAGE',PACKAGE/'artifact.cjs'):
                    owned=artifacts.run(source,target,True)
                self.assertTrue(owned['landed'],owned.get('reason'))
                plan=analyze(source,owned['code'])
                self.assertTrue(plan['eligible'],plan.get('reason'))
                self.assertFalse(plan['production_admission'])
                self.assertTrue(plan['watch_contracts'])
                self.assertEqual(plan['initialization_findings'],[])
                if name=='TaskManager':
                    self.assertTrue(any(row['name']=='moveTask' for row in plan['transaction_contracts']))
                    self.assertTrue(any(row['registered_tag']=='task-form' for row in plan['initialization_contracts']))

    def test_changed_runtime_does_not_keep_alternate_contracts(self):
        source,target=actual('TaskManager')
        with patch.object(artifacts,'STAGE',PACKAGE/'artifact.cjs'):
            owned=artifacts.run(source,target,True)
        altered=owned['code'].replace('count>100','count>101')
        result=analyze(source,altered)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['watch_contracts'],[])
        self.assertEqual(result['transaction_contracts'],[])

    def test_wrong_or_missing_prop_snapshot_is_not_excused_by_the_watch_runtime(self):
        source,target=actual('MonitoringDashboard')
        for replacement in ['{}','JSON.parse(JSON.stringify(this.data.get("settings")))']:
            with self.subTest(replacement=replacement):
                match=re.search(r'''\{\s*\.\.\.\s*this\.data\.get\((["'])settings\1\)\s*\}''',target)
                self.assertIsNotNone(match,'expected a native prop-spread initialization in the frozen input')
                original=match.group()
                wrong=target.replace(original,replacement,1)
                self.assertTrue(wrong!=target,'the first prop snapshot must actually change')
                with patch.object(artifacts,'STAGE',PACKAGE/'artifact.cjs'):
                    owned=artifacts.run(source,wrong,True)
                self.assertTrue(owned['landed'],owned.get('reason'))
                plan=analyze(source,owned['code'])
                self.assertFalse(plan['eligible'])
                self.assertEqual(plan['watch_contracts'],[])


if __name__=='__main__':
    unittest.main()
