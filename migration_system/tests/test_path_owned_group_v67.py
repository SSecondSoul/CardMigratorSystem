"""Path-level parked renders and repeated failed callback oldValue controls."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from test_group_deferred_render_probe_v47 import fixture as legacy_fixture

STAGE=PROJECT.parent/'experiment_runs/v67_path_owned_group_stage.mjs'


def helper():
    program='''const p=JSON.parse(require('fs').readFileSync(0,'utf8'));(async()=>{const api=await import(require('url').pathToFileURL(p.stage));process.stdout.write(JSON.stringify({helper:api.createDeferredRenderGroup.toString(),scope:api.scope}))})()'''
    proc=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps({'stage':str(STAGE)}),text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


class PathOwnedGroupTests(unittest.TestCase):
    def evaluate(self,source,target,actions):
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},actions)

    def test_existing_parent_watch_failure_and_child_reset_still_match(self):
        source,target,_=legacy_fixture()
        begin=target.index('const __createGroup=(')+len('const __createGroup=(')
        end=target.index(");const san=require('san');",begin)
        target=target[:begin]+helper()['helper']+target[end:]
        target=target.replace('group.register(this,[])',"group.register(this,[],null,['draft','normalized'])")
        target=target.replace("{silent:true,force:true})})}","{silent:true,force:true})},['visible','saved','trace'])}")
        raw=self.evaluate(source,target,[{'name':'edit','type':'input','selector':'.draft','value':'edited'},
            {'name':'fail','type':'click','selector':'.save'},{'name':'child-only','type':'input','selector':'.draft','value':'again'},
            {'name':'recover','type':'click','selector':'.recover'}])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        incomplete=target.replace("['draft','normalized']","['draft']")
        bad=self.evaluate(source,incomplete,[{'name':'edit','type':'input','selector':'.draft','value':'edited'}])
        self.assertGreater(compare_dom(bad['vue']['snapshots'][1]['dom'],bad['san']['snapshots'][1]['dom'])['raw_metric']['distance'],0)

    def test_repeated_callback_failure_advances_old_value_before_the_error(self):
        # Source pinned Vue is the behavioral oracle; no inferred retry policy.
        parts=helper();source,target,_=legacy_fixture()
        injection=source.split('<script>')[1].split('const Form=')[0]
        source='''<template><main><button @click="flip">flip</button><p>{{flag}}|{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+injection+'''
module.exports={data(){return {flag:false,trace:''}},watch:{flag(value,old){this.trace+=String(old)+'>'+String(value)+';';localStorage.setItem('v47','x')}},methods:{flip(){this.flag=!this.flag}}}</script>'''
        target='''<template><main><button on-click="flip">flip</button><p>{{flag}}|{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+injection+'''
const san=require('san'),group=('''+parts['helper']+''')();module.exports=san.defineComponent({initData(){return {flag:false,trace:''}},inited(){this.__registration=group.register(this,[{field:'flag',run:(value,old)=>{this.data.set('trace',this.data.get('trace')+String(old)+'>'+String(value)+';');localStorage.setItem('v47','x')}}],null,['flag','trace'])},disposed(){this.__registration.dispose();group.dispose()},flip(){this.data.set('flag',!this.data.get('flag'))}})</script>'''
        raw=self.evaluate(source,target,[{'name':'fail','type':'click','selector':'button'},
            {'name':'recover','type':'click','selector':'button'},{'name':'third','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('false>true;true>false;false>true;',str(raw['san']['snapshots'][-1]['dom']))

    def test_descendant_unread_property_does_not_release_a_parked_child(self):
        source,_,_=legacy_fixture();injection=source.split('<script>')[1].split('const Form=')[0]
        source='''<template><main><button class="fail" @click="fail">fail</button><row-card :record="record"/><pre id="fault-events"></pre></main></template><script>'''+injection+'''
const Row={props:['record'],data(){return {label:'one'}},template:`<section><b>{{record.completed}}|{{label}}</b><button class="unused" @click="unused">unused</button><button class="local" @click="local">local</button></section>`,methods:{unused(){this.record.notes.push('unread')},local(){this.label='two'}}};
module.exports={components:{'row-card':Row},data(){return {record:{completed:false,notes:[]},state:0}},watch:{state(){localStorage.setItem('v47','x')}},methods:{fail(){this.record.completed=true;this.state++}}}</script>'''
        target='''<template><main><button class="fail" on-click="fail">fail</button><row-card record="{{record}}" s-ref="row"/><pre id="fault-events"></pre></main></template><script>'''+injection+'''
const san=require('san'),group=('''+helper()['helper']+''')();
const Row=san.defineComponent({dataTypes:{record:san.DataTypes.any},initData(){return {label:'one'}},inited(){this.__reg=group.register(this,[],null,[['record','completed'],['label']])},disposed(){this.__reg.dispose()},template:`<section><b>{{record.completed}}|{{label}}</b><button class="unused" on-click="unused">unused</button><button class="local" on-click="local">local</button></section>`,unused(){const notes=this.data.get('record').notes;notes.push('unread');this.data.fire({type:2,expr:{type:4,paths:[{type:1,value:'record'},{type:1,value:'notes'}]},index:notes.length-1,deleteCount:0,value:[],insertions:['unread'],option:{force:true}})},local(){this.data.set('label','two')}});
module.exports=san.defineComponent({components:{'row-card':Row},initData(){return {record:{completed:false,notes:[]},state:0}},inited(){this.__reg=group.register(this,[{field:'state',run:()=>localStorage.setItem('v47','x')}],null,[['record']])},disposed(){this.__reg.dispose();group.dispose()},fail(){const record=this.data.get('record');record.completed=true;this.ref('row').data.fire({type:1,expr:{type:4,paths:[{type:1,value:'record'},{type:1,value:'completed'}]},value:true,option:{force:true}});this.data.set('state',this.data.get('state')+1)}})</script>'''
        actions=[{'name':'fail','type':'click','selector':'.fail'},{'name':'unread-child-leaf','type':'click','selector':'.unused'},
            {'name':'fresh-child-render','type':'click','selector':'.local'}]
        raw=self.evaluate(source,target,actions)
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        self.assertEqual(len(raw['san']['snapshots']),4)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('false|one',str(raw['san']['snapshots'][2]['dom']))
        self.assertIn('true|two',str(raw['san']['snapshots'][3]['dom']))
        # Same root, overly broad path is a reproducible wrong-publication control.
        wrong=target.replace("[['record','completed'],['label']]","[['record','*'],['label']]")
        bad=self.evaluate(source,wrong,actions)
        self.assertGreater(compare_dom(bad['vue']['snapshots'][2]['dom'],bad['san']['snapshots'][2]['dom'])['raw_metric']['distance'],0)

    def test_no_default_all_fields_or_production_admission(self):
        parts=helper()
        self.assertFalse(parts['scope']['production_admission'])
        self.assertFalse(parts['scope']['automatic_source_path_derivation_implemented'])
        self.assertIn('source_render_dependency_paths_required',parts['helper'])


if __name__=='__main__':unittest.main()
