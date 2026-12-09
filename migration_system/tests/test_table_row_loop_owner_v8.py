"""A generated row loop must not duplicate its table section instead."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><table><tbody><tr v-for="item in rows" :key="item.id" :class="{bad:item.bad}"><td>{{item.name}}</td><td><button @click="erase(item.id)">erase</button></td></tr></tbody></table></main></template><script>module.exports={data(){return {rows:[{id:1,name:'a',bad:false},{id:2,name:'b',bad:true}]}},methods:{erase(id){this.rows=this.rows.filter(item=>item.id!==id)}}}</script>'''
TARGET='''<template><main><table><tbody s-for="item in rows trackby item.id" class="{{item.bad?'bad':''}}"><tr><td>{{item.name}}</td><td><button on-click="erase(item.id)">erase</button></td></tr></tbody></table></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,name:'a',bad:false},{id:2,name:'b',bad:true}]}},erase(id){this.data.set('rows',this.data.get('rows').filter(item=>item.id!==id))}})</script>'''
RULE='source_owned_table_row_loop_carrier_v8'


class TableRowLoopOwnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_loop_key_and_row_attributes_are_physically_moved_not_projected(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn(RULE,str(r['changes']))
        self.assertRegex(r['code'],r'<tbody\s*><tr\s+s-for=')
        self.assertIn('s-for="item in rows trackby item.id"',r['code'])
        self.assertEqual(target_syntax(self.settings,SOURCE,r['code'],normalize=True)['code'],r['code'])

    def test_unknown_attributes_conflicting_keys_extra_children_and_scopes_are_refused(self):
        for code in [TARGET.replace('trackby item.id','trackby item.name'),
            TARGET.replace('<tbody s-for','<tbody on-click="other" s-for'),
            TARGET.replace('<tr>','<tr class="other">'),
            TARGET.replace('</tr></tbody>','</tr><tr><td>extra</td></tr></tbody>'),
            TARGET.replace('item in rows','item in otherRows'),
            TARGET.replace('<table>','<table s-if="visible">')]:
            self.assertNotIn(RULE,str(target_syntax(self.settings,SOURCE,code,normalize=True)['changes']),code)

    def test_browser_retains_one_section_row_class_and_event_alias_after_update(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn(RULE,str(r['changes']))
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'remove-first','type':'click','selector':'tr:first-of-type button'}])
        def walk(n):
            yield n
            for c in n.get('children',[]):yield from walk(c)
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            frames=[list(walk(s['dom'])) for s in raw[side]['snapshots']]
            self.assertEqual([sum(n.get('tag')=='tbody' for n in f) for f in frames],[1,1])
            self.assertEqual([sum(n.get('tag')=='tr' for n in f) for f in frames],[2,1])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0)


if __name__=='__main__':unittest.main()
