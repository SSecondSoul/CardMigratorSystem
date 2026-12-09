"""Source-owned child lifecycle hooks misplaced inside Vue methods wrappers."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><size-card/></main></template><script>const Child={template:`<b>{{width}}</b>`,data(){return {width:0}},mounted(){this.updateWidth()},beforeDestroy(){this.release()},methods:{updateWidth(){this.width=3},release(){this.width=0}}};module.exports={components:{SizeCard:Child}}</script>'''
TARGET='''<template><main><size-card/></main></template><script>const san=require('san');const Child=san.defineComponent({template:`<b>{{width}}</b>`,initData(){return {width:0}},methods:{updateWidth(){this.data.set('width',3)},release(){this.data.set('width',0)},attached(){this.updateWidth()},disposed(){this.release()}}});module.exports=san.defineComponent({components:{'size-card':Child}})</script>'''
RULE='source_owned_vue_methods_wrapper_v17'


class WrapperLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_declared_child_methods_and_corresponding_lifecycle_are_lifted_together(self):
        for old,new in [('SizeCard','SizeCard'),('SizeCard','DimensionView')]:
            source=SOURCE.replace(old,new).replace('size-card','dimension-view') if old!=new else SOURCE
            code=TARGET.replace('size-card','dimension-view') if old!=new else TARGET
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertIn(RULE,str(r['changes']))
            self.assertNotIn('methods:{',r['code'])
            self.assertIn("updateWidth(){this.data.set('width',3)}",r['code'])
            self.assertIn('attached(){this.updateWidth()}',r['code'])
            self.assertEqual(target_syntax(self.settings,source,r['code'],normalize=True)['code'],r['code'])

    def test_unknown_hook_duplicate_slot_and_source_receiver_mismatch_are_not_lifted(self):
        for source,code in [(SOURCE,TARGET.replace('disposed(){','detached(){')),
            (SOURCE,TARGET.replace('methods:{','attached(){},methods:{')),
            (SOURCE.replace('mounted(){','mounted(arg){'),TARGET),
            (SOURCE,TARGET.replace('attached(){','attached(arg){')),
            (SOURCE,TARGET.replace('methods:{','methods:{extra(){},')),
            (SOURCE.replace('data(){','mixins:[],data(){'),TARGET)]:
            with self.subTest(source=source,code=code):
                self.assertNotIn(RULE,str(target_syntax(self.settings,source,code,normalize=True)['changes']))

    def test_browser_child_hook_executes_after_lifting(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn(RULE,str(r['changes']))
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'],raw.get('comparison_policy'))['metric']['distance'],0)


if __name__=='__main__':unittest.main()
