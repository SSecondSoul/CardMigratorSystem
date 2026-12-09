"""Finite class whitespace repair through the deployed normalizer and checker."""
from hashlib import sha256
from unittest.mock import patch
import unittest
import test_finite_class_whitespace_staging_v33 as controls
from test_class_template_reads_production_v21 import production_propose
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal


class FiniteClassWhitespaceProductionControls(controls.FiniteClassWhitespaceStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.proposal=patch.object(controls,'propose',production_propose)
        cls.proposal.start()

    @classmethod
    def tearDownClass(cls):cls.proposal.stop()


class FiniteClassWhitespaceDispatch(unittest.TestCase):
    def test_pending_class_is_physically_repaired_then_freshly_validated(self):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(controls.SOURCE.encode(),'Flags.vue',
            sha256(controls.SOURCE.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=controls.SOURCE,code=controls.TARGET,ssm=ssm)
        self.assertIn('source_class_binding_not_landed',{e['code'] for e in before['validation_errors']})
        normalized=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),
            controls.SOURCE,controls.TARGET,ssm,{'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('source_ordered_class_string_normalization_v33',str(normalized['changes']))
        self.assertNotEqual(normalized['code'],controls.TARGET)
        self.assertEqual(normalized['code'].split('<script>')[1],controls.TARGET.split('<script>')[1])
        after=legacy_stage(settings.repository_root,'validate',source=controls.SOURCE,code=normalized['code'],ssm=ssm)
        self.assertNotIn('source_class_binding_not_landed',{e['code'] for e in after['validation_errors']})
        self.assertEqual(normalized['model_calls'],0)

    def test_changed_owner_scope_and_merged_tokens_do_not_get_a_whitespace_waiver(self):
        for source,target in (
            (controls.SOURCE.replace('<div class="base"','<div v-if="on" class="base"'),controls.TARGET),
            (controls.SOURCE,controls.TARGET.replace("base {{on?", "base{{on?")),
        ):
            result=production_propose(source,target)
            self.assertNotIn('source_ordered_class_string_normalization_v33',result['changes'])


if __name__=='__main__':unittest.main()
