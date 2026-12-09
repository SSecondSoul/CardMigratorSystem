"""Prop-dependent source data with no generated initialization hook."""
import unittest
from test_semantic_comparison_v1 import inspect
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE = '''<template><main><b>{{size}}</b><i>{{rows[0].name}}</i></main></template><script>
module.exports={props:{initial:{type:Array,default:()=>[]}},data(){return {rows:this.initial.length?this.initial.slice():[{name:'fallback'}]}},computed:{size(){return this.rows.length}}}</script>'''
TARGET = '''<template><main><b>{{size}}</b><i>{{rows[0].name}}</i></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {initial:[],rows:this.initial&&this.initial.length?this.initial.slice():[{name:'fallback'}]}},computed:{size(){return this.data.get('rows').length}}})</script>'''


class MissingInitCloneTests(unittest.TestCase):
    def test_pure_source_conditional_clone_gets_bootstrap_and_exact_initializer(self):
        result = inspect(SOURCE,TARGET,True)
        self.assertIn('restored_source_pure_prop_data_initialization_phase',result['changes'])
        self.assertIn('inited()',result['code'])
        self.assertNotIn('this.initial',result['code'])
        self.assertEqual(inspect(SOURCE,result['code'],True)['code'],result['code'])

    def test_unmodeled_target_initializer_effect_is_not_discarded(self):
        code = TARGET.replace('rows:this.initial&&', 'rows:outside()&&this.initial&&')
        self.assertNotIn('restored_source_pure_prop_data_initialization_phase',inspect(SOURCE,code,True)['changes'])

    def test_unknown_instance_reads_and_source_observers_are_not_inferred(self):
        for source,code in [(SOURCE,TARGET.replace('this.initial','this.unknown')),
            (SOURCE.replace('computed:', 'watch:{initial(){this.observe()}},computed:'),TARGET),
            (SOURCE,TARGET.replace('initData(){','created(){this.fire("early")},initData(){'))]:
            self.assertNotIn('restored_source_pure_prop_data_initialization_phase',inspect(source,code,True)['changes'])

    def test_real_browser_default_and_nondefault_props_use_source_clone(self):
        settings=load_settings(project_root=PROJECT,environ={})
        result=inspect(SOURCE,TARGET,True)
        self.assertIn('restored_source_pure_prop_data_initialization_phase',result['changes'])
        for props in [{},{'initial':[{'name':'provided'}]}]:
            raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],props,[])
            self.assertEqual(raw['status'],'completed')
            self.assertEqual(raw['san']['errors'],[])
            self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'],raw.get('comparison_policy'))['metric']['distance'],0,props)


if __name__=='__main__':unittest.main()
