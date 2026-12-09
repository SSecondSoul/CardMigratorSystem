"""Quoted lookup keys and expanded readonly render signatures are not errors."""
import unittest
from test_render_alias_composition_v7 import dependencies
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><b>{{label()}}</b><button @click="next">next</button></main></template><script>module.exports={data(){return {phase:'draft'}},methods:{label(){return {draft:'Draft',live:'Live'}[this.phase]},next(){this.phase='live'}}}</script>'''
TARGET='''<template><main><b>{{label(phase)}}</b><button on-click="next">next</button></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {phase:'draft'}},label(phase){return {'draft':'Draft','live':'Live'}[phase]},next(){this.data.set('phase','live')}})</script>'''


class LiteralRenderGraphTests(unittest.TestCase):
    def test_literal_keys_preserve_lookup_and_public_signature(self):
        result=dependencies(SOURCE,TARGET)
        self.assertIn('public_signature_restored',str(result['proofs']))
        self.assertIn('__sourceDependency_label',result['code'])
        self.assertIn('label(){return',result['code'])
        self.assertEqual(dependencies(SOURCE,result['code'])['code'],result['code'])

    def test_wrong_lookup_value_prototype_and_script_callers_are_not_equivalent(self):
        for source,code in [(SOURCE,TARGET.replace("'Live'","'Wrong'")),
            (SOURCE.replace("draft:'Draft'","__proto__:'Draft'"),TARGET),
            (SOURCE,TARGET.replace("next(){",'other(){return this.label()},next(){'))]:
            result=dependencies(source,code)
            self.assertNotIn('public_signature_restored',str(result['proofs']))
            self.assertTrue(result['findings'])

    def test_real_browser_reactive_lookup_after_state_change(self):
        r=dependencies(SOURCE,TARGET)
        self.assertIn('__sourceDependency_label',r['code'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[{'type':'click','name':'next','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0)


if __name__=='__main__':unittest.main()
