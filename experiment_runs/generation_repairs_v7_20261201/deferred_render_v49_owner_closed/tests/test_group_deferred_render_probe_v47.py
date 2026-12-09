"""A parent watch error must not publish a child's synchronous form reset."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v47_group_deferred_render_stage.mjs'
RUNNER=PROJECT.parent/'experiment_runs/v27_watch_policy_runner.mjs'


def fixture(view_snapshot=True):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const base=await import(pathToFileURL(p.runner)),api=await import(pathToFileURL(p.stage));
const script=base.source.split('<script>')[1].split('module.exports=')[0];
process.stdout.write(JSON.stringify({injection:script,helper:api.createDeferredRenderGroup.toString(),scope:api.scope}));
})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps({'runner':str(RUNNER),'stage':str(STAGE)}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    parts=json.loads(r.stdout)
    source='''<template><main><button class="recover" @click="recover">recover</button><edit-form v-if="visible" @save="save"/><p>{{visible}}|{{saved}}|{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+parts['injection']+'''
const Form={data(){return {draft:'one'}},computed:{normalized(){return this.draft.trim().toUpperCase()}},template:`<section><input class="draft" v-model="draft"/><b>{{normalized}}</b><button class="save" @click="submit">save</button></section>`,methods:{submit(){this.$emit('save',this.draft);this.draft='reset'}}};
module.exports={components:{'edit-form':Form},data(){return {visible:true,saved:'',state:{n:0},trace:''}},watch:{state:{deep:true,handler(){this.persist()}}},methods:{
save(value){this.saved=value;this.state={n:this.state.n+1};this.visible=false},recover(){this.state={n:this.state.n+1}},
persist(){this.trace+='before;';localStorage.setItem('v47',JSON.stringify(this.state));this.trace+='after;'}}}</script>'''
    target='''<template><main><button class="recover" on-click="recover">recover</button><edit-form s-if="__viewVisible" on-save="save"/><p>{{visible}}|{{saved}}|{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+parts['injection']+'''
const __createGroup=('''+parts['helper']+''');const san=require('san');
const Form=san.defineComponent({initData(){return {draft:'one'}},inited(){this.dispatch('__sourceRegister_v47',group=>{this.__registration=group.register(this,[])})},disposed(){this.__registration.dispose()},computed:{normalized(){return this.data.get('draft').trim().toUpperCase()}},template:`<section><input class="draft" value="{=draft=}"/><b>{{normalized}}</b><button class="save" on-click="submit">save</button></section>`,submit(){this.fire('save',this.data.get('draft'));this.data.set('draft','reset')}});
module.exports=san.defineComponent({components:{'edit-form':Form},initData(){return {visible:true,__viewVisible:true,saved:'',state:{n:0},trace:''}},
inited(){this.__group=__createGroup();this.__registration=this.__group.register(this,[{field:'state',deep:true,run:()=>this.persist()}],()=>{this.data.set('__viewVisible',this.data.get('visible'),{silent:true,force:true})})},
messages:{__sourceRegister_v47(event){event.value(this.__group)}},disposed(){this.__registration.dispose();this.__group.dispose()},
save(value){this.data.set('saved',value);this.data.set('state',{n:this.data.get('state').n+1});this.data.set('visible',false)},recover(){this.data.set('state',{n:this.data.get('state').n+1})},
persist(){this.data.set('trace',this.data.get('trace')+'before;');localStorage.setItem('v47',JSON.stringify(this.data.get('state')));this.data.set('trace',this.data.get('trace')+'after;')}})</script>'''
    if not view_snapshot:target=target.replace('s-if="__viewVisible"','s-if="visible"')
    return source,target,parts['scope']


class GroupDeferredRenderProbeTests(unittest.TestCase):
    def test_unused_parent_field_does_not_release_parked_parent_render(self):
        source,target,_=fixture()
        source=source.replace('<button class="recover"','<button class="unused" @click="unused">unused</button><button class="recover"')
        source=source.replace("visible:true,saved:''","unusedValue:0,visible:true,saved:''")
        source=source.replace('save(value){', 'unused(){this.unusedValue++},save(value){')
        target=target.replace('<button class="recover"','<button class="unused" on-click="unused">unused</button><button class="recover"')
        target=target.replace("visible:true,__viewVisible:true","unusedValue:0,visible:true,__viewVisible:true")
        target=target.replace('save(value){', "unused(){this.data.set('unusedValue',this.data.get('unusedValue')+1)},save(value){")
        target=target.replace("{silent:true,force:true})})}","{silent:true,force:true})},['visible','saved','trace'])}")
        self.assertIn("['visible','saved','trace']",target)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'edit-child-form','type':'input','selector':'.draft','value':'edited'},
            {'name':'parent-watch-fails','type':'click','selector':'.save'},
            {'name':'unused-field-not-rendered','type':'click','selector':'.unused'},
            {'name':'parent-recovers','type':'click','selector':'.recover'},
        ])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        self.assertEqual(len(raw['vue']['snapshots']),5)
        self.assertEqual(len(raw['san']['snapshots']),5)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertTrue(any(row['tag']=='input' for row in raw['san']['snapshots'][3]['styles']))

    def test_child_only_recovery_does_not_publish_parked_parent_render(self):
        source,target,_=fixture()
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'edit-child-form','type':'input','selector':'.draft','value':'edited'},
            {'name':'parent-watch-fails','type':'click','selector':'.save'},
            {'name':'child-only-recovery','type':'input','selector':'.draft','value':'child-again'},
            {'name':'parent-recovers','type':'click','selector':'.recover'},
        ])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        self.assertEqual(len(raw['vue']['snapshots']),5)
        self.assertEqual(len(raw['san']['snapshots']),5)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        after_child=raw['san']['snapshots'][3]
        self.assertEqual(next(r['value'] for r in after_child['styles'] if r['tag']=='input'),'child-again')
        self.assertIn('#text:CHILD-AGAIN',str(after_child['dom']))

    def test_inert_change_records_alone_do_not_stop_san_live_condition_re_evaluation(self):
        source,target,_=fixture(False)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'edit-child-form','type':'input','selector':'.draft','value':'edited'},
            {'name':'parent-watch-fails','type':'click','selector':'.save'},
        ])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][-1]['dom'],raw['san']['snapshots'][-1]['dom'])['raw_metric']['distance'],0)

    def test_parent_storage_failure_defers_child_reset_and_later_success_recovers(self):
        source,target,scope=fixture()
        self.assertFalse(scope['production_admission'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'edit-child-form','type':'input','selector':'.draft','value':'edited'},
            {'name':'parent-watch-fails-after-child-submit','type':'click','selector':'.save'},
            {'name':'parent-recovers','type':'click','selector':'.recover'},
        ])
        for side in ('vue','san'):
            self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
            self.assertIn('V27StorageFailure',raw[side]['errors'][0])
        self.assertEqual(len(raw['vue']['snapshots']),4)
        self.assertEqual(len(raw['san']['snapshots']),4)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
            self.assertEqual([r['value'] for r in a['styles'] if r['tag']=='input'],
                             [r['value'] for r in b['styles'] if r['tag']=='input'],a['name'])
        after_failure=raw['san']['snapshots'][2]
        self.assertEqual(next(r['value'] for r in after_failure['styles'] if r['tag']=='input'),'edited')
        self.assertIn('#text:EDITED',str(after_failure['dom']))
        self.assertNotIn('#text:RESET',str(after_failure['dom']))
        self.assertFalse(any(r['tag']=='input' for r in raw['san']['snapshots'][-1]['styles']))


if __name__=='__main__':unittest.main()
