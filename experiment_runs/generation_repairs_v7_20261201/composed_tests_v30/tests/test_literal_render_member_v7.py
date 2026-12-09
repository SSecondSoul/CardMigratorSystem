"""Production root/child member-call pipeline, including the no-child SSM path."""
import json
import subprocess
import sys
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


SOURCE='''<template><section><b v-for="row in rows" :key="row.id">{{row.tags.join(' / ')}}</b><small>{{label.toUpperCase()}}</small><button @click="update">update</button></section></template><script>module.exports={data(){return {rows:[{id:1,tags:['a','b']}],label:'alpha'}},methods:{update(){this.rows=[{id:1,tags:['c']}];this.label='beta'}}}</script>'''
TARGET='''<template><section><b s-for="row in rows trackby row.id">{{row.tags.join(' / ')}}</b><small>{{label.toUpperCase()}}</small><button on-click="update">update</button></section></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,tags:['a','b']}],label:'alpha'}},update(){this.data.set('rows',[{id:1,tags:['c']}]);this.data.set('label','beta')}})</script>'''


def repair(source,code):
    program='import json,sys;sys.path.insert(0,sys.argv[1]);from migration_pipeline.utils.source_render_call_semantics import source_render_call_semantics;p=json.load(sys.stdin);print(json.dumps(source_render_call_semantics(p["code"],p["source"],{},repair=True)))'
    result=subprocess.run([sys.executable,'-c',program,str(PROJECT/'engine')],input=json.dumps({'source':source,'code':code}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=45)
    return json.loads(result.stdout)


class LiteralRenderMemberProductionTests(unittest.TestCase):
    def test_source_owned_root_calls_have_explicit_reactive_receivers_and_are_idempotent(self):
        r=repair(SOURCE,TARGET)
        self.assertNotIn('error',r,r)
        self.assertTrue(r['changes'],r)
        self.assertEqual(len(r['proofs']),2)
        self.assertNotIn("{{row.tags.join",r['code'])
        self.assertNotIn('{{label.toUpperCase',r['code'])
        again=repair(SOURCE,r['code'])
        self.assertEqual(again['code'],r['code'])
        self.assertEqual(set(r['mapped_bindings']),set(again['mapped_bindings']))
        self.assertEqual(again['findings'],[])
        self.assertNotIn('production_admission',r)

    def test_unknown_expression_owner_scope_or_effectful_arguments_are_not_rewritten(self):
        for source,code in [(SOURCE,TARGET.replace("join(' / ')","join('-')").replace('toUpperCase','toLowerCase')),
            (SOURCE.replace('module.exports=','const module={};module.exports='),TARGET),
            (SOURCE,TARGET.replace('const san=','const require=outside;const san=')),
            (SOURCE.replace("join(' / ')",'join(separator())').replace('label.toUpperCase()','label.slice(effect())'),
             TARGET.replace("join(' / ')",'join(separator())').replace('label.toUpperCase()','label.slice(effect())'))]:
            self.assertEqual(repair(source,code)['changes'],[],(source,code))
        independent=repair(SOURCE,TARGET.replace('row in rows','entry in rows'))
        self.assertEqual([p['member'] for p in independent['proofs']],['toUpperCase'])
        self.assertIn("{{row.tags.join",independent['code'])

    def test_registered_child_call_is_inserted_on_child_not_parent(self):
        source='''<template><child-label/></template><script>const Kid={template:`<b>{{label.toUpperCase()}}</b>`,props:{label:{type:String,default:'child'}}};module.exports={components:{ChildLabel:Kid}}</script>'''
        target='''<template><child-label/></template><script>const san=require('san');const Kid=san.defineComponent({template:`<b>{{label.toUpperCase()}}</b>`,initData(){return {label:'child'}}});module.exports=san.defineComponent({components:{'child-label':Kid}})</script>'''
        r=repair(source,target)
        self.assertTrue(r['changes'],r)
        self.assertIn('__sourceLiteralRenderMember_',r['code'].split('module.exports=')[0])
        self.assertNotIn('__sourceLiteralRenderMember_',r['code'].split('module.exports=')[1])

    def test_tampered_generated_helper_does_not_borrow_a_landed_binding_proof(self):
        r=repair(SOURCE,TARGET)
        code=r['code'].replace('return _operand0.toUpperCase();','return _operand0.toLowerCase();')
        changed=repair(SOURCE,code)
        self.assertTrue(changed['findings'])
        self.assertLess(len(changed['mapped_bindings']),len(r['mapped_bindings']))
        self.assertIn('toLowerCase',changed['code'])

    def test_existing_pure_math_operand_helper_composes_without_replacing_its_body(self):
        source=SOURCE.replace("{{row.tags.join(' / ')}}","{{Math.abs(n)+row.tags.join(' / ')}}").replace('rows:[','n:-3,rows:[')
        target=TARGET.replace("{{row.tags.join(' / ')}}","{{__sourceRenderCall_9(n)+row.tags.join(' / ')}}").replace('rows:[','n:-3,rows:[').replace(
            "initData(){","__sourceRenderCall_9(_operand0){return Math.abs(_operand0)},initData(){")
        r=repair(source,target)
        self.assertTrue(r['changes'],r)
        self.assertEqual(len(r['proofs']),2)
        self.assertIn('__sourceRenderCall_9(_operand0){return Math.abs(_operand0)}',r['code'])
        self.assertEqual(repair(source,r['code'])['findings'],[])

    def test_equivalent_named_function_property_and_arrow_helpers_are_not_false_positives(self):
        for definition in ['formatText(value){return value.toUpperCase()}',
            'formatText:function(value){return value.toUpperCase()}',
            'formatText:value=>value.toUpperCase()']:
            code=TARGET.replace('{{label.toUpperCase()}}','{{formatText(label)}}').replace('initData(){',definition+',initData(){')
            r=repair(SOURCE,code)
            self.assertEqual(len(r['proofs']),1,r)
            self.assertEqual(repair(SOURCE,r['code'])['findings'],[])
            self.assertIn(definition,r['code'])

    def test_rebound_or_state_shadowed_helpers_do_not_receive_a_member_call_proof(self):
        code=TARGET.replace('{{label.toUpperCase()}}','{{formatText(label)}}').replace('initData(){',
            'formatText(value){return value.toUpperCase()},initData(){')
        for wrong in [code.replace('update(){','attached(){this.formatText=()=>"wrong"},update(){'),
            code.replace("label:'alpha'","label:'alpha',formatText:'not-callable'")]:
            r=repair(SOURCE,wrong)
            self.assertTrue(r['findings'])
            self.assertTrue(all('#text:0' not in p or '/small[' not in p for p in r['mapped_bindings']))

    def test_a_parameter_named_math_cannot_borrow_the_native_math_global_proof(self):
        source=SOURCE.replace("{{row.tags.join(' / ')}}","{{Math.abs(n)+row.tags.join(' / ')}}").replace('rows:[','n:-3,rows:[')
        target=TARGET.replace("{{row.tags.join(' / ')}}","{{fake(n)+row.tags.join(' / ')}}").replace('rows:[','n:-3,rows:[').replace(
            'initData(){','fake(Math){return Math.abs(Math)},initData(){')
        r=repair(source,target)
        self.assertTrue(r['findings'])
        self.assertEqual([p['member'] for p in r['proofs']],['toUpperCase'])
        self.assertIn('fake(Math){return Math.abs(Math)}',r['code'])

    def test_browser_default_and_updated_values_match_vue(self):
        r=repair(SOURCE,TARGET)
        self.assertTrue(r['changes'],r)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'update','type':'click','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()

