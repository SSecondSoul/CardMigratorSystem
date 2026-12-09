"""Closed source-internal record payloads; no component-name special cases."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_semantic_comparison_v1 import inspect
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><input type="checkbox" :checked="enabled" @change="toggle"><b>{{box.height}}</b><button @click="reset">reset</button></main></template>
<script>module.exports={props:{dimensions:{type:Object,default:()=>({width:20,height:10})},initial:{type:Object,default:()=>({width:10,height:4})}},
data(){return {box:{},enabled:false}},watch:{enabled(){if(this.enabled)this.assign('box',Object.assign({},this.box,{height:Math.round(this.box.width*this.dimensions.width/this.dimensions.height)}))}},
created(){this.assign('box',Object.assign({},this.initial))},methods:{assign(key,value){this[key]=value},
toggle(event){this.assign('enabled',event.target.checked)},reset(){this.assign('box',Object.assign({},this.initial))}}}</script>'''
TARGET='''<template><main><input type="checkbox" checked="{{enabled}}" on-change="toggle"><b>{{box.height}}</b><button on-click="reset">reset</button></main></template>
<script>const san=require('san');module.exports=san.defineComponent({dataTypes:{dimensions:san.DataTypes.object,initial:san.DataTypes.object},
initData(){return {box:{},enabled:false,dimensions:{width:20,height:10},initial:{width:10,height:4}}},
inited(){this.data.set('box',Object.assign({},this.data.get('initial')));this.watch('enabled',function(){if(this.data.get('enabled')){const next=Object.assign({},this.data.get('box'),{height:Math.round(this.data.get('box').width*this.data.get('dimensions').width/this.data.get('dimensions').height)});this.data.set('box',next)}})},
assign(key,value){this.data.set(key,value)},toggle(event){this.data.set('enabled',event.target.checked)},reset(){this.data.set('box',Object.assign({},this.data.get('initial')))}})</script>'''
RULE='restored_source_primitive_shallow_watch_group_v8'


def plan(source,code,repair=False):
    program="""const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8'));
const api=require('./migration_pipeline/utils/source_shallow_watch_semantics.cjs');
process.stdout.write(JSON.stringify(api.plan(p.source,p.code,p.repair)));"""
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(
        {'source':source,'code':code,'repair':repair}),text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(r.stdout)


class WatchRecordPayloadTests(unittest.TestCase):
    def test_whole_source_callback_alias_and_created_body_are_proven(self):
        p=plan(SOURCE,TARGET,True)
        self.assertTrue(p['eligible'],p)
        self.assertTrue(p['changes'])
        self.assertEqual(p['observation']['payload_proof']['contract'],'source_internal_ordinary_record_shallow_watch_payload_v1')
        self.assertFalse(p['observation']['payload_proof']['arbitrary_external_calls_proven'])
        repaired=inspect(SOURCE,TARGET,True)
        self.assertIn(RULE,repaired['changes'])
        checked=inspect(SOURCE,repaired['code'])
        self.assertNotIn('source_dynamic_assignment_unproven',[r['code'] for r in checked['findings']],checked['findings'])
        self.assertEqual(inspect(SOURCE,repaired['code'],True)['code'],repaired['code'])

    def test_unknown_payload_effects_record_replacement_and_native_shadowing_stay_blocked(self):
        cases=[(SOURCE,TARGET.replace('Math.round','Math.floor')),
            (SOURCE,TARGET.replace("this.data.set('box',next)","outside(next);this.data.set('box',next)")),
            (SOURCE,TARGET.replace('const san=', 'const Math=external;const san=')),
            (SOURCE.replace('module.exports=', 'Math.round=external;module.exports='),TARGET),
            (SOURCE.replace('module.exports=', 'const alias=Math;alias.round=external;module.exports='),TARGET),
            (SOURCE,TARGET.replace('const san=', 'const alias=Math;alias.round=external;const san=')),
            (SOURCE,TARGET.replace('inited(){', 'inited(){Object.assign(Math,{round:external});')),
            (SOURCE.replace("this.assign('box',Object.assign({},this.initial))", "this.assign('box',null)"),TARGET),
            (SOURCE.replace('methods:{','methods:{bad(){Object.defineProperty(this.box,"width",{get(){return 3}})},'),TARGET),
            (SOURCE.replace('methods:{','methods:{bad(){outside(this.box)},'),TARGET),
            (SOURCE.replace('methods:{','methods:{bad(){const record=Object.assign({},this.box);outside(record)},'),TARGET),
            (SOURCE,TARGET.replace('inited(){',"inited(){Math.round=external;")),
            (SOURCE,TARGET.replace("this.data.set('box',Object.assign({},this.data.get('initial')));", "outside();"))]
        for source,code in cases:
            with self.subTest(source=source,code=code):self.assertFalse(plan(source,code,True)['eligible'])

    def test_multiple_dynamic_callbacks_need_separate_exception_order_proof(self):
        source=SOURCE.replace('watch:{','watch:{box(){this.assign("enabled",false)},')
        self.assertFalse(plan(source,TARGET,True)['eligible'])

    def test_browser_toggle_and_unwatched_record_reset_preserve_values(self):
        settings=load_settings(project_root=PROJECT,environ={})
        normalized=target_syntax(settings,SOURCE,TARGET,normalize=True)['code']
        repaired=inspect(SOURCE,normalized,True)
        self.assertIn(RULE,repaired['changes'])
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,repaired['code'],{},[
            {'name':'enable','type':'click','selector':'input'},
            {'name':'reset-record-without-changing-watched-primitive','type':'click','selector':'button'},
            {'name':'disable','type':'click','selector':'input'},
            {'name':'enable-again','type':'click','selector':'input'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_frozen_real_payload_uses_same_rule_without_mutating_input(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        corpus=json.loads((root/'before/corpus.json').read_bytes())
        row=next(r for r in corpus if r['sample']['id']=='image_crop_controls')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(root/'full_known_corpus_gate_v9/image_crop_controls/candidate.san').read_text(encoding='utf-8')
        p=plan(source,target,True)
        self.assertTrue(p['eligible'],p)
        checked=inspect(source,inspect(source,target,True)['code'])
        self.assertNotIn('source_dynamic_assignment_unproven',[r['code'] for r in checked['findings']],checked['findings'])

    def test_frozen_browser_actions_cover_lock_resize_reset_and_source_topology(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='image_crop_controls')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(root/'full_known_corpus_gate_v9/image_crop_controls/candidate.san').read_text(encoding='utf-8')
        settings=load_settings(project_root=PROJECT,environ={})
        normalized=target_syntax(settings,source,target,normalize=True)['code']
        repaired=inspect(source,normalized,True)
        self.assertIn(RULE,repaired['changes'])
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,repaired['code'],{},[
            {'name':'lock','type':'click','selector':'input[type=checkbox]'},
            {'name':'resize-width','type':'input','selector':'.controls label:nth-child(3) input','value':'60'},
            {'name':'unlock','type':'click','selector':'input[type=checkbox]'},
            {'name':'lock-again','type':'click','selector':'input[type=checkbox]'},
            {'name':'reset-record','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),6)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
