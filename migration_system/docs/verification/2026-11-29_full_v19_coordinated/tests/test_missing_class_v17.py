"""Recover only a missing source-owned literal class map, with refusals and live state."""
import json,subprocess,unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.stages.structure import compare_styles

SOURCE='''<template><main><button @click="toggle">toggle</button><div class="tile" :class="{picked:active}">value</div></main></template>
<script>export default {data(){return {active:false}},methods:{toggle(){this.active=!this.active}}}</script><style>.picked{color:rgb(170,20,30)}</style>'''
TARGET='''<template><main><button on-click="toggle">toggle</button><div class="tile">value</div></main></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {active:false}},toggle(){this.data.set('active',!this.data.get('active'))}})</script><style>.picked{color:rgb(170,20,30)}</style>'''


class MissingClassTests(unittest.TestCase):
    def run_rule(self,source=SOURCE,code=TARGET,repair=True):
        p=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/class_binding_semantics.cjs')],
            input=json.dumps({'vue':source,'code':code,'repair':repair}).encode(),capture_output=True,timeout=20,check=True)
        result=json.loads(p.stdout);self.assertNotIn('error',result);return result

    def test_missing_map_is_restored_by_path_scope_fields_and_static_class_not_component_name(self):
        r=self.run_rule()
        self.assertIn('restored_source_missing_conditional_class_map',r['changes'])
        self.assertIn("active ? 'picked' : ''",r['code'])
        self.assertEqual(self.run_rule(code=r['code'])['changes'],[])
        self.assertEqual(self.run_rule(repair=False)['code'],TARGET)
        renamed_source=SOURCE.replace('active','ready').replace('{picked:ready}',"{'ready-mark':ready}").replace('.picked','.ready-mark')
        renamed=self.run_rule(renamed_source,TARGET.replace('active','ready').replace('.picked','.ready-mark'))
        self.assertIn('restored_source_missing_conditional_class_map',renamed['changes'])

    def test_wrong_tokens_existing_conditions_dynamic_keys_unknown_fields_and_scopes_stay_unproven(self):
        for source,code in (
            (SOURCE,TARGET.replace('class="tile"','class="other"')),
            (SOURCE,TARGET.replace('class="tile"','class="tile {{active?\'wrong\':\'\'}}"')),
            (SOURCE.replace('{picked:active}','{[active]:true}'),TARGET),
            (SOURCE.replace('{picked:active}','{picked:outside}'),TARGET),
            (SOURCE.replace('<div class=','<div v-if="active" class='),TARGET),
            (SOURCE,TARGET.replace('active:false','other:false')),
            (SOURCE.replace('data(){','mixins:[unknown],data(){'),TARGET),
        ):
            with self.subTest(source=source,code=code):
                self.assertNotIn('restored_source_missing_conditional_class_map',self.run_rule(source,code)['changes'])

    def test_browser_tracks_both_boolean_states_and_preserves_style(self):
        r=self.run_rule();self.assertIn('restored_source_missing_conditional_class_map',r['changes'])
        settings=load_settings(project_root=PROJECT,environ={})
        actual=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'on','type':'click','selector':'button'},{'name':'off','type':'click','selector':'button'}])
        self.assertFalse(actual['san']['errors'],actual['san']['errors'])
        for a,b in zip(actual['vue']['snapshots'],actual['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],actual['comparison_policy'])['metric']['similarity'],1)
            self.assertEqual(compare_styles(a['styles'],b['styles'])['similarity'],1)


if __name__=='__main__':unittest.main()
