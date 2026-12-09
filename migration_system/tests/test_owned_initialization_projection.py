"""An owner queue must not exempt a changed first-prop initializer."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual
import test_source_owner_artifact as helpers
from unittest.mock import patch

PACKAGE=PROJECT/'engine/migration_pipeline/utils/owners'
STAGE=PROJECT.parent/'experiment_runs/source_owner_initialization_projection.cjs'


def project(source,code):
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(dict(source=source,code=code)).encode(),
        capture_output=True,cwd=PROJECT,timeout=90)
    return json.loads(proc.stdout)


def analyze(source,code):
    proc=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/source_child_initialization_semantics.cjs')],
        input=json.dumps(dict(vue=source,code=code,repair=False)).encode(),capture_output=True,cwd=PROJECT,timeout=30)
    return json.loads(proc.stdout)


class OwnedInitializationProjectionTests(unittest.TestCase):
    def test_actual_pure_factory_and_first_prop_order_are_checked_by_the_existing_analyzer(self):
        source,target=actual('TaskManager')
        with patch.object(helpers,'STAGE',PACKAGE/'artifact.cjs'):
            candidate=helpers.run(source,target,True)
        self.assertTrue(candidate['landed'],candidate.get('reason'))
        plan=project(source,candidate['code'])
        self.assertTrue(plan['eligible'],plan.get('reason'))
        self.assertEqual(plan['code'],candidate['code'])
        self.assertFalse(plan['watch_runtime_equivalence_claim'])
        checked=analyze(source,plan['projection'])
        self.assertNotIn('error',checked)
        proof=next(p for p in checked['proofs'] if p['registered_tag']=='task-form')
        self.assertTrue(proof['factory_landed'])
        self.assertTrue(proof['watch_landed'])  # analysis representation only, not the runtime proof

    def test_unknown_marker_is_never_filled_with_synthetic_callbacks(self):
        source,target=actual('TaskManager')
        result=project(source,target.replace('<script>','<script>/*__sourceOwners_fake*/'))
        self.assertFalse(result['eligible'])

    def test_a_bound_runtime_does_not_exempt_the_wrong_first_prop_value(self):
        source,target=actual('TaskManager')
        wrong=target.replace('this.createFormData(this.data.get("task"))','this.createFormData(null)',1)
        self.assertNotEqual(wrong,target)
        with patch.object(helpers,'STAGE',PACKAGE/'artifact.cjs'):
            candidate=helpers.run(source,wrong,True)
        self.assertTrue(candidate['landed'],candidate.get('reason'))
        plan=project(source,candidate['code'])
        self.assertTrue(plan['eligible'],plan.get('reason'))
        checked=analyze(source,plan['projection'])
        self.assertIn('source_child_factory_not_landed',[finding['code'] for finding in checked['findings']])


if __name__=='__main__':
    unittest.main()
