"""Source attribute ordering also applies when repairing ignored s-class."""
import unittest
from test_modular_system import PROJECT
from test_class_template_reads_production_v21 import production_propose
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


class ClassMergeOrderReentryTests(unittest.TestCase):
    def test_exact_old_recursive_helper_can_upgrade_but_a_modified_body_cannot(self):
        source='<template><p :class="[parts]" class="base">text</p></template><script>module.exports={data(){return {parts:["active"]}}}</script>'
        target='<template><p s-class="{{[parts]}}" class="base">text</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {parts:["active"]}}})</script>'
        fixed=production_propose(source,target)['code']
        old=fixed.replace('normalize([value,"base"])','normalize(["base",value])')
        self.assertNotEqual(old,fixed,'a real old merge order must be represented')
        readonly=production_propose(source,old,repair=False)
        self.assertEqual(readonly['code'],old)
        self.assertTrue(readonly['findings'])
        self.assertEqual(production_propose(source,old)['code'],fixed)
        altered=old.replace('return res.trim();','return res;')
        self.assertNotEqual(altered,old)
        self.assertEqual(production_propose(source,altered)['code'],altered)

    def test_finite_and_recursive_ignored_classes_keep_dynamic_before_static(self):
        for expression in ("[on?'active':'']",'[parts]'):
            with self.subTest(expression=expression):
                source='<template><main><button @click="toggle">toggle</button><p :class="'+expression+'" class="base">text</p></main></template><script>module.exports={data(){return {on:true,parts:["active"]}},methods:{toggle(){this.on=!this.on;this.parts=[]}}}</script>'
                target='<template><main><button on-click="toggle">toggle</button><p s-class="{{'+expression+'}}" class="base">text</p></main></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {on:true,parts:["active"]}},toggle(){this.data.set("on",!this.data.get("on"));this.data.set("parts",[])}})</script>'
                result=production_propose(source,target)
                settings=load_settings(project_root=PROJECT,environ={})
                raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,result['code'],{},[
                    {'name':'inactive','type':'click','selector':'button'}])
                for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
                for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
                    self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
                self.assertIn('class=active base',str(raw['san']['snapshots'][0]['dom']))
                self.assertEqual(production_propose(source,result['code'])['code'],result['code'])


if __name__=='__main__':unittest.main()
