"""Discard only invented recursive native-fire shims before lifting source methods."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/option_shapes_native_shim_v20.mjs'
SOURCE='''<template><main><entry-card @pick="picked"/><b>{{value}}</b></main></template><script>
const Entry={template:`<button @click="choose">pick</button>`,methods:{choose(){this.$emit('pick',3)}}};
module.exports={components:{'entry-card':Entry},data(){return {value:0}},methods:{picked(value){this.value=value}}}</script>'''
TARGET='''<template><main><entry-card on-pick="picked"/><b>{{value}}</b></main></template><script>
const san=require('san');const Entry=san.defineComponent({template:`<button on-click="choose">pick</button>`,
methods:{choose:function(){this.fire('pick',3)},fire:function(name,payload){this.fire(name,payload)}}});
module.exports=san.defineComponent({components:{'entry-card':Entry},initData(){return {value:0}},picked(value){this.data.set('value',value)}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8')),api=await import(require('url').pathToFileURL(p.stage).href);
let code=p.code,changes=[];
for(let i=0;i<6;i++){const edits=api.sourceOptionMethodEdits(p.source,code,require);if(!edits.length)break;
edits.sort((a,b)=>b.start-a.start);if(edits.some((e,i)=>i&&e.end>edits[i-1].start))throw Error('overlap');
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);changes.push(...edits.map(e=>e.rule));}
require('@babel/parser').parse(require('@vue/compiler-sfc').parse(code).descriptor.script.content,{sourceType:'unambiguous'});
process.stdout.write(JSON.stringify({code,changes,production_admission:false}));'''
    result=subprocess.run(['node','--input-type=commonjs','-e','(async()=>{'+program+'})().catch(e=>{console.error(e);process.exitCode=1})'],
        cwd=PROJECT/'engine',input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(result.stdout)


class NativeEmitWrapperStagingTests(unittest.TestCase):
    def test_source_methods_are_lifted_without_invented_recursive_native_override(self):
        result=propose(SOURCE,TARGET)
        self.assertNotIn('methods:',result['code'])
        self.assertNotIn('fire:function',result['code'])
        self.assertRegex(result['code'],r"this\.fire\('pick',\s*3\)")
        self.assertEqual(propose(SOURCE,result['code'])['changes'],[])

    def test_browser_event_payload_reaches_parent_after_the_real_shape_repair(self):
        result=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},[
            {'name':'choose','type':'click','selector':'button'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        self.assertIn('#text:3',str(raw['san']['snapshots'][-1]['dom']))

    def test_shim_only_wrapper_can_be_removed_at_each_option_position(self):
        source=SOURCE.replace("methods:{choose(){this.$emit('pick',3)}}",'')
        for target in [TARGET.replace("choose:function(){this.fire('pick',3)},",''),
            TARGET.replace("choose:function(){this.fire('pick',3)},",'').replace(
                "template:`<button on-click=\"choose\">pick</button>`,\nmethods:{fire:function(name,payload){this.fire(name,payload)}}",
                "methods:{fire:function(name,payload){this.fire(name,payload)}},template:`<button on-click=\"choose\">pick</button>`")]:
            result=propose(source,target)
            self.assertNotIn('methods:',result['code'])
            self.assertNotIn('fire:function',result['code'])

    def test_source_owned_fire_unknown_effects_unknown_methods_and_owners_are_not_removed(self):
        for source,target in [
            (SOURCE.replace('choose(){', 'fire(name,payload){return name},choose(){'),TARGET),
            (SOURCE,TARGET.replace('this.fire(name,payload)', 'audit();this.fire(name,payload)')),
            (SOURCE,TARGET.replace('this.fire(name,payload)', 'this.fire(payload,name)')),
            (SOURCE,TARGET.replace('this.fire(name,payload)', 'this.other(name,payload)')),
            (SOURCE,TARGET.replace("'entry-card':Entry","'other-card':Entry")),
            (SOURCE,TARGET.replace('choose:function()', 'unknown:function()'))]:
            result=propose(source,target)
            self.assertIn('fire:function',result['code'])
            self.assertIn('methods:',result['code'])

    def test_frozen_generated_wrappers_are_repaired_without_source_component_names(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v16_remaining_three/TaskManager/candidate.san').read_text(encoding='utf-8')
        result=propose(source,target)
        self.assertNotIn('methods:{',result['code'])
        self.assertIn('onDragStart(e)',result['code'])
        self.assertNotIn('fire:function',result['code'])
        self.assertEqual(propose(source,result['code'])['changes'],[])


if __name__=='__main__':unittest.main()
