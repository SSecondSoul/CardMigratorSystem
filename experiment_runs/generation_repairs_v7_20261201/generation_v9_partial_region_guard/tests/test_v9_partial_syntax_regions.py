"""An unproven region cannot abort source-proven repairs elsewhere."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings


class PartialRegionCompositionTests(unittest.TestCase):
    def test_broken_child_markup_does_not_hide_independent_outer_binding_repair(self):
        source='''<template><main :class="flag?'on':''"><side-box/></main></template><script>const Side={name:'Side',template:`<input title="valid">`};module.exports={components:{'side-box':Side},data(){return {flag:true}}}</script>'''
        code='''<template><main class="{{this.data.get('flag')?'on':''}}"><side-box/></main></template><script>const san=require('san');const Side=san.defineComponent({name:'Side',template:`<input title="unclosed>`});module.exports=san.defineComponent({components:{'side-box':Side},initData(){return {flag:true}}})</script>'''
        result=target_syntax(load_settings(project_root=PROJECT,environ={}),source,code,normalize=True)
        self.assertEqual(result['after']['status'],'fail')
        self.assertNotIn('this.data.get',result['code'].split('</template>',1)[0])
        self.assertIn('title="unclosed>',result['code'])
        self.assertTrue(result['changes'])


if __name__=='__main__':unittest.main()
