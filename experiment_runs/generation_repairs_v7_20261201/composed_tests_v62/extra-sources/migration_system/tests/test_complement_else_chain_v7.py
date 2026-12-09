"""Recover source branch ownership before downstream member/property repairs."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><p v-if="loading">busy</p><section v-else>ready</section><button @click="toggle">toggle</button></main></template><script>module.exports={data(){return {loading:false,other:false}},methods:{toggle(){this.loading=!this.loading}}}</script>'''
TARGET='''<template><main><p s-if="loading">busy</p><section s-if="{{!loading}}">ready</section><button on-click="toggle">toggle</button></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {loading:false,other:false}},toggle(){this.data.set('loading',!this.data.get('loading'))}})</script>'''
RULE='source_owned_complement_else_chain_v7'


class ComplementElseChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_source_else_and_exact_preceding_condition_are_required(self):
        for code in [TARGET,TARGET.replace('{{!loading}}','!loading')]:
            r=target_syntax(self.settings,SOURCE,code,normalize=True)
            self.assertIn(RULE,str(r['changes']))
            self.assertIn('<section s-else>',r['code'])
            self.assertEqual(target_syntax(self.settings,SOURCE,r['code'],normalize=True)['code'],r['code'])
        for source,code in [(SOURCE.replace('v-else','v-if="!loading"'),TARGET),
            (SOURCE,TARGET.replace('<p s-if="loading"','<p s-if="other"')),
            (SOURCE,TARGET.replace('{{!loading}}','{{!other}}')),
            (SOURCE,TARGET.replace('<section s-if=','<section s-for="row in rows" s-if='))]:
            self.assertNotIn(RULE,str(target_syntax(self.settings,source,code,normalize=True)['changes']))

    def test_inline_registered_child_is_repaired_without_replacing_other_markup(self):
        source='''<template><label-box/></template><script>const Child={template:`<main><p v-if="loading">busy</p><section v-else>ready</section></main>`,data(){return {loading:false}}};module.exports={components:{LabelBox:Child}}</script>'''
        target='''<template><label-box/></template><script>const san=require('san');const Child=san.defineComponent({template:`<main><p s-if="loading">busy</p><section s-if="{{!loading}}">ready</section></main>`,initData(){return {loading:false}}});module.exports=san.defineComponent({components:{'label-box':Child}})</script>'''
        r=target_syntax(self.settings,source,target,normalize=True)
        self.assertIn(RULE,str(r['changes']))
        self.assertIn('<section s-else>ready</section>',r['code'])
        self.assertIn('<template><label-box/></template>',r['code'])

    def test_default_and_both_toggle_directions_match_source_dom(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertIn(RULE,str(r['changes']))
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'busy','type':'click','selector':'button'},{'name':'ready','type':'click','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
