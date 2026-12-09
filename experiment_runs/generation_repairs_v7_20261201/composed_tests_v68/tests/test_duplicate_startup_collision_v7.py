"""A generated business initData must not overwrite San's state factory."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><b>{{value}}</b></template><script>module.exports={data(){return {value:0}},mounted(){this.initData()},methods:{initData(){this.initialize()},initialize(){this.value=1}}}</script>'''
TARGET='''<template><b>{{value}}</b></template><script>const san=require('san');const Child=san.defineComponent({initData(){return {untouched:9}}});module.exports=san.defineComponent({initData(){return {value:0}},attached(){this.initData()},initData(){this.initialize()},initialize(){this.data.set('value',1)}})</script>'''


class DuplicateStartupCollisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_duplicate_parent_business_wrapper_is_renamed_and_factory_child_preserved(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn('initDataImpl',r['code'])
        self.assertIn('return {untouched:9}',r['code'])
        self.assertIn('return {value:0}',r['code'])
        self.assertNotIn('attached(){this.initData()}',r['code'])
        self.assertEqual(target_syntax(self.settings,SOURCE,r['code'],normalize=True)['code'],r['code'])

    def test_unknown_business_effect_or_additional_source_call_is_not_overwritten(self):
        for source,code in [(SOURCE,TARGET.replace('initData(){this.initialize()}','initData(){this.initialize();this.fire("extra")}')),
            (SOURCE.replace('methods:{','methods:{other(){this.initData()},'),TARGET),
            (SOURCE,TARGET.replace('const san=','const module={};const san='))]:
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertNotIn('initDataImpl',r['code'])

    def test_real_browser_state_exists_before_business_startup(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn('initDataImpl',r['code'])
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'],raw.get('comparison_policy'))['metric']['distance'],0)

    def test_missing_or_differing_startup_hook_is_preserved_for_following_semantic_checks(self):
        for hook in ["attached(){this.fire('extra')}","attached(){this.initData();this.fire('extra')}"]:
            r=target_syntax(self.settings,SOURCE,TARGET.replace('attached(){this.initData()}',hook),normalize=True)
            self.assertIn('initDataImpl',r['code'])
            self.assertIn(hook.replace('this.initData()','this.initDataImpl()'),r['code'])
            self.assertIn('return {value:0}',r['code'])


if __name__=='__main__':unittest.main()
