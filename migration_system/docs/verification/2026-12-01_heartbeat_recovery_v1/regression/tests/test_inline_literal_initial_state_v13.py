"""Registered child state defaults are not parent-only or name-specific."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile

SOURCE='''<template><main><plot-panel/></main></template><script>
const PlotPanel={template:`<svg :viewBox="'0 0 '+width+' 20'"><text>{{label}}</text></svg>`,
data(){return {width:600,label:'ready'}}};export default {components:{PlotPanel}}</script>'''
TARGET='''<template><main><plot-panel/></main></template><script>const san=require('san');
const Plot=san.defineComponent({template:`<svg viewBox="0 0 {{width}} 20"><text>{{label}}</text></svg>`});
module.exports=san.defineComponent({components:{'plot-panel':Plot}})</script>'''
RULE='source_registered_child_literal_initial_state_v1'


class InlineLiteralInitialStateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source=SOURCE,code=TARGET):
        return target_syntax(self.settings,source,code,normalize=True)

    def test_source_registered_missing_factory_is_restored_and_idempotent(self):
        result=self.norm()
        self.assertEqual(sum(c['rule']==RULE for c in result['changes']),1)
        self.assertIn('width: 600',result['code'])
        self.assertEqual(self.norm(SOURCE,result['code'])['changes'],[])
        renamed=self.norm(SOURCE.replace('PlotPanel','GaugePanel').replace('plot-panel','gauge-panel'),
            TARGET.replace('plot-panel','gauge-panel').replace('Plot','Gauge'))
        self.assertTrue(any(c['rule']==RULE for c in renamed['changes']))

    def test_partial_factory_only_adds_missing_fields_not_overriding_existing_values(self):
        code=TARGET.replace('template:`','initData(){return {width:17,extra:true}},template:`')
        r=self.norm(SOURCE,code)
        self.assertIn('width: 17',r['code'])
        self.assertIn('extra: true',r['code'])
        self.assertIn("label: 'ready'",r['code'])

    def test_effectful_ambiguous_or_runtime_colliding_factories_are_not_proofs(self):
        for source,code in (
            (SOURCE.replace('width:600','width:measure()'),TARGET),
            (SOURCE.replace('width:600','width:this.size'),TARGET),
            (SOURCE.replace('width:600','...state,width:600'),TARGET),
            (SOURCE.replace('width:600','width:3,width:600'),TARGET),
            (SOURCE.replace('width:600','data:600'),TARGET),
            (SOURCE.replace('data(){','created(){sideEffect()},data(){'),TARGET),
            (SOURCE.replace('data(){',"props:['width'],data(){"),TARGET),
            (SOURCE,TARGET.replace('template:`','initData(){sideEffect();return {}},template:`')),
            (SOURCE,TARGET.replace('template:`','initData(){return {...other}},template:`')),
            (SOURCE,TARGET.replace("'plot-panel':Plot","'other-panel':Plot")),
            (SOURCE,TARGET.replace("const san=require('san')","const san=unknown")),
        ):
            with self.subTest(source=source,code=code):
                self.assertFalse(any(c['rule']==RULE for c in self.norm(source,code)['changes']))

    def test_fresh_object_defaults_and_browser_svg_warning_recover(self):
        browser=BrowserEvaluator(self.settings,profile(self.settings))
        before=browser.evaluate(SOURCE,TARGET,{},[])
        r=self.norm();after=browser.evaluate(SOURCE,r['code'],{},[])
        self.assertTrue(before['san']['warnings'])
        self.assertFalse(after['san']['warnings'],after['san']['warnings'])
        self.assertFalse(after['san']['errors'],after['san']['errors'])
        self.assertEqual(after['vue']['snapshots'][0]['dom'],after['san']['snapshots'][0]['dom'])


if __name__=='__main__':unittest.main()
