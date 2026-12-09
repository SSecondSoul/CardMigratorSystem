"""Recover a closed source startup wrapper without overwriting San initData."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator

SOURCE='''<template><main>{{count}}</main></template><script>export default {data(){return {count:0,active:true}},mounted(){this.initData();if(this.active){this.finish()}},methods:{initData(){this.first();this.second()},first(){this.count+=1},second(){this.count+=2},finish(){this.count+=4}}}</script><style></style>'''
TARGET='''<template><main>{{count}}</main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {count:0,active:true}},attached(){this.initData();if(this.data.get('active')){this.finish()}},first(){this.data.set('count',this.data.get('count')+1)},second(){this.data.set('count',this.data.get('count')+2)},finish(){this.data.set('count',this.data.get('count')+4)}})</script><style></style>'''
RULE='source_owned_reserved_startup_wrapper_v17'


class ReservedStartupWrapperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source=SOURCE,code=TARGET):return target_syntax(self.settings,source,code,normalize=True)

    def test_source_closed_wrapper_restored_and_factory_is_byte_preserved(self):
        r=self.norm()
        self.assertIn(RULE,[c['rule'] for c in r['changes']])
        self.assertIn('initData(){return {count:0,active:true}}',r['code'])
        self.assertIn('this.initDataImpl()',r['code'])
        self.assertEqual(self.norm(code=r['code'])['changes'],[])
        for a,b in (('first','seedRecords'),('second','seedClock'),('count','amount')):
            source=SOURCE.replace(a,b);code=TARGET.replace(a,b)
            self.assertIn(RULE,[c['rule'] for c in self.norm(source,code)['changes']])

    def test_wrong_hook_body_missing_helper_capture_collision_and_return_refuse(self):
        for source,code in (
            (SOURCE,TARGET.replace('this.finish()','this.second()')),
            (SOURCE,TARGET.replace('second(){','other(){')),
            (SOURCE.replace('this.first();this.second()','outside();this.second()'),TARGET),
            (SOURCE.replace('this.first();this.second()','return this.first()'),TARGET),
            (SOURCE.replace('this.first();this.second()','this.first(7);this.second()'),TARGET),
            (SOURCE,TARGET.replace('attached(){','initDataImpl(){},attached(){')),
            (SOURCE,TARGET.replace('count:0,active:true','count:0,active:true,initDataImpl:7')),
            (SOURCE,TARGET.replace('this.initData();','this.initData(7);')),
            (SOURCE,TARGET.replace('attached(){','attached(){const run=this.initData;')),
        ):
            with self.subTest(source=source,code=code):
                self.assertNotIn(RULE,[c['rule'] for c in self.norm(source,code)['changes']])

    def test_inline_child_factory_and_unrelated_parent_methods_are_not_renamed(self):
        source=SOURCE.replace('export default',"const Child={data(){return {flag:true}},template:'<i>{{flag}}</i>'};export default")
        code=TARGET.replace("module.exports=", "const Child=san.defineComponent({initData(){return {flag:true}},template:'<i>{{flag}}</i>'});module.exports=")
        r=self.norm(source,code)
        self.assertIn(RULE,[c['rule'] for c in r['changes']])
        self.assertIn("const Child=san.defineComponent({initData(){return {flag:true}},template:'<i>{{flag}}</i>'});",r['code'])
        self.assertIn("finish(){this.data.set('count',this.data.get('count')+4)}",r['code'])

    def test_following_source_calls_keep_explicit_arguments_and_literal_quote_identity(self):
        source=SOURCE.replace('this.initData();',"this.initData();this.report('ok');").replace('methods:{',"methods:{report(message){return message},")
        code=TARGET.replace('this.initData();','this.initData();this.report("ok");').replace('first(){',"report(message){return message},first(){")
        r=self.norm(source,code)
        self.assertIn(RULE,[c['rule'] for c in r['changes']])
        self.assertIn('this.report("ok")',r['code'])

    def test_actual_startup_calls_execute_once_in_source_order(self):
        r=self.norm();self.assertIn(RULE,[c['rule'] for c in r['changes']])
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])
        self.assertIn('#text:7',str(raw['san']['snapshots'][0]['dom']))


if __name__=='__main__':unittest.main()
