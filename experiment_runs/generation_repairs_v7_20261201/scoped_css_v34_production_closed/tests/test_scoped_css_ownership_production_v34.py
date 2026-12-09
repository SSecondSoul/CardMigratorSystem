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
        targets=[code.replace('font-size:30px','font-size:31px'),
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


if __name__=='__main__':unittest.main()
