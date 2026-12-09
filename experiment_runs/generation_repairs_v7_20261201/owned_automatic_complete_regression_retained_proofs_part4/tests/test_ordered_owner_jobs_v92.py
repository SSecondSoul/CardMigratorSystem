"""Earlier parent renders must commit before a later child pre-watch fails."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_group_deferred_render_probe_v47 import fixture as fault_fixture
from test_failed_array_publication_v75 import group_helper
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v92_ordered_owner_jobs_stage.mjs'


def helpers():
    script="(async()=>{const m=await import(require('url').pathToFileURL(process.argv[1]));process.stdout.write(JSON.stringify({queue:m.createOrderedOwnerJobs.toString(),install:m.installOrderedScalarOwner.toString()}))})()"
    return json.loads(subprocess.run(['node','-e',script,str(STAGE)],capture_output=True,text=True,
        encoding='utf8',check=True,timeout=20).stdout)


def fixture(fixed=True,double=False):
    original,_,_=fault_fixture();injection=original.split('<script>')[1].split('const Form=')[0]
    source='''<template><main><b>{{parentValue}}</b><row-view @bump="bump"/><pre id="fault-events"></pre></main></template><script>'''+injection+'''
const Row={data(){return {local:0}},watch:{local(){localStorage.setItem('v92','x')}},methods:{step(){this.local++;this.$emit('bump')}},template:`<section><button class="step" @click="step">step</button><p>{{local}}</p></section>`};
module.exports={components:{'row-view':Row},data(){return {parentValue:0}},methods:{bump(){this.parentValue++}}}</script>'''
    funcs=helpers()
    setup=('this.__queue=__makeQueue();this.__viewOff=__install(this,this.__queue,["parentValue"])' if fixed else
        'this.__queue=__makeLegacy();this.__viewOff=this.__queue.register(this,[],null,()=>[{path:["parentValue"],kind:"value"}])')
    child=('child.__viewOff=__install(child,this.__queue,["local"],[{field:"local",run:()=>localStorage.setItem("v92","x")}])' if fixed else
        'child.__viewOff=this.__queue.register(child,[{field:"local",run:()=>localStorage.setItem("v92","x")}],null,()=>[{path:["local"],kind:"value"}])')
    target='''<template><main><b>{{parentValue}}</b><row-view on-bump="bump"/><pre id="fault-events"></pre></main></template><script>'''+injection+'''
const san=require('san'),__makeQueue=('''+funcs['queue']+'''),__install=('''+funcs['install']+'''),__makeLegacy=('''+group_helper(PROJECT.parent/'experiment_runs/v78_committed_dependency_group_stage.mjs')+''');
const Row=san.defineComponent({initData(){return {local:0}},inited(){this.dispatch('__register',this)},disposed(){this.__viewOff.dispose()},step(){this.data.set('local',this.data.get('local')+1);this.fire('bump')},template:`<section><button class="step" on-click="step">step</button><p>{{local}}</p></section>`});
module.exports=san.defineComponent({components:{'row-view':Row},initData(){return {parentValue:0}},inited(){'''+setup+'''},messages:{__register(event){const child=event.value;'''+child+'''}},disposed(){this.__viewOff.dispose();this.__queue.dispose()},bump(){this.data.set('parentValue',this.data.get('parentValue')+1)}})</script>'''
    if double:
        source=source.replace("this.local++;this.$emit('bump')","this.local++;this.$emit('bump');this.local++;this.$emit('bump')")
        target=target.replace("this.data.set('local',this.data.get('local')+1);this.fire('bump')",
            "this.data.set('local',this.data.get('local')+1);this.fire('bump');this.data.set('local',this.data.get('local')+1);this.fire('bump')")
    return source,target


class OrderedOwnerJobsTests(unittest.TestCase):
    def evaluate(self,fixed,double=False):
        source,target=fixture(fixed,double);settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'child-error-after-parent-render','type':'click','selector':'.step'},
            {'name':'later-turn-recovers-child','type':'click','selector':'.step'}])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        return raw

    def test_native_san_update_can_preserve_parent_commit_before_child_pre_error(self):
        raw=self.evaluate(True)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('#text:1',str(raw['san']['snapshots'][1]['dom']))
        self.assertIn('#text:0',str(raw['san']['snapshots'][1]['dom']))

    def test_same_turn_repeated_updates_are_coalesced_without_losing_owner_priority(self):
        raw=self.evaluate(True,True)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('#text:2',str(raw['san']['snapshots'][1]['dom']))
        self.assertIn('#text:4',str(raw['san']['snapshots'][2]['dom']))

    def test_draining_all_watches_before_all_views_is_a_real_negative_control(self):
        raw=self.evaluate(False)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][1]['dom'],raw['san']['snapshots'][1]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
