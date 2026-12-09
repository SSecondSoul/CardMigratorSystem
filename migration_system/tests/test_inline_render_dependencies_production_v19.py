"""Registered-child render dependency repair through real production dispatch."""
import json
import subprocess
import unittest
from hashlib import sha256
from unittest.mock import patch
import test_inline_render_dependencies_staging_v19 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal


def production_propose(source,code,repair=True):
    result=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/source_render_dependency_semantics.cjs')],
        input=json.dumps(dict(vue=source,code=code,repair=repair)),text=True,encoding='utf-8',
        capture_output=True,check=True,timeout=40)
    return json.loads(result.stdout)


class ProductionInlineRenderControls(controls.InlineRenderDependencyStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.proposal=patch.object(controls,'propose',production_propose)
        cls.proposal.start()

    @classmethod
    def tearDownClass(cls):cls.proposal.stop()


class InlineRenderDispatchTests(unittest.TestCase):
    def test_child_findings_keep_the_existing_validation_issue_schema(self):
        checked=production_propose(controls.SOURCE,controls.TARGET,False)
        self.assertTrue(checked['findings'])
        for finding in checked['findings']:
            self.assertEqual(set(finding),{'code','location','message'})
            self.assertTrue(finding['location'].startswith('@parent.plot-card:'))

    def test_real_normalizer_and_validator_use_explicit_child_dependencies(self):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(controls.SOURCE.encode(),'ChartHost.vue',
            sha256(controls.SOURCE.encode()).hexdigest())['ssm']
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),
            controls.SOURCE,controls.TARGET,ssm,{'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('explicit_source_readonly_render_dependency_graph',str(result['changes']))
        self.assertIn('__sourceDependency_getX(idx,data)',result['code'])
        checked=legacy_stage(settings.repository_root,'validate',source=controls.SOURCE,code=result['code'],ssm=ssm)
        self.assertNotIn('hidden_template_reactive_dependency',{p['code'] for p in checked['validation_errors']})
        self.assertEqual(result['model_calls'],0)


if __name__=='__main__':unittest.main()
