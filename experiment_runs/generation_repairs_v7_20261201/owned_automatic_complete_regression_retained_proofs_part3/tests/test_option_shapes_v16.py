"""Normalize source-owned method syntax and pure duplicate registry values."""
import json,subprocess,unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator

SOURCE='''<template><button @click="bump">{{doubled}}</button></template><script>
export default {data(){return {value:1}},computed:{doubled(){return this.value*2}},methods:{bump(){this.value++}}}</script><style></style>'''
TARGET='''<template><button on-click="bump">{{doubled}}</button></template><script>const san=require('san');const DataTypes=san.DataTypes;
module.exports=san.defineComponent({dataTypes:{},initData:function(){return {value:1}},
computed:{doubled:function(){return this.data.get('value')*2}},bump:function(){this.data.set('value',this.data.get('value')+1)}})</script><style></style>'''
CHILD_SOURCE='''<template><main><child-label/></main></template><script>
const Child={template:`<b>ok</b>`};export default {components:{ChildLabel:Child}}</script><style></style>'''
CHILD_TARGET='''<template><main><child-label/></main></template><script>const san=require('san');const DataTypes=san.DataTypes;
const Kid=san.defineComponent({template:`<b>ok</b>`});module.exports=san.defineComponent({
components:{'old-label':Kid},dataTypes:{},initData(){return {}},components:{'child-label':Kid},})</script><style></style>'''


class OptionShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source=SOURCE,code=TARGET):return target_syntax(self.settings,source,code,normalize=True)

    def test_source_owned_function_properties_keep_actual_bodies_and_are_idempotent(self):
        r=self.norm()
        self.assertEqual(sum(c['rule']=='source_owned_option_method_shape_v16' for c in r['changes']),3)
        self.assertIn('value: 1',r['code']);self.assertIn('doubled()',r['code'])
        self.assertEqual(self.norm(SOURCE,r['code'])['changes'],[])
        changed=self.norm(SOURCE,TARGET.replace("this.data.get('value')*2","-this.data.get('value')"))
        self.assertIn("return -this.data.get('value')",changed['code'])

    def test_named_functions_source_function_properties_and_unknown_names_are_not_rewritten(self):
        for source,code in (
            (SOURCE,TARGET.replace('bump:function()','bump:function named()')),
            (SOURCE.replace('bump(){','bump:function(){'),TARGET),
            (SOURCE.replace('bump(){','other(){'),TARGET),
            (SOURCE,TARGET.replace("const san=require('san')","const san=unknown")),
        ):
            r=self.norm(source,code)
            # Independent factories/getters may still have valid shape edits.
            self.assertNotIn('bump() {',r['code'])

    def test_literal_duplicate_registry_keeps_last_value_and_first_key_order(self):
        r=self.norm(CHILD_SOURCE,CHILD_TARGET)
        self.assertEqual(r['after']['status'],'pass')
        self.assertEqual(sum(c['rule']=='pure_duplicate_component_registry_v16' for c in r['changes']),2)
        self.assertEqual(r['code'].count('components:'),1)
        self.assertNotIn('old-label',r['code'])
        self.assertEqual(self.norm(CHILD_SOURCE,r['code'])['changes'],[])
        # Execute only these fixed trusted fixtures, using the actual San module.
        js="""const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const p=JSON.parse(fs.readFileSync(0,'utf8')),r=createRequire(path.join(p.engine,'package.json'));
process.stdout.write(JSON.stringify(p.codes.map(c=>{const m={exports:null};new Function('require','module',r('@vue/compiler-sfc').parse(c).descriptor.script.content)(r,m);return Object.keys(m.exports.prototype)})));"""
        p=subprocess.run(['node','-e',js],input=json.dumps({'engine':str(PROJECT/'engine'),'codes':[CHILD_TARGET,r['code']]}).encode(),capture_output=True,check=True,timeout=20)
        before,after=json.loads(p.stdout);self.assertEqual(before,after)

    def test_unknown_effectful_or_late_registry_values_do_not_get_duplicate_proof(self):
        for code in (
            CHILD_TARGET.replace("'old-label':Kid","'old-label':factory()"),
            CHILD_TARGET.replace("'old-label':Kid","...registry"),
            CHILD_TARGET.replace("'old-label':Kid","'__proto__':Kid"),
            CHILD_TARGET.replace("'old-label':Kid","'old-label':Later").replace('</script>',';const Later=Kid;</script>'),
        ):
            self.assertFalse(any(c['rule']=='pure_duplicate_component_registry_v16' for c in self.norm(CHILD_SOURCE,code)['changes']))

    def test_real_browser_method_calls_and_component_registration_remain_equal(self):
        browser=BrowserEvaluator(self.settings,profile(self.settings))
        for source,code,actions in ((SOURCE,TARGET,[{'name':'bump','type':'click','selector':'button'}]),(CHILD_SOURCE,CHILD_TARGET,[])):
            r=self.norm(source,code);before=browser.evaluate(source,code,{},actions);after=browser.evaluate(source,r['code'],{},actions)
            self.assertFalse(after['san']['errors'],after['san']['errors'])
            for a,b,c in zip(before['san']['snapshots'],after['san']['snapshots'],after['vue']['snapshots']):
                self.assertEqual(a['dom'],b['dom']);self.assertEqual(b['dom'],c['dom'])


if __name__=='__main__':unittest.main()
