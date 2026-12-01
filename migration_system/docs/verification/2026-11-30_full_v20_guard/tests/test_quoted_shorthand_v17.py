"""A quoted shorthand is repaired only when the complete lowered source method matches."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator

SOURCE='''<template><main><button @click="append('hello')">add</button><b>{{entries.length}}</b><ul><li v-for="entry in entries" :key="entry.id">{{entry.message}}</li></ul></main></template>
<script>export default {data(){return {entries:[]}},methods:{append(message){this.entries=[{id:Date.now(),message}].concat(this.entries).slice(0,4)},clear(){this.entries=[]}}}</script><style></style>'''
TARGET='''<template><main><button on-click="append('hello')">add</button><b>{{entries.length}}</b><ul><li s-for="entry in entries trackby entry.id">{{entry.message}}</li></ul></main></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {entries:[]}},append(message){this.data.set('entries',[{"id":Date.now(),"message"}].concat(this.data.get('entries')).slice(0,4))},clear(){this.data.set('entries',[])}})</script><style></style>'''


class QuotedShorthandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source=SOURCE,code=TARGET):return target_syntax(self.settings,source,code,normalize=True)

    def test_complete_source_method_proves_parameter_value_and_property_order(self):
        r=self.norm();self.assertEqual(r['after']['status'],'pass',r)
        self.assertIn('source_complete_method_quoted_shorthand_v17',[c['rule'] for c in r['changes']])
        self.assertIn('"message":message',r['code'])
        self.assertEqual(self.norm(code=r['code'])['changes'],[])

    def test_different_method_field_and_parameter_names_do_not_change_the_rule(self):
        source=SOURCE.replace('append','record').replace('entries','records').replace('message','text')
        code=TARGET.replace('append','record').replace('entries','records').replace('message','text')
        self.assertEqual(self.norm(source,code)['after']['status'],'pass')

    def test_exact_internal_single_write_helper_can_be_preserved_or_inlined_in_the_reference(self):
        source=SOURCE.replace('append(message){this.entries=',"place(key,value){this[key]=value},append(message){this.place('entries',").replace('.slice(0,4)},clear()', '.slice(0,4))},clear()')
        code=TARGET.replace('append(message){',"place(key,value){this.data.set(key,value)},append(message){")
        self.assertEqual(self.norm(source,code)['after']['status'],'pass')
        preserved=code.replace("this.data.set('entries',[", "this.place('entries',[")
        self.assertEqual(self.norm(source,preserved)['after']['status'],'pass')
        changed=source.replace('this[key]=value','this[key]=value+1')
        self.assertNotIn('source_complete_method_quoted_shorthand_v17',[c['rule'] for c in self.norm(changed,code)['changes']])
        namespace_source=source.replace('entries','data');namespace_code=code.replace('entries','data')
        self.assertNotIn('source_complete_method_quoted_shorthand_v17',[c['rule'] for c in self.norm(namespace_source,namespace_code)['changes']])

    def test_different_body_payload_capture_native_shadow_and_valid_strings_are_not_guessed(self):
        for source,code in (
            (SOURCE,TARGET.replace('slice(0,4)','slice(0,3)')),
            (SOURCE,TARGET.replace('"message"}', '"other"}')),
            (SOURCE,TARGET.replace("get('entries')","get('other')")),
            (SOURCE,TARGET.replace("const san=","const Date={now(){return 7}};const san=")),
            (SOURCE.replace('Date.now()','outside()'),TARGET.replace('Date.now()','outside()')),
            (SOURCE,TARGET.replace('[{"id":Date.now(),"message"}]','["message"]')),
            (SOURCE.replace('message','__proto__'),TARGET.replace('message','__proto__')),
        ):
            with self.subTest(source=source,code=code):
                self.assertNotIn('source_complete_method_quoted_shorthand_v17',[c['rule'] for c in self.norm(source,code)['changes']])

    def test_real_browser_click_keeps_record_text_and_count(self):
        r=self.norm();self.assertEqual(r['after']['status'],'pass',r)
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[{'name':'append','type':'click','selector':'button'}])
        self.assertFalse(raw['san']['errors'],raw['san']['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])
        self.assertNotEqual(raw['san']['snapshots'][0]['dom'],raw['san']['snapshots'][-1]['dom'])


if __name__=='__main__':unittest.main()
