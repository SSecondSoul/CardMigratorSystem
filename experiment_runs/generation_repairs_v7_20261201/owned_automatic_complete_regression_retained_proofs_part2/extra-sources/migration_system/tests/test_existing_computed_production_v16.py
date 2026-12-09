"""Engine dispatch, fresh validator evidence and candidate protection, not a prototype API only."""
import json
import unittest
from unittest.mock import patch
import test_computed_helper_calls_staging_v16 as controls
from test_modular_system import PROJECT
from test_semantic_comparison_v1 import inspect
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal
from hashlib import sha256


class ExistingComputedProductionControls(controls.ComputedHelperStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(controls,'STAGE',PROJECT/'engine/migration_pipeline/utils/source_existing_computed_semantics.cjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class ExistingComputedDispatchTests(unittest.TestCase):
    def test_actual_engine_repair_and_readonly_inspection_emit_owner_bound_proof(self):
        r=inspect(controls.SOURCE,controls.TARGET,True)
        self.assertIn('restored_source_existing_readonly_computed_helpers_v16',r['changes'])
        checked=inspect(controls.SOURCE,r['code'])
        proofs=[p for p in checked['computed_collection_contracts']
                if p['contract']=='source_owned_existing_readonly_getter_v16']
        self.assertEqual(len(proofs),1)
        self.assertTrue(proofs[0]['landed'])
        self.assertEqual(proofs[0]['component_path'],'@parent.plot-card')
        bad=r['code'].replace('return 100 - value / this.data.get("max") * 100;',
                             'return 100 - value / this.data.get("max") * 101;')
        self.assertNotEqual(bad,r['code'])
        finding=inspect(controls.SOURCE,bad)
        self.assertIn('source_existing_readonly_computed_repair_drift',[p['code'] for p in finding['findings']])

    def test_real_rule_dispatch_and_validator_contract_are_not_skipped(self):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(controls.SOURCE.encode(),'PlotHost.vue',
            sha256(controls.SOURCE.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=controls.SOURCE,code=controls.TARGET,ssm=ssm)
        self.assertIn('invalid_san_computed_instance_method_call',{p['code'] for p in before['validation_errors']})
        normalized=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),
            controls.SOURCE,controls.TARGET,ssm,{'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('restored_source_existing_readonly_computed_helpers_v16',str(normalized['changes']))
        checked=legacy_stage(settings.repository_root,'validate',source=controls.SOURCE,code=normalized['code'],ssm=ssm)
        self.assertNotIn('invalid_san_computed_instance_method_call',{p['code'] for p in checked['validation_errors']})
        proof=next(p for p in checked['source_method_contracts'] if p.get('contract')=='source_owned_existing_readonly_getter_v16')
        self.assertTrue(proof['landed'])
        self.assertEqual(proof['family'],'source_readonly_computed')
        self.assertEqual(normalized['model_calls'],0)


if __name__=='__main__':unittest.main()
