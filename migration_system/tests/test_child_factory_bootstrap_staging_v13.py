"""Exact registered prop factory startup; never change an unknown initializer."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/child_factory_bootstrap_v13.mjs'
SOURCE='''<template><main><form-view :item="record"/><button @click="update">update</button></main></template><script>
const FormView={props:['item'],template:`<p>{{draft.title}}:{{draft.tags.length}}</p>`,
data(){return {draft:this.buildDraft(this.item)}},watch:{item:{handler(item){this.draft=this.buildDraft(item)}}},
methods:{buildDraft(item){return item?{...item,tags:[...(item.tags||[])]}:{title:'',tags:[]}}}};
module.exports={components:{FormView},data(){return {record:{title:'first',tags:['one']}}},methods:{update(){this.record={title:'next',tags:['one','two']}}}}</script>'''
TARGET='''<template><main><form-view item="{{record}}"/><button on-click="update">update</button></main></template><script>
const san=require('san');const FormView=san.defineComponent({dataTypes:{item:san.DataTypes.any},template:`<p>{{draft.title}}:{{draft.tags.length}}</p>`,
initData(){return {draft:this.buildDraft(this.data.get('item'))}},watch(){this.watch('item',item=>{this.data.set('draft',this.buildDraft(item))})},
buildDraft(item){return item?{...item,tags:[...(item.tags||[])]}:{title:'',tags:[]}}});
module.exports=san.defineComponent({components:{'form-view':FormView},initData(){return {record:{title:'first',tags:['one']}}},update(){this.data.set('record',{title:'next',tags:['one','two']})}})</script>'''


def propose(source,code,follow=True):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),cp=require('child_process'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.childFactoryBootstrapEdits(p.source,p.code,require);let code=p.code;
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
const afterStage=code;
const result=p.follow?JSON.parse(cp.execFileSync(process.execPath,['migration_pipeline/utils/source_child_initialization_semantics.cjs'],
{input:JSON.stringify({vue:p.source,code,repair:true}),encoding:'utf8'})):null;
process.stdout.write(JSON.stringify({edits,code:result?.code??code,afterStage,result,production_admission:false}));
})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps({
        'source':source,'code':code,'stage':str(STAGE),'follow':follow}),
        encoding='utf-8',text=True,capture_output=True,check=True,timeout=45)
    return json.loads(r.stdout)


class ChildFactoryBootstrapStagingTests(unittest.TestCase):
    def test_exact_factory_moves_to_inited_then_existing_child_watch_rule_composes(self):
        r=propose(SOURCE,TARGET)
        self.assertEqual(len(r['edits']),2)
        self.assertIn('restored_source_child_factory_initialization_and_watch',r['result']['changes'])
        self.assertNotIn('watch(){',r['code'])
        self.assertEqual(propose(SOURCE,r['code'])['edits'],[])
        self.assertIn("return item?{...item,tags:[...(item.tags||[])]}",r['code'])

    def test_browser_initial_prop_and_replacement_match(self):
        r=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'replace','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_unknown_factory_body_hooks_computed_runtime_and_extra_state_refuse(self):
        for source,target in [
            (SOURCE,TARGET.replace("title:''","title:'changed'")),
            (SOURCE,TARGET.replace('initData(){return {draft:', 'inited(){audit()},initData(){return {draft:',1)),
            (SOURCE,TARGET.replace('dataTypes:', 'computed:{size(){return this.data.get("draft").tags.length}},dataTypes:',1)),
            (SOURCE.replace("data(){return {draft:", "created(){audit()},data(){return {draft:"),TARGET),
            (SOURCE,TARGET.replace('const FormView=', 'san.defineComponent=other;const FormView=')),
            (SOURCE,TARGET.replace('return {draft:', 'return {extra:1,draft:',1)),
            (SOURCE,TARGET.replace("this.buildDraft(this.data.get('item'))", "outside()"))]:
            self.assertEqual(propose(source,target)['edits'],[],target)

    def test_empty_computed_metadata_and_unshadowed_native_type_alias_are_inert(self):
        target=TARGET.replace("const san=require('san');", "const san=require('san');const DataTypes=san.DataTypes;")
        target=target.replace('dataTypes:', 'computed:{},dataTypes:',1)
        r=propose(SOURCE,target)
        self.assertEqual(len(r['edits']),2)
        for prefix in ('DataTypes.any=external;', 'const leaked=DataTypes;', 'delete DataTypes.any;',
                       "const otherSan=require('san');otherSan.defineComponent=external;"):
            altered=target.replace('const FormView=',prefix+'const FormView=')
            self.assertEqual(propose(SOURCE,altered)['edits'],[])

    def test_real_registered_child_recovers_without_component_name_branch(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        code=(folder/'full_known_corpus_gate_v11/TaskManager/candidate.san').read_text(encoding='utf-8')
        # Prop metadata admission is a separately tested staged prerequisite.
        from test_inline_any_props_staging_v12 import propose as prop_proposal
        code=prop_proposal(source,code)['code']
        r=propose(source,code)
        self.assertTrue(r['edits'])
        self.assertIn('restored_source_child_factory_initialization_and_watch',r['result']['changes'])
        self.assertEqual(propose(source,r['code'])['edits'],[])


if __name__=='__main__':unittest.main()
