"""Source-bound loop scope and mirrored native class dependencies."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax


SOURCE = '''<template><section><button v-for="row in rows" :key="row.id" :class="chosen(row) ? 'on' : ''">{{count(row.id)}}</button></section></template><script>
module.exports={data(){return {rows:[{id:1}],selected:0}},methods:{chosen(row){return this.selected===row.id},count(id){return this.rows.filter(row=>row.id===id).length}}}</script>'''
TARGET = '''<template><section><button s-for="row in rows trackby row.id" class="{{chosen(row) ? 'on' : ''}}" className="{{chosen(row) ? 'on' : ''}}">{{count(row.id)}}</button></section></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1}],selected:0}},chosen(row){return this.data.get('selected')===row.id},count(id){return this.data.get('rows').filter(row=>row.id===id).length}})</script>'''


def dependencies(source, code):
    p = subprocess.run(['node', str(PROJECT / 'engine/migration_pipeline/utils/source_render_dependency_semantics.cjs')],
        input=json.dumps({'vue': source, 'code': code, 'repair': True}).encode(), capture_output=True, timeout=30, check=True)
    value = json.loads(p.stdout)
    if value.get('error'): raise AssertionError(value)
    return value


class RenderAliasCompositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_settings(project_root=PROJECT, environ={})

    def test_extra_unused_loop_index_does_not_block_source_dependency_proof(self):
        code = TARGET.replace('s-for="row in rows', 's-for="row, unusedIndex in rows')
        value = target_syntax(self.settings, SOURCE, code, normalize=True)
        self.assertNotIn('unusedIndex', value['code'])
        self.assertIn('__sourceDependency_count', dependencies(SOURCE, value['code'])['code'])

    def test_used_index_is_not_silently_removed(self):
        code = TARGET.replace('s-for="row in rows', 's-for="row, unusedIndex in rows').replace('{{count(row.id)}}', '{{unusedIndex}}')
        value = target_syntax(self.settings, SOURCE, code, normalize=True)
        self.assertIn('unusedIndex', value['code'])

    def test_class_alias_uses_the_same_explicit_dependency_graph(self):
        result = dependencies(SOURCE, TARGET)
        template = result['code'].split('</template>')[0]
        self.assertNotIn('className="{{chosen(', template)
        self.assertIn('className="{{__sourceDependency_chosen(', template)
        self.assertEqual(dependencies(SOURCE, result['code'])['code'], result['code'])

    def test_unmatched_alias_is_not_overwritten(self):
        code = TARGET.replace('className="{{chosen(row)', 'className="{{!chosen(row)')
        result = dependencies(SOURCE, code)
        self.assertIn('className="{{!chosen(row)', result['code'])


if __name__ == '__main__':
    unittest.main()
