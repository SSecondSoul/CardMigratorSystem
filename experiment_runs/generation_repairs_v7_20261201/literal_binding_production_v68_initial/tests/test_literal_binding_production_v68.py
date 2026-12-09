"""The standalone production validator and real normalization entry agree."""
import json
import subprocess
import unittest
from hashlib import sha256
from unittest.mock import patch
import test_literal_prop_style_v66 as bindings
import test_literal_binding_composition_v68 as composition
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal

HELPER=PROJECT/'engine/migration_pipeline/utils/source_literal_binding_semantics.cjs'


def production_plan(source,code):
    program='''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8'));const api=require(p.helper);process.stdout.write(JSON.stringify(api.literalBindingPlan(p.source,p.code)));'''
    proc=subprocess.run(['node','-e',program],input=json.dumps({'helper':str(HELPER),'source':source,'code':code}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


class ProductionLiteralBindingControls(bindings.LiteralPropStyleTests):
    PRODUCTION_ADMISSION=True
    @classmethod
    def setUpClass(cls):
        cls.redirect=patch.object(bindings,'propose',production_plan);cls.redirect.start()
    @classmethod
    def tearDownClass(cls):cls.redirect.stop()


class ProductionLiteralCompositionControls(composition.LiteralBindingCompositionTests):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.redirect=patch.object(composition,'STAGE',HELPER);cls.redirect.start()
    @classmethod
    def tearDownClass(cls):cls.redirect.stop()


class ProductionLiteralBindingDispatchTests(unittest.TestCase):
    def test_validator_and_normalizer_share_readonly_and_repair_rules(self):
        source,target=bindings.SOURCE,bindings.TARGET
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'Metrics.vue',sha256(source.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=source,code=target,ssm=ssm)
        codes={e['code'] for e in before['validation_errors']}
        self.assertIn('source_literal_component_prop_type_not_landed',codes)
        self.assertIn('source_color_style_binding_not_landed',codes)
        normalized=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,target,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertEqual(normalized['model_calls'],0)
        self.assertIn('source_owned_literal_prop_and_color_binding_v68',str(normalized['changes']))
        after=legacy_stage(settings.repository_root,'validate',source=source,code=normalized['code'],ssm=ssm)
        self.assertFalse(any(e['code'].startswith(('source_literal_component_prop','source_color_style','source_untyped_component_prop')) for e in after['validation_errors']))
        self.assertTrue(any(p.get('family')=='source_literal_component_prop' for p in after['source_method_contracts']))

    def test_production_helper_has_no_external_experiment_import(self):
        code=HELPER.read_text(encoding='utf8')
        self.assertNotIn('../experiment_runs',code)
        self.assertNotIn('./v66_',code)
        self.assertNotIn('./v68_',code)
        self.assertIn('../../package.json',code)


if __name__=='__main__':unittest.main()
