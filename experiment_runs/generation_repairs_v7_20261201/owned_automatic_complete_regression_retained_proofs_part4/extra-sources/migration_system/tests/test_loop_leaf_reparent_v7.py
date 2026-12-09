"""A source-owned action leaf must remain inside its repeated native owner."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><div class="list"><button v-for="row in rows" :key="row.id" @click="choose(row.id)">{{row.label}}<i @click.stop="erase(row.id)">×</i></button></div><b>{{selected}}</b></main></template><script>module.exports={data(){return {rows:[{id:1,label:'a'},{id:2,label:'b'}],selected:0}},methods:{choose(id){this.selected=id},erase(id){this.rows=this.rows.filter(row=>row.id!==id)}}}</script>'''
TARGET='''<template><main><div class="list"><button s-for="row in rows trackby row.id" on-click="choose(row.id)">{{row.label}}</button><i on-click="erase(row.id)">×</i></div><b>{{selected}}</b></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,label:'a'},{id:2,label:'b'}],selected:0}},choose(id){this.data.set('selected',id)},erase(id){this.data.set('rows',this.data.get('rows').filter(row=>row.id!==id))}})</script>'''
RULE='source_owned_loop_action_leaf_reparent_v7'
# Keep the action icon away from the button's centre: page.click(button) clicks
# its centre, which otherwise hits the icon in this deliberately tiny fixture.
HIT_TARGET_STYLE='<style>button{width:180px;text-align:left}i{float:right}</style>'


class LoopLeafReparentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_source_loop_owner_key_payload_and_complete_remaining_text_must_match(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn(RULE,str(r['changes']))
        self.assertIn('on-click="stop:erase(row.id)"',r['code'])
        self.assertIn('</i></button>',r['code'])
        self.assertEqual(target_syntax(self.settings,SOURCE,r['code'],normalize=True)['code'],r['code'])

    def test_conflicting_loop_text_payload_or_extra_sibling_is_not_moved(self):
        for code in [TARGET.replace('erase(row.id)"','erase(row.other)"'),TARGET.replace('trackby row.id','trackby row.label'),
            TARGET.replace('>×</i>','>?</i>'),TARGET.replace('{{row.label}}</button>','{{row.other}}</button>'),
            TARGET.replace('</i></div>','</i><i on-click="erase(row.id)">×</i></div>'),
            TARGET.replace('row in rows','row in otherRows')]:
            self.assertNotIn(RULE,str(target_syntax(self.settings,SOURCE,code,normalize=True)['changes']))

    def test_real_click_removes_only_its_row_without_triggering_owner_choice(self):
        source=SOURCE+HIT_TARGET_STYLE
        r=target_syntax(self.settings,source,TARGET+HIT_TARGET_STYLE,normalize=True)
        self.assertIn(RULE,str(r['changes']))
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(source,r['code'],{},[
            {'name':'erase-first','type':'click','selector':'i:first-of-type'},
            {'name':'choose-remaining','type':'click','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(raw['vue']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        def walk(node):
            yield node
            for child in node.get('children',[]):yield from walk(child)
        for side in ('vue','san'):
            frames=[list(walk(frame['dom'])) for frame in raw[side]['snapshots']]
            self.assertEqual([sum(n.get('tag')=='button' for n in frame) for frame in frames],[2,1,1])
            self.assertEqual([next(n for n in frame if n.get('tag')=='b')['children'][0]['label'] for frame in frames],
                ['#text:0','#text:0','#text:2'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
