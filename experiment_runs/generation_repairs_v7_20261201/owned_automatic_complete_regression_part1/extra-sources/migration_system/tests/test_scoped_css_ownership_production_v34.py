"""Production scope compiler and narrowly proved compiler-attribute projection."""
import json
import subprocess
from unittest.mock import patch
import unittest
import test_scoped_css_ownership_staging_v34 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.structure import tree_distance
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.stages.normalization import normalize_proposal
from hashlib import sha256
from test_modular_evaluator_compatibility import parse_pair


def scope_plan(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(api.sourceScopedStylePlan(p.source,p.code,require)));})();'''
    p=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(
        stage=str(PROJECT/'browser/source-scoped-style.mjs'),source=source,code=code)),text=True,encoding='utf8',
        capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class ScopedStyleProductionControls(controls.ScopedStyleOwnershipStageTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(controls,'STAGE',PROJECT/'browser/source-scoped-style.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class ScopedStyleProductionDispatch(unittest.TestCase):
    def setUp(self):
        self.settings=load_settings(project_root=PROJECT,environ={})
        self.browser=BrowserEvaluator(self.settings,profile(self.settings))

    def repaired(self):
        result=self.browser.syntax(controls.SOURCE,controls.TARGET,normalize=True)
        self.assertEqual(result['after']['status'],'pass')
        self.assertIn('source_sfc_scoped_css_ownership_v34',str(result['changes']))
        return result['code']

    def test_real_syntax_dispatch_and_fresh_scope_proof_keep_template_projection_equal(self):
        code=self.repaired();plan=scope_plan(controls.SOURCE,code)
        self.assertTrue(plan['ownership_proven']);self.assertTrue(plan['applied']);self.assertEqual(plan['edits'],[])
        raw=parse_pair(controls.SOURCE,code)
        self.assertEqual(tree_distance(raw['source']['tree'],raw['target']['tree'])['distance'],0)
        self.assertEqual(raw['target']['scoped_style_projection']['scope_id'],plan['scope_id'])

    def test_unproved_scope_css_or_wrong_attribute_owner_is_not_hidden_by_ast_projection(self):
        code=self.repaired();scope=scope_plan(controls.SOURCE,code)['scope_id']
        targets=[code.replace('font-size: 30px','font-size:31px'),
            code.replace('<span class="label">','<span '+scope+' class="label">'),
            code.replace('<h1 '+scope+'>','<h1>'),
            code.replace('<h1 '+scope+'>','<h1 '+scope+' data-v-foreign>')]
        for target in targets:
            with self.subTest(target=target):
                self.assertFalse(scope_plan(controls.SOURCE,target)['ownership_proven'])
                raw=parse_pair(controls.SOURCE,target)
                self.assertGreater(tree_distance(raw['source']['tree'],raw['target']['tree'])['distance'],0)
                self.assertNotIn('scoped_style_projection',raw['target'])

    def test_scoping_does_not_hide_unrelated_template_or_class_differences(self):
        code=self.repaired().replace('<h1 ', '<h2 ').replace('</h1>','</h2>')
        self.assertTrue(scope_plan(controls.SOURCE,code)['ownership_proven'])
        raw=parse_pair(controls.SOURCE,code)
        self.assertGreater(tree_distance(raw['source']['tree'],raw['target']['tree'])['distance'],0)

    def test_reassigned_or_escaped_san_constructor_namespace_has_no_scope_proof(self):
        for target in (controls.TARGET.replace('const Badge=', 'san.defineComponent=foreign;const Badge='),
            controls.TARGET.replace('const Badge=', 'const escape=san;const Badge=')):
            self.assertFalse(scope_plan(controls.SOURCE,target)['ownership_proven'])
            self.assertEqual(scope_plan(controls.SOURCE,target)['edits'],[])

    def test_composed_normalizer_defers_scope_and_can_reenter_without_compiler_marker_conflicts(self):
        source=controls.SOURCE
        ssm=SSMExtractor(self.settings.repository_root).extract(source.encode(),'Scoped.vue',sha256(source.encode()).hexdigest())['ssm']
        code=controls.TARGET
        result=normalize_proposal(self.settings,legacy_stage,self.browser,source,code,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertTrue(scope_plan(source,result['code'])['applied'])
        self.assertEqual(result['passes'][-1]['phase'],'style_ownership_finalization')
        repeated=normalize_proposal(self.settings,legacy_stage,self.browser,source,result['code'],ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertEqual(repeated['code'],result['code'])
        self.assertTrue(scope_plan(source,repeated['code'])['applied'])
        self.assertIn('source_scoped_style_analysis_preparation_v34',str(repeated['changes']))

    def test_scoped_css_does_not_prevent_existing_frozen_loop_and_prop_repairs(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        folder=PROJECT.parent/row['folder']/'artifacts'
        code=(folder/'revisions'/f"{row['accepted_revision']}.san").read_text(encoding='utf8')
        ssm=json.loads((folder/'ssm.json').read_bytes())['ssm']
        result=normalize_proposal(self.settings,legacy_stage,self.browser,source,code,ssm,row['assessment'],prefer_runtime_recovery=False)
        self.assertTrue(scope_plan(source,result['code'])['applied'])
        checked=legacy_stage(self.settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        errors={e['code'] for e in checked['validation_errors']}
        self.assertNotIn('invalid_component_prop_two_way_binding',errors)
        self.assertNotIn('nested_state_mutation',errors)
        self.assertNotIn('watch_registration_not_in_lifecycle',errors)
        watches=[r for r in checked['source_method_contracts'] if r.get('family')=='source_native_primitive_watch']
        self.assertEqual(len(watches),1)
        self.assertTrue(watches[0]['landed'])
        stores=[r for r in checked['source_method_contracts'] if r.get('family')=='source_internal_unobserved_store']
        self.assertEqual({(r['field'],r['name']) for r in stores},{
            ('dataCache','loadChartData'),('dataCache','manualRefresh'),('dataCache','autoRefresh'),('eventHistory','addEventToHistory')})


if __name__=='__main__':unittest.main()
