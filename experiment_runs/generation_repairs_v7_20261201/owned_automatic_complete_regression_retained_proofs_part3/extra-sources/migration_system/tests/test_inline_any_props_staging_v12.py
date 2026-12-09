"""Registered-owner prop schema conversion only; not component generation."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/inline_any_props_v12.mjs'
SOURCE='''<template><main><leaf-card :record="record" :rows="rows"/><button @click="next">next</button></main></template><script>
const Leaf={name:'Leaf',props:['record','rows'],data(){return {local:{}}},template:'<b>{{record.title}}/{{rows.length}}</b>'};
module.exports={components:{'leaf-card':Leaf},data(){return {record:{title:'first'},rows:[{id:1}]}},methods:{next(){this.record={title:'second'};this.rows=[...this.rows,{id:2}]}}}</script>'''
TARGET='''<template><main><leaf-card record="{{record}}" rows="{{rows}}"/><button on-click="next">next</button></main></template><script>
const san=require('san');const DataTypes=san.DataTypes;
const Leaf=san.defineComponent({name:'Leaf',props:['record','rows'],dataTypes:{local:DataTypes.object,record:DataTypes.object},initData(){return {local:{}}},template:'<b>{{record.title}}/{{rows.length}}</b>'});
module.exports=san.defineComponent({components:{'leaf-card':Leaf},initData(){return {record:{title:'first'},rows:[{id:1}]}},next(){this.data.set('record',{title:'second'});this.data.set('rows',[...this.data.get('rows'),{id:2}])}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.inlineAnyPropEdits(p.source,p.code,require);let code=p.code;
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
require('@babel/parser').parse(require('@vue/compiler-sfc').parse(code).descriptor.script.content,{sourceType:'unambiguous'});
process.stdout.write(JSON.stringify({code,edits,production_admission:false}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,'stage':str(STAGE)}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=35)
    return json.loads(r.stdout)


class InlineAnyPropsStagingTests(unittest.TestCase):
    def test_registered_array_prop_names_become_any_and_state_schema_is_untouched(self):
        r=propose(SOURCE,TARGET)
        self.assertTrue(r['edits'])
        self.assertNotIn("props:['record','rows']",r['code'])
        self.assertIn('"record":san.DataTypes.any',r['code'])
        self.assertIn('"rows":san.DataTypes.any',r['code'])
        self.assertIn('local:DataTypes.object',r['code'])
        self.assertIn('initData(){return {local:{}}}',r['code'])
        self.assertEqual(propose(SOURCE,r['code'])['edits'],[])

    def test_unknown_schema_effects_names_ownership_or_native_runtime_refuse(self):
        for source,target in [(SOURCE,TARGET.replace("props:['record','rows']","props:['record','other']")),
            (SOURCE,TARGET.replace('record:DataTypes.object','record:customValidator')),
            (SOURCE,TARGET.replace('const Leaf=', 'san.DataTypes.any=external;const Leaf=')),
            (SOURCE,TARGET.replace('const Leaf=', 'delete san.DataTypes.any;const Leaf=')),
            (SOURCE,TARGET.replace('const Leaf=', 'san.DataTypes.any++;const Leaf=')),
            (SOURCE,TARGET.replace('const Leaf=', 'const copied=san;copied.DataTypes.any=external;const Leaf=')),
            (SOURCE,TARGET.replace('const Leaf=', 'Object.assign(san.DataTypes,{any:external});const Leaf=')),
            (SOURCE,TARGET.replace('const Leaf=', "const copied=require('san');copied.DataTypes.any=external;const Leaf=")),
            (SOURCE,TARGET.replace('initData(){return {local:{}}}', 'initData(){return {local:this.props}}')),
            (SOURCE.replace("props:['record','rows']",'props:{record:Object,rows:Array}'),TARGET),
            (SOURCE,TARGET.replace("components:{'leaf-card':Leaf}","components:{'other-card':Leaf}"))]:
            self.assertEqual(propose(source,target)['edits'],[],(source,target))

    def test_parent_array_props_and_first_property_removal_have_valid_boundaries(self):
        source="<template><b>{{value}}</b></template><script>module.exports={props:['value']}</script>"
        for body in ["{props:['value']}","{props:['value'],initData(){return {}}}","{initData(){return {}},props:['value']}"]:
            target="<template><b>{{value}}</b></template><script>const san=require('san');module.exports=san.defineComponent("+body+")</script>"
            r=propose(source,target)
            self.assertTrue(r['edits'])
            self.assertIn('dataTypes:{"value":san.DataTypes.any}',r['code'])
            self.assertEqual(propose(source,r['code'])['edits'],[])

    def test_real_browser_parent_updates_reach_registered_child_without_casting(self):
        r=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        code=target_syntax(settings,SOURCE,r['code'],normalize=True)['code']
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,code,{},[
            {'name':'parent-updates-two-props','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_frozen_generated_children_use_the_same_schema_rule(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'full_known_corpus_gate_v10/TaskManager/candidate.san').read_text(encoding='utf-8')
        r=propose(source,target)
        self.assertTrue(r['edits'])
        self.assertNotIn('props:["task","users","tags"]',r['code'])
        self.assertIn('"task":san.DataTypes.any',r['code'])
        self.assertIn('"users":san.DataTypes.any',r['code'])
        self.assertEqual(propose(source,r['code'])['edits'],[])


if __name__=='__main__':unittest.main()
