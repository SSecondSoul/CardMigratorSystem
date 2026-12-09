"""Prove a source class map against a whole-string branch, without rewriting."""
import json
import subprocess
import unittest

from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.stages.structure import compare_styles

SOURCE = '''<template><main><button @click="toggle">toggle</button><div class="tile" :class="{picked:active}">value</div></main></template>
<script>export default {data(){return {active:false}},methods:{toggle(){this.active=!this.active}}}</script><style>.picked{color:rgb(170,20,30)}</style>'''
TARGET = '''<template><main><button on-click="toggle">toggle</button><div class="{{active?'tile picked':'tile'}}">value</div></main></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {active:false}},toggle(){this.data.set('active',!this.data.get('active'))}})</script><style>.picked{color:rgb(170,20,30)}</style>'''


class ClassBranchTests(unittest.TestCase):
    def analyze(self, source=SOURCE, code=TARGET):
        result = subprocess.run(['node', str(PROJECT / 'engine/migration_pipeline/utils/class_binding_semantics.cjs')],
            input=json.dumps({'vue': source, 'code': code, 'repair': True}).encode(),
            capture_output=True, timeout=25, check=True)
        value = json.loads(result.stdout)
        self.assertNotIn('error', value)
        return value

    def test_same_static_prefix_in_both_branches_is_proven_without_code_edits(self):
        actual = self.analyze()
        self.assertEqual(actual['findings'], [])
        self.assertEqual(actual['code'], TARGET)
        self.assertEqual(actual['changes'], [])
        self.assertTrue(any(p.endswith('@class') for p in actual['mapped_bindings']))
        renamed_source = SOURCE.replace('active', 'ready').replace('picked', 'marked').replace('tile', 'panel')
        renamed_target = TARGET.replace('active', 'ready').replace('picked', 'marked').replace('tile', 'panel')
        self.assertEqual(self.analyze(renamed_source, renamed_target)['findings'], [])

    def test_changed_conditions_missing_tokens_and_merged_boundaries_still_fail(self):
        for target in (
            TARGET.replace("active?'tile picked'", "!active?'tile picked'"),
            TARGET.replace("'tile picked':'tile'", "'tile other':'tile'"),
            TARGET.replace("'tile picked':'tile'", "'tile picked':'wrong'"),
            TARGET.replace("{{active?'tile picked':'tile'}}", "x{{active?'tile picked':'tile'}}"),
            TARGET.replace("{{active?'tile picked':'tile'}}", "{{active?'tile picked':'tile'}}x"),
            TARGET.replace("'tile picked':'tile'", "'tile picked':'tile extra'"),
        ):
            with self.subTest(target=target):
                result = self.analyze(code=target)
                self.assertIn('source_class_binding_not_landed', [x['code'] for x in result['findings']])
                self.assertEqual(result['code'], target)

    def test_real_browser_matches_both_boolean_states(self):
        self.assertEqual(self.analyze()['findings'], [])
        settings = load_settings(project_root=PROJECT, environ={})
        actual = BrowserEvaluator(settings, profile(settings)).evaluate(SOURCE, TARGET, {}, [
            {'name': 'on', 'type': 'click', 'selector': 'button'},
            {'name': 'off', 'type': 'click', 'selector': 'button'}])
        self.assertFalse(actual['san']['errors'], actual['san']['errors'])
        for left, right in zip(actual['vue']['snapshots'], actual['san']['snapshots']):
            self.assertEqual(compare_dom(left['dom'], right['dom'], actual['comparison_policy'])['metric']['similarity'], 1)
            self.assertEqual(compare_styles(left['styles'], right['styles'])['similarity'], 1)


if __name__ == '__main__':
    unittest.main()
