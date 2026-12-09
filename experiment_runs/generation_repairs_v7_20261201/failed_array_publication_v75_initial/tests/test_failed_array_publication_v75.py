"""An array initialized before a failed watch cannot be spliced twice later."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_group_deferred_render_probe_v47 import fixture as fault_fixture
from test_owned_record_notices_v71 import node as record_node
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v75_coalesced_group_stage.mjs'


def group_helper(stage=STAGE):
    program="const p=JSON.parse(require('fs').readFileSync(0,'utf8'));(async()=>{const a=await import(require('url').pathToFileURL(p.stage));process.stdout.write(JSON.stringify(a.createDeferredRenderGroup.toString()))})()"
    proc=subprocess.run(['node','-e',program],input=json.dumps({'stage':str(stage)}),text=True,encoding='utf8',capture_output=True,check=True,timeout=15)
    return json.loads(proc.stdout)


def fixture(stage=STAGE):
    original,_,_=fault_fixture();injection=original.split('<script>')[1].split('const Form=')[0]
    source='''<template><main><button class="append" @click="append">append</button><row-card :record="record"/><pre id="fault-events"></pre></main></template><script>'''+injection+'''
const Row={props:['record'],template:`<section><p>{{record.notes?record.notes.length:0}}</p><ul><li v-for="note in record.notes">{{note}}</li></ul></section>`};
module.exports={components:{'row-card':Row},data(){return {record:{id:1},rows:[]}},created(){this.rows=[this.record]},watch:{rows:{deep:true,handler(){localStorage.setItem('v75','x')}}},methods:{append(){this.record.notes=this.record.notes||[];this.record.notes.push('one')}}}</script>'''
    target='''<template><main><button class="append" on-click="append">append</button><row-card record="{{record}}"/><pre id="fault-events"></pre></main></template><script>'''+injection+'''
const san=require('san'),__makeGroup=('''+group_helper(stage)+'''),__makeRecords=('''+record_node('helper')['helper']+''');
const Row=san.defineComponent({dataTypes:{record:san.DataTypes.any},inited(){this.dispatch('__register',this)},disposed(){this.__viewOff.dispose();this.__recordOff()},template:`<section><p>{{record.notes?record.notes.length:0}}</p><ul><li s-for="note in record.notes">{{note}}</li></ul></section>`});
module.exports=san.defineComponent({components:{'row-card':Row},initData(){return {record:{id:1},rows:[]}},
inited(){this.data.set('rows',[this.data.get('record')]);this.__group=__makeGroup();this.__records=__makeRecords();this.__viewOff=this.__group.register(this,[{field:'rows',deep:true,run:()=>localStorage.setItem('v75','x')}],null,[['record']]);this.__recordOff=this.__records.register(this,['record','rows'],change=>this.data.fire(change.type===2?{...change,type:1,value:this.data.get(change.expr)}:change))},
messages:{__register(event){const child=event.value;child.__viewOff=this.__group.register(child,[],null,[['record','notes'],['record','notes','*']]);child.__recordOff=this.__records.register(child,['record'],change=>child.data.fire(change))}},
disposed(){this.__recordOff();this.__viewOff.dispose();this.__records.dispose();this.__group.dispose()},
append(){const record=this.data.get('record');this.__records.set(record,'notes',record.notes||[]);this.__records.push(record.notes,'one')}})</script>'''
    return source,target


class FailedArrayPublicationTests(unittest.TestCase):
    def test_recovery_publishes_the_final_array_without_a_duplicate_append(self):
        source,target=fixture();settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'first-array-write-watch-fails','type':'click','selector':'.append'},
            {'name':'second-write-recovers','type':'click','selector':'.append'}])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        self.assertEqual(len(raw['san']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('#text:0',str(raw['san']['snapshots'][1]['dom']))
        self.assertEqual(len([r for r in raw['san']['snapshots'][2]['styles'] if r['tag']=='li']),2)

    def test_uncoalesced_group_is_a_real_cross_turn_counterexample(self):
        source,target=fixture(PROJECT.parent/'experiment_runs/v67_path_owned_group_stage.mjs')
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'fail','type':'click','selector':'.append'}, {'name':'recover','type':'click','selector':'.append'}])
        self.assertGreater(compare_dom(raw['vue']['snapshots'][-1]['dom'],raw['san']['snapshots'][-1]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
