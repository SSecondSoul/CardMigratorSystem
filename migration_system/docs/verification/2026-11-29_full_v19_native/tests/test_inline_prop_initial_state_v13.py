"""Exact shallow prop copies run before first rendering, not inside initData."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile

SOURCE='''<template><main><edit-panel :settings="settings"/><b>{{settings.title}}</b></main></template><script>
const EditPanel={props:['settings'],template:`<section><i>{{draft.title}}</i><button @click="edit">edit</button></section>`,
data(){return {draft:{...this.settings}}},methods:{edit(){this.draft.title='changed'}}};
export default {components:{EditPanel},data(){return {settings:{title:'original'}}}}</script>'''
TARGET='''<template><main><edit-panel settings="{{settings}}"/><b>{{settings.title}}</b></main></template><script>
const san=require('san');const Edit=san.defineComponent({dataTypes:{settings:san.DataTypes.object},
template:`<section><i>{{draft.title}}</i><button on-click="edit">edit</button></section>`,
initData(){return {draft:this.data.get('settings')}},edit(){this.data.set('draft.title','changed')}});
module.exports=san.defineComponent({components:{'edit-panel':Edit},initData(){return {settings:{title:'original'}}}})</script>'''
RULE='source_registered_child_shallow_prop_initialization_v1'


class InlinePropInitialStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source=SOURCE,code=TARGET):return target_syntax(self.settings,source,code,normalize=True)

    def test_initial_prop_copy_not_alias_is_restored_before_render(self):
        r=self.norm()
        self.assertTrue(any(c['rule']==RULE for c in r['changes']))
        self.assertIn('...this.data.get("settings")',r['code'])
        self.assertIn('draft: {}',r['code'])
        self.assertEqual(self.norm(SOURCE,r['code'])['changes'],[])
        trailing=self.norm(SOURCE,TARGET.replace("this.data.set('draft.title','changed')}})","this.data.set('draft.title','changed')},})"))
        self.assertEqual(trailing['after']['status'],'pass')

    def test_existing_computed_hooks_callbacks_and_non_source_expressions_are_not_erased(self):
        for source,code in (
            (SOURCE,TARGET.replace('edit(){','inited(){sideEffect()},edit(){')),
            (SOURCE,TARGET.replace('edit(){','computed:{x(){return this.data.get("draft.title")}},edit(){')),
            (SOURCE.replace('methods:{','computed:{x(){return this.draft.title}},methods:{'),TARGET),
            (SOURCE.replace('data(){return {draft:',"watch:{settings(){sideEffect()}},data(){return {draft:"),TARGET),
            (SOURCE,TARGET.replace("draft:this.data.get('settings')","draft:unknown()")),
            (SOURCE.replace('...this.settings','...this.settings,extra:1'),TARGET),
            (SOURCE.replace("props:['settings']","props:['settings','settings']"),TARGET),
        ):
            with self.subTest(source=source,code=code):
                self.assertFalse(any(c['rule']==RULE for c in self.norm(source,code)['changes']))

    def test_real_browser_initial_render_and_edit_do_not_mutate_parent_prop(self):
        r=self.norm();browser=BrowserEvaluator(self.settings,profile(self.settings))
        before=browser.evaluate(SOURCE,TARGET,{},[])
        self.assertTrue(before['san']['errors'])
        after=browser.evaluate(SOURCE,r['code'],{},[{'name':'edit','type':'click','selector':'button'}])
        self.assertFalse(after['san']['errors'],after['san']['errors'])
        self.assertFalse(after['san']['warnings'],after['san']['warnings'])
        for a,b in zip(after['vue']['snapshots'],after['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])


if __name__=='__main__':unittest.main()
