"""Literal native attributes compare values without weakening binding checks."""
from hashlib import sha256
import unittest
from test_modular_system import PROJECT
from test_modular_evaluator_compatibility import parse_pair
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.stages.structure import ssm_template_tree,target_template_tree,tree_distance
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile


SOURCE = '''<template><main><button :title="'设置'" :aria-label="'打开'" :data-label="'alpha'">Open</button></main></template><script>module.exports={}</script>'''
TARGET = '''<template><main><button title="设置" aria-label="打开" data-label="alpha">Open</button></main></template><script>const san=require('san');module.exports=san.defineComponent({})</script>'''


class LiteralTextAttributeProjectionTests(unittest.TestCase):
    def compare(self,source,target):
        raw = parse_pair(source,target)
        ssm = SSMExtractor(PROJECT/'engine').extract(source.encode(),'Different.vue',sha256(source.encode()).hexdigest())['ssm']
        return raw,tree_distance(ssm_template_tree(ssm,raw['source'].get('class_bindings'),
            raw['source'].get('literal_attributes')),target_template_tree(raw['target']['tree']))

    def test_native_text_literals_match_in_ast_ssm_and_actual_dom(self):
        pair,metric = self.compare(SOURCE,TARGET)
        self.assertEqual(metric['distance'],0)
        self.assertEqual(tree_distance(pair['source']['tree'],pair['target']['tree'])['distance'],0)
        self.assertEqual(len(pair['source']['literal_attributes']),3)
        settings = load_settings(project_root=PROJECT,environ={})
        raw = BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,TARGET,{},[])
        self.assertEqual(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])

    def test_wrong_or_missing_values_and_unrelated_wrapper_changes_still_differ(self):
        for target in [TARGET.replace('title="设置"','title="错误"'),TARGET.replace('aria-label="打开"',''),
                       TARGET.replace('<main>','<section>').replace('</main>','</section>')]:
            with self.subTest(target=target[:100]):
                self.assertGreater(self.compare(SOURCE,target)[1]['distance'],0)

    def test_dynamic_bindings_native_booleans_and_component_props_are_not_folded(self):
        fixtures = [
            ('<button :title="label">x</button>','<button title="same">x</button>'),
            ('<input :checked="false">','<input checked="false">'),
            ('<row-view :title="\'\'"/>','<row-view title=""/>'),
        ]
        for source,target in fixtures:
            a='<template>'+source+'</template><script>module.exports={data(){return {label:"same"}}}</script>'
            b='<template>'+target+'</template><script>const san=require("san");module.exports=san.defineComponent({})</script>'
            pair=parse_pair(a,b)
            self.assertEqual(pair['source']['literal_attributes'],{})
            self.assertGreater(tree_distance(pair['source']['tree'],pair['target']['tree'])['distance'],0)


if __name__=='__main__':
    unittest.main()
