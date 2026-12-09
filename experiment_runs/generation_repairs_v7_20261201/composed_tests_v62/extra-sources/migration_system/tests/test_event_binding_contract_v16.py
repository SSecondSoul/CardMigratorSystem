"""A correct source event repair must survive the ordinary validator/gate."""
import unittest
from hashlib import sha256
from test_modular_system import PROJECT
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

SOURCE='''<template><button @click.stop="choose(7)">{{value}}</button></template><script>
export default {data(){return {value:0}},methods:{choose(v){this.value=v}}}</script><style></style>'''
TARGET='''<template><button on-click="stop:choose(7)">{{value}}</button></template><script>
const san=require('san');const DataTypes=san.DataTypes;module.exports=san.defineComponent({dataTypes:{},initData(){return {value:0}},
choose(v){this.data.set('value',v)}})</script><style></style>'''


class EventBindingContractTests(unittest.TestCase):
    def ssm(self,source):return SSMExtractor(PROJECT/'engine').extract(source.encode(),'EventFixture.vue',sha256(source.encode()).hexdigest())['ssm']

    def validate(self,source,code,ssm=None):
        return legacy_stage(PROJECT/'engine','validate',source=source,code=code,ssm=ssm or self.ssm(source))

    def test_correct_stop_call_is_not_a_missing_handler_or_argument(self):
        r=self.validate(SOURCE,TARGET)
        self.assertNotIn('event_arguments_not_landed',[d['code'] for d in r['validation_errors']])
        self.assertNotIn('missing_event_bindings',[d['code'] for d in r['validation_errors']])
        self.assertTrue(r['validation_passed'],r['validation_errors'])

    def test_wrong_arguments_and_unknown_prefix_still_fail(self):
        wrong=self.validate(SOURCE,TARGET.replace('choose(7)','choose(8)'))
        self.assertIn('event_arguments_not_landed',[d['code'] for d in wrong['validation_errors']])
        unknown=self.validate(SOURCE,TARGET.replace('stop:choose','unknown:choose'))
        self.assertIn('missing_event_bindings',[d['code'] for d in unknown['validation_errors']])

    def test_comment_or_data_attribute_cannot_supply_a_real_event_binding(self):
        target=TARGET.replace('on-click=', 'data-on-click=').replace('<template>',
            '<template><!--<button on-click="stop:choose(7)"></button>-->')
        codes=[d['code'] for d in self.validate(SOURCE,target)['validation_errors']]
        self.assertIn('missing_event_bindings',codes)
        self.assertIn('event_arguments_not_landed',codes)

    def test_expression_whitespace_and_literal_quotes_do_not_change_argument_identity(self):
        source=SOURCE.replace('choose(7)',"choose('same')")
        target=TARGET.replace('on-click="stop:choose(7)"',"on-click='stop:choose( \"same\" )'")
        r=self.validate(source,target)
        self.assertNotIn('event_arguments_not_landed',[d['code'] for d in r['validation_errors']])

    def test_qualified_self_and_enter_guard_aliases_count_as_preserved_source_bindings(self):
        for event,tag in (('click.self','button'),('keyup.enter','input')):
            source=f'''<template><{tag} @{event}="bump"/></template><script>
export default {{data(){{return {{count:0}}}},methods:{{bump(){{this.count++}}}}}}</script><style></style>'''
            target=f'''<template><{tag} on-{event.split('.')[0]}="bump"/></template><script>
const san=require('san');const DataTypes=san.DataTypes;module.exports=san.defineComponent({{dataTypes:{{}},initData(){{return {{count:0}}}},
bump(){{this.data.set('count',this.data.get('count')+1)}}}})</script><style></style>'''
            ssm=self.ssm(source);before=self.validate(source,target,ssm)
            r=legacy_stage(PROJECT/'engine','rules',source=source,code=target,ssm=ssm,errors=before['validation_errors'])
            self.assertNotEqual(r['code'],target)
            after=self.validate(source,r['code'],ssm)
            with self.subTest(event=event):self.assertNotIn('missing_event_bindings',[d['code'] for d in after['validation_errors']])

    def test_modifier_repair_keeps_real_click_effects_and_stops_parent_bubbling(self):
        source=SOURCE.replace('<button','<div @click="choose(99)"><button').replace('</button>','</button></div>')
        target=TARGET.replace('<button','<div on-click="choose(99)"><button').replace('</button>','</button></div>')
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[{'name':'choose','type':'click','selector':'button'}])
        self.assertFalse(raw['san']['errors'],raw['san']['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])


if __name__=='__main__':unittest.main()
