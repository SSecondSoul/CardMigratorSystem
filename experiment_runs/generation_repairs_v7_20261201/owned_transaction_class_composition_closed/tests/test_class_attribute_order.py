"""Emit Vue's observable class order rather than waiving raw DOM changes."""
import unittest
from test_modular_system import PROJECT
from test_class_template_reads_production_v21 import production_propose
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


class ClassAttributeOrderTests(unittest.TestCase):
    def test_both_attribute_orders_keep_exact_native_class_bytes_on_each_branch(self):
        for attributes,active in [(":class=\"{active:on}\" class=\"base\"",'active base'),
                                  ("class=\"base\" :class=\"{active:on}\"",'base active')]:
            with self.subTest(attributes=attributes):
                source='<template><main><button @click="toggle">toggle</button><p '+attributes+'>text</p></main></template><script>module.exports={data(){return {on:true}},methods:{toggle(){this.on=!this.on}}}</script>'
                target='<template><main><button on-click="toggle">toggle</button><p class="{{on?\'base active\':\'base\'}}">text</p></main></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {on:true}},toggle(){this.data.set("on",!this.data.get("on"))}})</script>'
                result=production_propose(source,target)
                settings=load_settings(project_root=PROJECT,environ={})
                raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,result['code'],{},[
                    {'name':'inactive','type':'click','selector':'button'}])
                for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
                for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
                    self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
                self.assertIn('class='+active,str(raw['san']['snapshots'][0]['dom']))

    def test_different_conditions_or_unknown_tokens_do_not_gain_an_order_only_waiver(self):
        source='<template><p :class="{active:on}" class="base">text</p></template><script>module.exports={data(){return {on:true,other:true}}}</script>'
        target='<template><p class="{{other?\'base alien\':\'base\'}}">text</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {on:true,other:true}}})</script>'
        result=production_propose(source,target)
        self.assertEqual(result['code'],target)


if __name__=='__main__':unittest.main()
