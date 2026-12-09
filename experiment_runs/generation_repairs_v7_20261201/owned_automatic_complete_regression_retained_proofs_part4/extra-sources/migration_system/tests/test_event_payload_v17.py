"""Source-owned emit operands; arbitrary names, live interaction and refusal controls."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator

SOURCE='''<template><section><entry-view :entry="record" @pick="select"/><output>{{chosen}}</output></section></template>
<script>const Entry={name:'EntryView',props:['entry'],template:`<button @click.stop="$emit('pick', entry.id)">{{entry.id}}</button>`};
export default {components:{EntryView:Entry},data(){return {record:{id:7},chosen:0}},methods:{select(id){this.chosen=id}}}</script><style></style>'''
TARGET='''<template><section><entry-view entry="{{record}}" on-pick="select"/><output>{{chosen}}</output></section></template>
<script>const san=require('san');const Entry=san.defineComponent({name:'EntryView',dataTypes:{entry:san.DataTypes.object},
template:`<button on-click.stop="fire('pick', this.data.get('entry').id)">{{entry.id}}</button>`});
module.exports=san.defineComponent({components:{'entry-view':Entry},initData(){return {record:{id:7},chosen:0}},select(id){this.data.set('chosen',id)}})</script><style></style>'''


class EventPayloadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source=SOURCE,code=TARGET):
        return target_syntax(self.settings,source,code,normalize=True)

    def test_source_emit_payload_is_lowered_without_changing_script_and_is_idempotent(self):
        r=self.norm()
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertIn('on-click="stop:fire(\'pick\',entry.id)"',r['code'])
        self.assertIn("select(id){this.data.set('chosen',id)}",r['code'])
        self.assertEqual(self.norm(code=r['code'])['changes'],[])

    def test_arbitrary_component_event_field_names_are_not_special_cased(self):
        source=SOURCE.replace('EntryView','SignalTile').replace('entry','row').replace('pick','activate')
        code=TARGET.replace('EntryView','SignalTile').replace('entry','row').replace('pick','activate')
        r=self.norm(source,code)
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertIn("stop:fire('activate',row.id)",r['code'])

    def test_static_source_strings_and_crlf_target_offsets_use_runtime_template_values(self):
        source=SOURCE.replace('template:`<button','template:`\r\n<button').replace('</button>`','</button>\r\n`')
        code=TARGET.replace('template:`<button','template:`\r\n<button').replace('</button>`','</button>\r\n`')
        r=self.norm(source,code)
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertIn("stop:fire('pick',entry.id)",r['code'])
        escaped=source.replace('template:`\r\n<button','template:`\\n<button').replace('</button>\r\n`','</button>\\n`')
        self.assertEqual(self.norm(escaped,code)['after']['status'],'pass')

    def test_changed_payload_event_name_side_effects_self_or_enter_are_not_guessed(self):
        for source,code in (
            (SOURCE,TARGET.replace("fire('pick', this.data.get('entry').id)","fire('other', this.data.get('entry').id)")),
            (SOURCE,TARGET.replace("get('entry').id","get('entry').wrong")),
            (SOURCE,TARGET.replace("get('entry').id","get('entry').id++")),
            (SOURCE.replace('@click.stop','@click.self'),TARGET),
            (SOURCE.replace('@click.stop','@click.enter'),TARGET),
            (SOURCE,TARGET.replace("name:'EntryView',dataTypes","name:'EntryView',fire(){},dataTypes")),
        ):
            with self.subTest(code=code,source=source):
                r=self.norm(source,code)
                self.assertNotIn('source_owned_emit_template_operands_v17',[c['rule'] for c in r['changes']])

    def test_real_child_event_updates_parent_identically_after_click(self):
        r=self.norm();self.assertEqual(r['after']['status'],'pass',r)
        browser=BrowserEvaluator(self.settings,profile(self.settings))
        actual=browser.evaluate(SOURCE,r['code'],{},[{'name':'pick','type':'click','selector':'button'}])
        self.assertFalse(actual['san']['errors'],actual['san']['errors'])
        for left,right in zip(actual['vue']['snapshots'],actual['san']['snapshots']):
            self.assertEqual(left['dom'],right['dom'])
        def output(node):
            if node.get('tag')=='output':return node['children'][0]['label']
            return next((v for child in node.get('children',[]) if (v:=output(child)) is not None),None)
        self.assertEqual(output(actual['san']['snapshots'][0]['dom']),'#text:0')
        self.assertEqual(output(actual['san']['snapshots'][-1]['dom']),'#text:7')


if __name__=='__main__':unittest.main()
