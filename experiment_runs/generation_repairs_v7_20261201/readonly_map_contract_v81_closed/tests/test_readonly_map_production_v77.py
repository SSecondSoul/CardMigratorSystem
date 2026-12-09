"""Map omission repair through the real validator, normalization and owner proofs."""
from hashlib import sha256
import unittest
from unittest.mock import patch
import test_readonly_map_omission_v76 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal
from card_migration_system.stages.evaluation import candidate_decision
from test_existing_computed_proof_gate_v16 import assessment,improved
from copy import deepcopy


class ProductionMapControls(controls.ReadonlyMapOmissionTests):
    @classmethod
    def setUpClass(cls):
        cls.stage=patch.object(controls,'STAGE',PROJECT/'engine/migration_pipeline/utils/source_existing_computed_semantics.cjs')
        cls.stage.start()

    @classmethod
    def tearDownClass(cls):cls.stage.stop()


class MapDispatchTests(unittest.TestCase):
    def test_map_proof_is_distinct_and_retains_exact_public_helper_binding(self):
        previous=assessment()
        row=previous['source_method_contracts'][0]
        row['contract']='source_owned_map_projection_getter_v81'
        row['target_helper_bindings_sha256']='b'*64
        candidate=improved(previous)
        self.assertTrue(candidate_decision(previous,candidate)['accepted'])
        for field,value in [('contract','source_owned_existing_readonly_getter_v16'),
                            ('target_helper_bindings_sha256','c'*64),('component_path','@parent.other')]:
            changed=deepcopy(candidate);changed['source_method_contracts'][0][field]=value
            self.assertEqual(candidate_decision(previous,changed)['reason'],'source_map_projection_proof_lost')
        # The new contract must not satisfy a previously landed v16 witness.
        old=assessment();new=improved(old)
        new['source_method_contracts'][0].update(contract='source_owned_map_projection_getter_v81',target_helper_bindings_sha256='b'*64)
        self.assertEqual(candidate_decision(old,new)['reason'],'source_readonly_computed_proof_lost')

    def test_detect_repair_recheck_without_model_and_without_a_helper_call_error(self):
        source,target=controls.SOURCE,controls.TARGET
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'AreaPlot.vue',sha256(source.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=source,code=target,ssm=ssm)
        codes={row['code'] for row in before['validation_errors']}
        self.assertIn('source_existing_readonly_map_projection_not_landed',codes)
        self.assertNotIn('invalid_san_computed_instance_method_call',codes)
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),
            source,target,ssm,{'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertNotEqual(result['code'],target)
        self.assertEqual(result['model_calls'],0)
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        self.assertNotIn('source_existing_readonly_map_projection_not_landed',{r['code'] for r in checked['validation_errors']})
        proof=next(p for p in checked['source_method_contracts'] if p.get('contract')=='source_owned_map_projection_getter_v81')
        self.assertTrue(proof['landed'])
        self.assertFalse(proof['public_methods_changed'])


if __name__=='__main__':unittest.main()
