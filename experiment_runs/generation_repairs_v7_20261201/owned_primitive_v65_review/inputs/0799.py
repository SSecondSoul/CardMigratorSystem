"""Key lifetime and scoped-style ownership must coexist, not cancel each other."""
import unittest
from hashlib import sha256
from test_modular_system import PROJECT
import test_singleton_key_compiler_staging_v40 as fixture
from test_modular_evaluator_compatibility import parse_pair
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.structure import tree_distance
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.stages.normalization import normalize_proposal

CSS='main{color:rgb(20,40,60)}article{border:1px solid rgb(30,60,90)}b{background:rgb(230,240,250)}'
SOURCE=fixture.SOURCE+'<style scoped>'+CSS+'</style>'
TARGET=fixture.PLAIN+'<style>'+CSS+'</style>'


class RenderArtifactCompositionTests(unittest.TestCase):
    def setUp(self):
        self.settings=load_settings(project_root=PROJECT,environ={})
        self.browser=BrowserEvaluator(self.settings,profile(self.settings))

    def assert_projection(self,code):
        pair=parse_pair(SOURCE,code)
        self.assertEqual(tree_distance(pair['source']['tree'],pair['target']['tree'])['distance'],0)
        for field in ('scoped_style_projection','single_keyed_child_projection'):
            self.assertTrue(pair['target'][field]['ownership_proven'])

    def test_direct_syntax_composes_and_reenters_both_complete_artifacts(self):
        first=self.browser.syntax(SOURCE,TARGET,normalize=True)
        self.assertEqual(first['after']['status'],'pass')
        self.assert_projection(first['code'])
        second=self.browser.syntax(SOURCE,first['code'],normalize=True)
        self.assertEqual(first['code'],second['code'])
        self.assert_projection(second['code'])

    def test_full_normalizer_keeps_compiler_ownership_and_business_body_on_reentry(self):
        ssm=SSMExtractor(self.settings.repository_root).extract(SOURCE.encode(),'Combined.vue',sha256(SOURCE.encode()).hexdigest())['ssm']
        def normalize(code):return normalize_proposal(self.settings,legacy_stage,self.browser,SOURCE,code,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        first=normalize(TARGET);second=normalize(first['code'])
        self.assertEqual(first['code'],second['code'])
        self.assertIn("advance(){const index=this.data.get('index')+1;",second['code'])
        self.assert_projection(second['code'])

    def test_real_render_retains_state_and_recreates_key_with_scoped_css_active(self):
        code=self.browser.syntax(SOURCE,TARGET,normalize=True)['code']
        result=self.browser.evaluate(SOURCE,code,{},[
            {'name':'edit','type':'click','selector':'.edit'},
            {'name':'same-key','type':'click','selector':'.same'},
            {'name':'changed-key','type':'click','selector':'.next'},
        ])
        for side in ('vue','san'):self.assertEqual(result[side]['errors'],[])
        self.assertEqual(len(result['vue']['snapshots']),len(result['san']['snapshots']))
        for a,b in zip(result['vue']['snapshots'],result['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
