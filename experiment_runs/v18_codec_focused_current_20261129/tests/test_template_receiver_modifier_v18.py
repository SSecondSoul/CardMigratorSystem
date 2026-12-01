"""Source-owned template calls and bare native modifiers, not string stripping."""
import unittest

from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

SOURCE = '''<template><section><entry-display :item="record"/><button @click="advance">next</button></section></template>
<script>const Entry={name:'EntryDisplay',props:['item'],template:`<div @dragover.prevent>{{displayValue(item.count)}}</div>`,
methods:{displayValue(value){return 'value '+value}}};
export default {components:{EntryDisplay:Entry},data(){return {record:{count:1}}},
methods:{advance(){this.record={count:this.record.count+1}}}}</script><style></style>'''
TARGET = '''<template><section><entry-display item="{{record}}"/><button on-click="advance">next</button></section></template>
<script>const san=require('san');const Entry=san.defineComponent({name:'EntryDisplay',dataTypes:{item:san.DataTypes.object},
template:`<div on-dragover.prevent>{{this.displayValue(this.data.get('item').count)}}</div>`,
displayValue(value){return 'value '+value}});
module.exports=san.defineComponent({components:{'entry-display':Entry},initData(){return {record:{count:1}}},
advance(){this.data.set('record',{count:this.data.get('record').count+1})}})</script><style></style>'''
RECEIVER = 'source_owned_template_method_receiver_v18'
BARE = 'source_owned_bare_modifier_event_v18'


class TemplateReceiverModifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_settings(project_root=PROJECT, environ={})

    def norm(self, source=SOURCE, code=TARGET):
        return target_syntax(self.settings, source, code, normalize=True)

    def test_bare_modifier_keeps_source_prevent_and_installs_one_owned_noop(self):
        code = TARGET.replace("this.displayValue(this.data.get('item').count)", 'displayValue(item.count)')
        actual = self.norm(code=code)
        self.assertEqual(actual['after']['status'], 'pass', actual)
        self.assertIn(BARE, [c['rule'] for c in actual['changes']])
        self.assertIn('on-dragover="prevent:__migrationNoopEvent($event)"', actual['code'])
        self.assertEqual(actual['code'].count('__migrationNoopEvent()'), 1)
        self.assertEqual(self.norm(code=actual['code'])['changes'], [])

    def test_source_method_receiver_and_complete_arguments_lower_on_owning_child(self):
        code = TARGET.replace('on-dragover.prevent', 'on-dragover="prevent:noop"').replace(
            "displayValue(value){", 'noop(){},displayValue(value){')
        actual = self.norm(code=code)
        self.assertEqual(actual['after']['status'], 'pass', actual)
        self.assertIn(RECEIVER, [c['rule'] for c in actual['changes']])
        self.assertIn('{{displayValue(item.count)}}', actual['code'])
        self.assertIn("displayValue(value){return 'value '+value}", actual['code'])
        renamed = self.norm(SOURCE.replace('displayValue', 'renderAmount').replace('item', 'row'),
                            code.replace('displayValue', 'renderAmount').replace('item', 'row'))
        self.assertIn(RECEIVER, [c['rule'] for c in renamed['changes']])

    def test_wrong_calls_operands_collisions_and_dynamic_keys_remain_unrepaired(self):
        pairs = (
            (SOURCE, TARGET.replace('this.displayValue(', 'this.otherValue(')),
            (SOURCE, TARGET.replace("get('item').count", "get('item').other")),
            (SOURCE, TARGET.replace("get('item').count", "get(variable).count")),
            (SOURCE, TARGET.replace('this.displayValue(', "this['displayValue'](")),
            (SOURCE.replace("props:['item']", "props:['item','displayValue']"), TARGET),
            (SOURCE, TARGET.replace('dataTypes:{item:', 'dataTypes:{displayValue:san.DataTypes.func,item:')),
            (SOURCE.replace('displayValue', 'watch'), TARGET.replace('displayValue', 'watch')),
        )
        for source, code in pairs:
            with self.subTest(source=source, code=code):
                actual = self.norm(source, code)
                self.assertNotIn(RECEIVER, [c['rule'] for c in actual['changes']])

    def test_bare_events_without_source_proof_are_not_invented(self):
        for source in (SOURCE.replace('@dragover.prevent', '@dragover'),
                       SOURCE.replace('@dragover.prevent', '@dragover.self'),
                       SOURCE.replace('@dragover.prevent', '@dragover.prevent="handleOver"'),
                       SOURCE.replace("props:['item']", "components:{div:unknown},props:['item']")):
            with self.subTest(source=source):
                self.assertNotIn(BARE, [c['rule'] for c in self.norm(source)['changes']])

    def test_compound_repairs_render_and_update_without_runtime_errors(self):
        actual = self.norm()
        self.assertEqual(actual['after']['status'], 'pass', actual)
        self.assertIn(BARE, [c['rule'] for c in actual['changes']])
        self.assertIn(RECEIVER, [c['rule'] for c in actual['changes']])
        observed = BrowserEvaluator(self.settings, profile(self.settings)).evaluate(SOURCE, actual['code'], {}, [
            {'name': 'advance', 'type': 'click', 'selector': 'button'}])
        self.assertFalse(observed['san']['errors'], observed['san']['errors'])
        for left, right in zip(observed['vue']['snapshots'], observed['san']['snapshots']):
            self.assertEqual(left['dom'], right['dom'])
        self.assertIn('value 2', str(observed['san']['snapshots'][-1]['dom']))


if __name__ == '__main__':
    unittest.main()
