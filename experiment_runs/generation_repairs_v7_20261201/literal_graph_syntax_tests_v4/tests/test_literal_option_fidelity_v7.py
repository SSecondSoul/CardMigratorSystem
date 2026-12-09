"""Restore missing-attribute semantics, not just equivalent option.value."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom,compare_control_state

SOURCE='''<template><main><select :value="choice"><option>one</option><option>two</option></select><button @click="next">next</button></main></template><script>module.exports={data(){return {choice:'one'}},methods:{next(){this.choice='two'}}}</script>'''
TARGET='''<template><main><select value="{{choice}}"><option value="one">one</option><option value="two">two</option></select><button on-click="next">next</button></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {choice:'one'}},next(){this.data.set('choice','two')}})</script>'''


class LiteralOptionFidelityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_redundant_literal_option_value_removed_only_for_identical_source_text(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn('<option >one</option>',r['code'])
        self.assertNotIn('<option value=',r['code'])

    def test_different_value_or_explicit_source_value_is_retained(self):
        for source,code in [(SOURCE,TARGET.replace('value="one"','value="other"')),
            (SOURCE.replace('<option>one','<option value="one">one'),TARGET)]:
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertIn('<option value=',r['code'])

    def test_real_browser_dom_and_selection_match_after_state_change(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[{'name':'next','type':'click','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])
            self.assertTrue(compare_control_state(a['styles'],b['styles'])['equal'])

    def test_exact_previous_sync_helper_is_upgraded_but_business_tampering_is_not(self):
        code=target_syntax(self.settings,SOURCE,TARGET,normalize=True)['code']
        start=code.index('__migrationSyncSelectValues()')
        end=code.index('attached()',start)
        previous=code[:start]+'''__migrationSyncSelectValues(){const node0=this.ref("__migrationNativeSelect0");if(node0)node0.value=this.data.get("choice")==null?"":this.data.get("choice");},'''+code[end:]
        fixed=target_syntax(self.settings,SOURCE,previous,normalize=True)['code']
        self.assertIn('removeAttribute("value")',fixed)
        self.assertEqual(target_syntax(self.settings,SOURCE,fixed,normalize=True)['code'],fixed)
        changed=previous.replace('node0.value=','node0.className=')
        refused=target_syntax(self.settings,SOURCE,changed,normalize=True)['code']
        self.assertIn('node0.className=',refused)
        self.assertNotIn('removeAttribute(',refused)


if __name__=='__main__':unittest.main()
