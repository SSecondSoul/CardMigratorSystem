"""Source-owned loop aliases keep their missing one-way select value binding."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom,compare_control_state

SOURCE='''<template><main><div v-for="row in rows" :key="row.id"><select :value="row.mode" @change="choose(row.id,$event)"><option v-for="choice in choices" :key="choice" :value="choice">{{choice}}</option></select></div><button @click="reset">reset</button></main></template><script>module.exports={data(){return {rows:[{id:1,mode:'trim'},{id:2,mode:'upper'}],choices:['none','trim','upper']}},methods:{choose(id,event){this.rows=this.rows.map(row=>row.id===id?Object.assign({},row,{mode:event.target.value}):row)},reset(){this.rows=this.rows.map(row=>Object.assign({},row,{mode:'none'}))}}}</script>'''
TARGET='''<template><main><div s-for="row in rows trackby row.id"><select on-change="choose(row.id,$event)"><option s-for="choice in choices trackby choice" value="{{choice}}">{{choice}}</option></select></div><button on-click="reset">reset</button></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,mode:'trim'},{id:2,mode:'upper'}],choices:['none','trim','upper']}},choose(id,event){this.data.set('rows',this.data.get('rows').map(row=>row.id===id?Object.assign({},row,{mode:event.target.value}):row))},reset(){this.data.set('rows',this.data.get('rows').map(row=>Object.assign({},row,{mode:'none'})))}})</script>'''


class MissingLoopSelectBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_only_missing_source_member_value_is_added_without_two_way_binding(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn('source_owned_missing_native_select_value_v7',str(r['changes']))
        self.assertIn('value="{{row.mode}}"',r['code'])
        self.assertNotIn('{=row.mode=}',r['code'])
        self.assertEqual(target_syntax(self.settings,SOURCE,r['code'],normalize=True)['code'],r['code'])

    def test_conflicting_value_unknown_loop_or_custom_native_tag_is_not_overwritten(self):
        for source,code in [(SOURCE,TARGET.replace('<select ','<select value="{{other}}" ')),
            (SOURCE,TARGET.replace('row in rows','other in rows')),
            (SOURCE.replace('methods:{','components:{select:Unknown},methods:{'),TARGET),
            (SOURCE.replace(':value="row.mode"','v-bind="attrs"'),TARGET)]:
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertNotIn('source_owned_missing_native_select_value_v7',str(r['changes']))

    def test_real_browser_initial_selection_and_source_state_updates_match(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn('value="{{row.mode}}"',r['code'])
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'reset','type':'click','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])
            self.assertTrue(compare_control_state(a['styles'],b['styles'])['equal'],a['name'])


if __name__=='__main__':unittest.main()
