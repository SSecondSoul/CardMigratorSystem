"""Existing readonly getters use a closed lexical helper graph in San context."""
import json
import re
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/computed_helper_calls_v16.mjs'
SOURCE='''<template><main><plot-card :data="rows"/><button @click="change">change</button></main></template><script>
const Plot={props:['data'],template:`<p>{{points}}</p>`,data(){return {hovered:null}},computed:{max(){return Math.max(...this.data.map(p=>p.value),1)},points(){return this.data.map((point,index)=>`${this.coordX(index)},${this.coordY(point.value)}`).join(' ')}},
methods:{coordX(index){if(this.data.length<=1)return 50;return index/(this.data.length-1)*100},coordY(value){return 100-value/this.max*100}}};
module.exports={components:{'plot-card':Plot},data(){return {rows:[{value:10},{value:20}]}},methods:{change(){this.rows=[{value:20},{value:40},{value:10}]}}}</script>'''
TARGET='''<template><main><plot-card data="{{rows}}"/><button on-click="change">change</button></main></template><script>
const san=require('san');const Plot=san.defineComponent({dataTypes:{data:san.DataTypes.array},template:`<p>{{points}}</p>`,initData(){return {hovered:null,data:[]}},computed:{max(){const values=this.data.get('data');return Math.max(...values.map(p=>p.value),1)},points(){const input=this.data.get('data');return input.map((point,index)=>`${this.coordX(index)},${this.coordY(point.value)}`).join(' ')}},
coordX(index){const items=this.data.get('data');if(items.length<=1)return 50;return index/(items.length-1)*100},coordY(value){const ceiling=this.data.get('max');return 100-value/ceiling*100}});
module.exports=san.defineComponent({components:{'plot-card':Plot},initData(){return {rows:[{value:10},{value:20}]}},change(){this.data.set('rows',[{value:20},{value:40},{value:10}])}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),analysis=api.analyzeComputedHelpers(p.source,p.code,require),edits=analysis.edits;let code=p.code;
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
require('@babel/parser').parse(require('@vue/compiler-sfc').parse(code).descriptor.script.content,{sourceType:'unambiguous'});
process.stdout.write(JSON.stringify({code,edits,analysis,production_admission:false}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
        input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),text=True,encoding='utf-8',capture_output=True,check=True,timeout=45)
    return json.loads(r.stdout)


class ComputedHelperStagingTests(unittest.TestCase):
    def test_exact_source_getter_and_helper_bodies_lower_without_public_method_edits(self):
        r=propose(SOURCE,TARGET)
        self.assertEqual(len(r['edits']),1)
        self.assertEqual(r['edits'][0]['helpers'],['coordX','coordY'])
        self.assertEqual(r['edits'][0]['computed_dependencies'],['max'])
        self.assertFalse(r['edits'][0]['public_methods_changed'])
        self.assertNotIn('this.coordX(index)},',r['code'])
        self.assertIn("coordY(value){const ceiling=this.data.get('max');return 100-value/ceiling*100}",r['code'])
        self.assertEqual(propose(SOURCE,r['code'])['edits'],[])

    def test_browser_initial_and_changed_lengths_and_scales_match(self):
        r=propose(SOURCE,TARGET)
        self.assertTrue(r['edits'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'change_length_and_scale','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        self.assertIn('0,50 50,0 100,75',str(raw['san']['snapshots'][-1]['dom']))

    def test_repaired_getter_reproves_its_full_body_even_after_marker_removal(self):
        r=propose(SOURCE,TARGET)
        self.assertTrue(r['edits'])
        self.assertIn('__sourceReadonlyComputed_v16:',r['code'])
        post=propose(SOURCE,r['code'])
        self.assertEqual(post['edits'],[])
        self.assertEqual(post['analysis']['findings'],[])
        self.assertEqual(len(post['analysis']['proofs']),1)
        proof=post['analysis']['proofs'][0]
        self.assertTrue(proof['landed'])
        self.assertEqual(proof['component_path'],'@parent.plot-card')
        stripped=re.sub(r'/\*__sourceReadonlyComputed_v16:[a-f0-9]{64}\*/','',r['code'])
        self.assertNotEqual(stripped,r['code'])
        self.assertEqual(propose(SOURCE,stripped)['analysis']['proofs'],post['analysis']['proofs'])
        unrelated=r['code'].replace('initData(){','unrelated(__sourceComputedHelper0){return __sourceComputedHelper0},initData(){',1)
        self.assertEqual(propose(SOURCE,unrelated)['analysis']['proofs'],post['analysis']['proofs'])

    def test_marker_never_authorizes_overwriting_a_drifted_private_helper(self):
        r=propose(SOURCE,TARGET)
        changed=r['code'].replace('return 100 - value / this.data.get("max") * 100;',
                                  'return 100 - value / this.data.get("max") * 101;')
        self.assertNotEqual(changed,r['code'])
        result=propose(SOURCE,changed)
        self.assertEqual(result['edits'],[])
        self.assertEqual(result['analysis']['proofs'],[])
        self.assertIn('source_existing_readonly_computed_repair_drift',
                      [p['code'] for p in result['analysis']['findings']])

    def test_local_parameter_alpha_renaming_does_not_fake_a_semantic_mismatch(self):
        target=TARGET.replace('(point,index)=>','(row,i)=>').replace(
            'this.coordX(index)},${this.coordY(point.value)', 'this.coordX(i)},${this.coordY(row.value)')
        target=target.replace('coordX(index){','coordX(position){').replace(
            'return index/(items.length-1)*100','return position/(items.length-1)*100')
        self.assertEqual(len(propose(SOURCE,target)['edits']),1)

    def test_conflicting_body_effects_recursion_captures_and_helper_rebinding_refuse(self):
        for source,target in [
            (SOURCE,TARGET.replace('return 100-value/ceiling*100','return 100-value/ceiling*101')),
            (SOURCE,TARGET.replace('coordY(value){','coordY(value){audit();')),
            (SOURCE,TARGET.replace("initData(){return {hovered:","attached(){this.coordX=other},initData(){return {hovered:")),
            (SOURCE.replace('return index/(this.data.length-1)*100','return this.coordX(index)'),
             TARGET.replace('return index/(items.length-1)*100','return this.coordX(index)')),
            (SOURCE.replace('return index/(this.data.length-1)*100','return scale*index/(this.data.length-1)*100'),
             TARGET.replace('return index/(items.length-1)*100','return scale*index/(items.length-1)*100')),
            (SOURCE,TARGET.replace('const Plot=', "const other=require('san');other.defineComponent=external;const Plot="))]:
            self.assertEqual(propose(source,target)['edits'],[])

    def test_unknown_getters_proxies_custom_map_and_mutated_natives_refuse(self):
        for source in [
            SOURCE.replace('const Plot=', 'const P=Proxy;const unknown=new P({},{});const Plot='),
            SOURCE.replace("const Plot=", 'Array.prototype.map=other;const Plot='),
            SOURCE.replace('rows:[{value:10},{value:20}]','rows:{map(){return []}}'),
            SOURCE.replace('const Plot=', 'const alternate=()=>[];const Plot=').replace('rows:[{value:10},{value:20}]','rows:{map:alternate}'),
            SOURCE.replace('rows:[{value:10},{value:20}]','rows:{[Symbol.toPrimitive](){return 10}}'),
            SOURCE.replace('rows:[{value:10},{value:20}]','rows:{valueOf(){return 10}}'),
            SOURCE.replace('rows:[{value:10},{value:20}]','rows:[{get value(){return 10}}]')]:
            self.assertEqual(propose(source,TARGET)['edits'],[])

    def test_real_frozen_registered_getters_match_complete_source_graph(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v14_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf-8')
        r=propose(source,target)
        self.assertEqual({e['source_method'] for e in r['edits']},{'linePoints','areaPoints'})
        self.assertTrue(all(e['helpers']==['getX','getY'] for e in r['edits']))
        self.assertEqual(propose(source,r['code'])['edits'],[])


if __name__=='__main__':unittest.main()
