"""Refuse ambiguous native ownership; exercise real cooked inline offsets."""
import json
import unittest
from test_native_fidelity_v19 import pair
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings

LOOP = 'source_owned_loop_child_placement_v19'


class NativeOwnershipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source,code):
        return target_syntax(self.settings,source,code,normalize=True)

    def test_dynamic_attribute_named_key_is_not_a_proven_vnode_key(self):
        source,target=pair('<div class="strip"><label v-for="row in rows" :[key]="row.id">{{row.id}}</label></div>',
            '<div class="strip" s-for="row in rows trackby row.id"><label>{{row.id}}</label></div>',
            "{key:'title',rows:[{id:'a'}]}")
        self.assertNotIn(LOOP,[c['rule'] for c in self.norm(source,target)['changes']])

    def test_opaque_source_html_and_unknown_directives_do_not_prove_static_subtrees(self):
        for directive,target_body in [('v-html="markup"','{{markup | raw}}'),('v-extra="markup"','x')]:
            source,target=pair('<div class="strip"><label v-for="row in rows" :key="row.id" '+directive+'></label></div>',
                '<div class="strip" s-for="row in rows trackby row.id"><label>'+target_body+'</label></div>',
                "{markup:'<i>x</i>',rows:[{id:'a'}]}")
            with self.subTest(directive=directive):
                self.assertNotIn(LOOP,[c['rule'] for c in self.norm(source,target)['changes']])

    def test_inline_single_quoted_template_keeps_escape_boundaries_and_business_script(self):
        source='<template><section><widget-child/></section></template><script>const Child={name:"Child",template:'+json.dumps('<input type="time" :value="draft.start"/>')+',data(){return {draft:{start:"09:00"}}}};export default {components:{"widget-child":Child}}</script>'
        literal='<input type="time" value="{= draft.start =}"/>'
        # Actual escaped single-quoted JS container, not merely HTML quotation.
        quoted="'"+literal.replace('\\','\\\\').replace("'","\\'").replace('"','\\x22')+"'"
        target='<template><section><widget-child/></section></template><script>const san=require("san");const Child=san.defineComponent({name:"Child",template:'+quoted+',initData(){return {draft:{start:"09:00"}}}});module.exports=san.defineComponent({components:{"widget-child":Child}})</script>'
        result=self.norm(source,target)
        self.assertIn('source_native_one_way_binding_mode_v19',[c['rule'] for c in result['changes']])
        self.assertIn('source_native_member_value_reflection_v19',[c['rule'] for c in result['changes']])
        self.assertEqual(result['after']['status'],'pass',result['after'])
        self.assertIn('initData(){return {draft:{start:"09:00"}}}',result['code'])
        self.assertEqual(self.norm(source,result['code'])['code'],result['code'])

    def test_source_getter_or_property_reflection_cannot_acquire_ordinary_path_proof(self):
        source,target=pair('<input type="time" :value="draft.start"/>','<input type="time" value="{{draft.start}}"/>',
            '{draft:{get start(){return "09:00"}}}')
        self.assertNotIn('source_native_member_value_reflection_v19',str(self.norm(source,target)['changes']))


if __name__=='__main__':
    unittest.main()
