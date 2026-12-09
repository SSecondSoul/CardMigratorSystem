"""One-way select values are native DOM properties after options attach."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile


def pair(root=False):
    element='<select :value="choice" @change="change($event)"><option value="0">manual</option><option value="60">minute</option></select>'
    native='<select value="{{choice}}" on-change="change($event)"><option value="0">manual</option><option value="60">minute</option></select>'
    source='<template>'+(element if root else '<main><button @click="toggle">toggle</button>'+element+'</main>')+'</template><script>module.exports={data(){return {choice:60}},methods:{toggle(){this.choice=this.choice===60?0:60},change(event){this.choice=Number(event.target.value)}}}</script>'
    target='<template>'+(native if root else '<main><button on-click="toggle">toggle</button>'+native+'</main>')+'</template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {choice:60}},toggle(){this.data.set("choice",this.data.get("choice")===60?0:60)},change(event){this.data.set("choice",Number(event.target.value))}})</script>'
    return source,target


class OwnedNativeSelectValuesTests(unittest.TestCase):
    def test_nonfirst_numeric_value_and_following_updates_use_real_dom_property(self):
        for root in (False,True):
            with self.subTest(root=root):
                settings=load_settings(project_root=PROJECT,environ={});browser=BrowserEvaluator(settings,profile(settings))
                source,target=pair(root);result=browser.normalize_owned(source,target)
                self.assertTrue(result['changed'])
                actions=([{'name':'programmatic-change','type':'click','selector':'button'}] if not root else [])+[
                    {'name':'user-change','type':'select','selector':'select','value':'60'}]
                raw=browser.evaluate(source,result['code'],{},actions)
                for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
                values=lambda side:[[p['value'] for p in row['styles'] if p['tag']=='select'] for row in raw[side]['snapshots']]
                self.assertEqual(values('san'),values('vue'))
                self.assertEqual(values('san')[0],['60'])

    def test_dynamic_options_and_different_target_inventory_do_not_gain_select_contract(self):
        settings=load_settings(project_root=PROJECT,environ={});browser=BrowserEvaluator(settings,profile(settings))
        source,target=pair()
        for wrong in (target.replace('value="60"','value="30"'),target.replace('value="{{choice}}"','value="{{other}}"')):
            self.assertFalse(browser.normalize_owned(source,wrong)['changed'])


if __name__=='__main__':unittest.main()
