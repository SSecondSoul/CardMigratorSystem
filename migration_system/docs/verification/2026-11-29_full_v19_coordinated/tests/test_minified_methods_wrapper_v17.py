"""AST-owned methods wrappers must work for minified parent and child options."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator

SOURCE='''<template><button @click="bump">{{count}}</button></template><script>export default {data(){return {count:0}},methods:{bump(){this.count++}}}</script><style></style>'''
TARGET='''<template><button on-click="bump">{{count}}</button></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {count:0}},methods:{bump(){this.data.set('count',this.data.get('count')+1)}}})</script><style></style>'''
CHILD_SOURCE='''<template><main><button id="parent" @click="bump">{{count}}</button><child-count/></main></template><script>const Child={template:`<button id="child" @click="bump">{{count}}</button>`,data(){return {count:0}},methods:{bump(){this.count+=2}}};export default {components:{ChildCount:Child},data(){return {count:0}},methods:{bump(){this.count++}}}</script><style></style>'''
CHILD_TARGET='''<template><main><button id="parent" on-click="bump">{{count}}</button><child-count/></main></template><script>const san=require('san');const Child=san.defineComponent({template:`<button id="child" on-click="bump">{{count}}</button>`,initData(){return {count:0}},methods:{bump(){this.data.set('count',this.data.get('count')+2)}}});module.exports=san.defineComponent({components:{'child-count':Child},initData(){return {count:0}},methods:{bump(){this.data.set('count',this.data.get('count')+1)}}})</script><style></style>'''
RULE='source_owned_vue_methods_wrapper_v17'


class MinifiedMethodsWrapperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source=SOURCE,code=TARGET):return target_syntax(self.settings,source,code,normalize=True)

    def test_minified_wrapper_is_flattened_without_rewriting_actual_method_bodies(self):
        r=self.norm();self.assertIn(RULE,[c['rule'] for c in r['changes']])
        self.assertNotIn('methods:',r['code'])
        self.assertIn("bump(){this.data.set('count',this.data.get('count')+1)}",r['code'])
        self.assertEqual(self.norm(code=r['code'])['changes'],[])
        r=self.norm(SOURCE.replace('bump','raiseCount').replace('count','amount'),TARGET.replace('bump','raiseCount').replace('count','amount'))
        self.assertIn(RULE,[c['rule'] for c in r['changes']])

    def test_ambiguous_reserved_extra_getter_arrow_and_different_signatures_refuse(self):
        for source,code in (
            (SOURCE,TARGET.replace('methods:{','bump(){},methods:{')),
            (SOURCE,TARGET.replace('methods:{','methods:{extra(){},')),
            (SOURCE,TARGET.replace('bump(){','get bump(){')),
            (SOURCE,TARGET.replace('bump(){','bump:()=>{')),
            (SOURCE.replace('bump(){','bump(event){'),TARGET),
            (SOURCE.replace('bump','initData'),TARGET.replace('bump','initData')),
            (SOURCE.replace('data(){','mixins:[outside],data(){'),TARGET),
        ):
            with self.subTest(source=source,code=code):
                self.assertNotIn(RULE,[c['rule'] for c in self.norm(source,code)['changes']])

    def test_registered_inline_children_are_paired_by_source_graph_not_identifier_name(self):
        r=self.norm(CHILD_SOURCE,CHILD_TARGET)
        self.assertEqual(sum(c['rule']==RULE for c in r['changes']),2,r['changes'])
        self.assertNotIn('methods:',r['code'])
        unknown=CHILD_TARGET.replace("'child-count':Child","'unknown':Child")
        r=self.norm(CHILD_SOURCE,unknown)
        self.assertEqual(sum(c['rule']==RULE for c in r['changes']),1)
        self.assertIn("methods:{bump(){this.data.set('count',this.data.get('count')+2)}}",r['code'])

    def test_actual_parent_and_child_clicks_keep_their_own_state(self):
        r=self.norm(CHILD_SOURCE,CHILD_TARGET)
        self.assertEqual(sum(c['rule']==RULE for c in r['changes']),2)
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(CHILD_SOURCE,r['code'],{},[
            {'name':'parent','type':'click','selector':'#parent'},
            {'name':'child','type':'click','selector':'#child'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['san']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])


if __name__=='__main__':unittest.main()
