"""Trim finite source-owned class helper results without guessing dynamic types."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><article v-for="row in rows" :key="row.id" :class="'lane ' + laneClass(row)">{{row.percent}}</article><button @click="change">change</button></main></template><script>module.exports={data(){return {rows:[{id:1,percent:10}]}},methods:{laneClass(row){return row.percent>100?'over':row.percent>80?'near':''},change(){this.rows=[{id:1,percent:90}]}}}</script>'''
TARGET='''<template><main><article s-for="row in rows trackby row.id" class="{{'lane ' + laneClass(row)}}">{{row.percent}}</article><button on-click="change">change</button></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,percent:10}]}},laneClass(item){return item.percent>100?"over":item.percent>80?"near":""},change(){this.data.set('rows',[{id:1,percent:90}])}})</script>'''
RULE='source_finite_class_serialization_v19'


class FiniteClassMethodValuesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_equal_parameter_only_class_helper_is_expanded_and_trimmed(self):
        for before,after in [('laneClass','laneClass'),('laneClass','statusClass')]:
            source=SOURCE.replace(before,after);target=TARGET.replace(before,after)
            result=target_syntax(self.settings,source,target,normalize=True)
            self.assertIn(RULE,str(result['changes']))
            self.assertNotIn("'lane ' + "+after+'(row)',result['code'].split('</template>')[0])
            self.assertIn(after+'(item)',result['code'])
            self.assertEqual(target_syntax(self.settings,source,result['code'],normalize=True)['code'],result['code'])

    def test_changed_captured_mutated_or_effectful_helper_and_operand_are_not_guessed(self):
        for source,target in [(SOURCE,TARGET.replace('item.percent>100','item.percent>99')),
            (SOURCE.replace('return row.percent','this.count++;return row.percent'),TARGET),
            (SOURCE,TARGET.replace('laneClass(item){return','laneClass(item){this.fire("side-effect");return')),
            (SOURCE.replace('laneClass(row)','laneClass(current())',1),TARGET.replace('laneClass(row)','laneClass(current())',1)),
            (SOURCE,TARGET.replace('change(){','attached(){this.laneClass=()=>"wrong"},change(){'))]:
            self.assertNotIn(RULE,str(target_syntax(self.settings,source,target,normalize=True)['changes']))

    def test_browser_class_bytes_and_reactive_updates_match_source(self):
        result=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn(RULE,str(result['changes']))
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,result['code'],{},[
            {'name':'change','type':'click','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
