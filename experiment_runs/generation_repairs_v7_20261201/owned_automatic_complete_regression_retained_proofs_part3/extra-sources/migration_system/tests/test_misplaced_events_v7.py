"""Recover source-owned descendant events from a duplicate ancestor group."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><nav><button @click="first">A</button><button @click="second">B</button></nav><b>{{value}}</b></main></template><script>module.exports={data(){return {value:0}},methods:{first(){this.value=1},second(){this.value=2}}}</script>'''
TARGET='''<template><main on-click="first" on-click="second"><nav><button>A</button><button>B</button></nav><b>{{value}}</b></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {value:0}},first(){this.data.set('value',1)},second(){this.data.set('value',2)}})</script>'''


class MisplacedEventTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_duplicate_ancestor_events_move_only_to_exact_source_destinations(self):
        for word in ['first','alpha']:
            r=target_syntax(self.settings,SOURCE.replace('first',word),TARGET.replace('first',word),normalize=True)
            self.assertEqual(r['after']['status'],'pass',r)
            self.assertNotIn('<main on-click=',r['code'])
            self.assertIn('<button on-click="'+word+'">A',r['code'])
            self.assertEqual(target_syntax(self.settings,SOURCE.replace('first',word),r['code'],normalize=True)['code'],r['code'])

    def test_conflicting_destination_source_listener_or_unknown_handler_is_not_moved(self):
        for source,code in [(SOURCE,TARGET.replace('<button>A','<button on-click="second">A')),
            (SOURCE.replace('<main>','<main @click="first">'),TARGET),
            (SOURCE,TARGET.replace('on-click="first"','on-click="outside"')),
            (SOURCE.replace('<main>','<main v-on="listeners">'),TARGET)]:
            r=target_syntax(self.settings,source,code,normalize=True)
            self.assertNotIn('source_owned_misplaced_event_group_v7',str(r['changes']))

    def test_real_browser_clicks_use_separate_handlers_without_bubbling_double_fire(self):
        r=target_syntax(self.settings,SOURCE,TARGET,normalize=True)
        self.assertEqual(r['after']['status'],'pass')
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},[
            {'type':'click','name':'a','selector':'button:first-child'},
            {'type':'click','name':'b','selector':'button:last-child'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
