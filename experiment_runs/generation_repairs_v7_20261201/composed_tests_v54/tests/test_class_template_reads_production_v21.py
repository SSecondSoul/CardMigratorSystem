"""Source class read repair through the production engine, not a validator waiver."""
import json
import subprocess
import unittest
from hashlib import sha256
from unittest.mock import patch
import test_class_template_reads_staging_v21 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal


def production_propose(source,code,repair=True):
    result=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/class_binding_semantics.cjs')],
        input=json.dumps(dict(vue=source,code=code,repair=repair)),text=True,encoding='utf-8',
        capture_output=True,check=True,timeout=40)
    return json.loads(result.stdout)


class ClassReadProductionControls(controls.ClassTemplateReadStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.proposal=patch.object(controls,'propose',production_propose)
        cls.proposal.start()

    @classmethod
    def tearDownClass(cls):cls.proposal.stop()


class ClassReadProductionDispatch(unittest.TestCase):
    def test_unapplied_projection_is_reported_not_certified_in_readonly_mode(self):
        checked=production_propose(controls.SOURCE,controls.TARGET,False)
        self.assertEqual(checked['code'],controls.TARGET)
        self.assertEqual(checked['changes'],[])
        self.assertIn('source_class_binding_not_landed',{p['code'] for p in checked['findings']})

    def test_real_normalizer_corrects_class_code_and_fresh_checks_remove_both_diagnostics(self):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(controls.SOURCE.encode(),'Theme.vue',
            sha256(controls.SOURCE.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=controls.SOURCE,code=controls.TARGET,ssm=ssm)
        self.assertIn('invalid_san_template_data_store_access',{p['code'] for p in before['validation_errors']})
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),
            controls.SOURCE,controls.TARGET,ssm,{'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('source_matched_class_data_store_reads_v21',str(result['changes']))
        after=legacy_stage(settings.repository_root,'validate',source=controls.SOURCE,code=result['code'],ssm=ssm)
        codes={p['code'] for p in after['validation_errors']}
        self.assertNotIn('invalid_san_template_data_store_access',codes)
        self.assertNotIn('source_class_binding_not_landed',codes)
        self.assertEqual(result['model_calls'],0)


if __name__=='__main__':unittest.main()
