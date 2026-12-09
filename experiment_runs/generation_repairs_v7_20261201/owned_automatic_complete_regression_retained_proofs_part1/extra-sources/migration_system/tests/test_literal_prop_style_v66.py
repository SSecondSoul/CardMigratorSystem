"""Real binding defects, paired owners, type preservation and live CSS."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v66_literal_prop_style_stage.cjs'
SOURCE='''<template><main><metric-card :amount="300" :enabled="false"/></main></template><script>
const Metric={props:{amount:Number,enabled:Boolean},data(){return {items:[{id:1,color:'#ff0000'}]}},template:`<section><b>{{typeof amount}}:{{amount}}|{{typeof enabled}}:{{enabled}}</b><div v-for="item in items" :key="item.id" class="tag" :style="{backgroundColor:item.color}">color</div><button @click="recolor">recolor</button></section>`,methods:{recolor(){this.items=[{id:1,color:'#0000ff'}]}}};module.exports={components:{'metric-card':Metric}};</script>'''
TARGET='''<template><main><metric-card amount="300" enabled="false"/></main></template><script>
const san=require('san'),DataTypes=san.DataTypes;const Metric=san.defineComponent({dataTypes:{amount:DataTypes.number,enabled:DataTypes.bool},initData(){return {amount:0,enabled:true,items:[{id:1,color:'#ff0000'}]}},template:`<section><b>{{kind(amount)}}:{{amount}}|{{kind(enabled)}}:{{enabled}}</b><div s-for="item in items trackby item.id" class="tag" style="{= 'background-color: '+item.color+';' }">color</div><button on-click="recolor">recolor</button></section>`,kind(value){return typeof value},recolor(){this.data.set('items',[{id:1,color:'#0000ff'}])}});module.exports=san.defineComponent({components:{'metric-card':Metric}});</script>'''


def propose(source,code):
    proc=subprocess.run(['node',str(STAGE)],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code}),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=30)
    return json.loads(proc.stdout)


class LiteralPropStyleTests(unittest.TestCase):
    PRODUCTION_ADMISSION=False
    def test_only_source_owned_literal_props_and_color_binding_are_rewritten(self):
        result=propose(SOURCE,TARGET)
        self.assertNotIn('error',result,result)
        self.assertEqual(result['production_admission'],self.PRODUCTION_ADMISSION)
        self.assertEqual(len(result['findings']),3,result)
        self.assertIn('amount="{{300}}"',result['code'])
        self.assertIn('enabled="{{false}}"',result['code'])
        self.assertNotIn('style="{=',result['code'])
        self.assertIn("recolor(){this.data.set('items',[{id:1,color:'#0000ff'}])}",result['code'])
        again=propose(SOURCE,result['code'])
        self.assertEqual(again['code'],result['code'])
        self.assertEqual(again['edits'],[])
        self.assertEqual(again['findings'],[])
        self.assertEqual(len(again['proofs']),3)

    def test_actual_types_and_background_colors_match_after_interaction(self):
        result=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},[
            {'name':'recolor','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        for index,(a,b) in enumerate(zip(raw['vue']['snapshots'],raw['san']['snapshots'])):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
            color='rgb(255, 0, 0)' if not index else 'rgb(0, 0, 255)'
            for snap in (a,b):
                row=next(r for r in snap['styles'] if r['tag']=='div' and r['text']=='color')
                self.assertEqual(row['styles']['backgroundColor'],color,row)

    def test_original_binding_defects_are_observable_not_only_string_differences(self):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,TARGET,{},[])
        self.assertEqual(raw['vue']['errors'],[])
        self.assertTrue(any('expected number' in e for e in raw['san']['errors']),raw['san']['errors'])
        # Isolate the CSS defect once the independent prop-type failure no
        # longer prevents attachment. This is a diagnostic fixture, not a pass.
        types_only=TARGET.replace('amount="300"','amount="{{300}}"').replace('enabled="false"','enabled="{{false}}"')
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,types_only,{},[])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        a,b=raw['vue']['snapshots'][0],raw['san']['snapshots'][0]
        self.assertGreater(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        left=next(r for r in a['styles'] if r['tag']=='div' and r['text']=='color')
        right=next(r for r in b['styles'] if r['tag']=='div' and r['text']=='color')
        self.assertEqual(left['styles']['backgroundColor'],'rgb(255, 0, 0)')
        self.assertNotEqual(left['styles']['backgroundColor'],right['styles']['backgroundColor'])

    def test_untyped_source_prop_list_preserves_the_explicit_binding_type(self):
        source=SOURCE.replace('props:{amount:Number,enabled:Boolean}',"props:['amount','enabled']")
        result=propose(source,TARGET)
        self.assertIn('amount="{{300}}"',result['code'])
        self.assertIn('enabled="{{false}}"',result['code'])

    def test_unregistered_native_and_mismatched_child_type_do_not_get_coerced(self):
        for source,code in [
            (SOURCE.replace("'metric-card':Metric","'another-card':Metric"),TARGET),
            (SOURCE.replace('amount:Number','amount:String'),TARGET),
            (SOURCE,TARGET.replace('amount:DataTypes.number','amount:DataTypes.string')),
            (SOURCE.replace(':amount="300"','amount="300"'),TARGET),
            (SOURCE.replace('<main>','<main v-if="ready">'),TARGET),
            (SOURCE,TARGET.replace('amount="300"','amount="301"')),
            (SOURCE,TARGET.replace('DataTypes=san.DataTypes','DataTypes={number:()=>{},bool:()=>{}}')),
        ]:
            with self.subTest(source=source,code=code):
                result=propose(source,code)
                self.assertFalse(any(p['family']=='source_literal_component_prop' and p['prop']=='amount' for p in result['proofs']),result)
        nativeSource='<template><main><input :value="300"/></main></template><script>module.exports={}</script>'
        nativeTarget='<template><main><input value="300"/></main></template><script>const san=require("san"),DataTypes=san.DataTypes;module.exports=san.defineComponent({})</script>'
        self.assertEqual(propose(nativeSource,nativeTarget)['code'],nativeTarget)

    def test_conflicting_style_expression_and_unitful_style_are_not_guessed(self):
        for source,code in [
            (SOURCE,TARGET.replace("+item.color+","+item.otherColor+")),
            (SOURCE.replace('backgroundColor:item.color','width:item.color'),TARGET),
            (SOURCE.replace('backgroundColor:item.color','backgroundColor:item.color,color:item.color'),TARGET),
            (SOURCE,TARGET.replace('class="tag"','class="different"')),
            (SOURCE,TARGET.replace('item in items','other in items')),
        ]:
            with self.subTest(source=source,code=code):
                self.assertFalse(any(p['family']=='source_single_color_style' for p in propose(source,code)['proofs']))

    def test_negative_zero_literal_type_and_sign_are_retained(self):
        result=propose(SOURCE.replace(':amount="300"',':amount="-0"'),TARGET.replace('amount="300"','amount="0"'))
        self.assertIn('amount="{{-0}}"',result['code'])

    def test_frozen_real_generation_has_both_defects_without_component_name_rules(self):
        base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((base/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        # Before the owned-watch whole-artifact wrapper; integration must precede it.
        code=(base/'frontend_v62_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertNotIn('error',result,result)
        self.assertIn('source_literal_component_prop_type_not_landed',{e['code'] for e in result['findings']})
        self.assertIn('source_color_style_binding_not_landed',{e['code'] for e in result['findings']})
        self.assertIn('height="{{300}}"',result['code'])
        self.assertIn('height:DataTypes.any',result['code'])
        self.assertNotIn("style=\"{= 'background-color:",result['code'])


if __name__=='__main__':unittest.main()
