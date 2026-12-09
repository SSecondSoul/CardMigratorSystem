"""Committed list keys must preserve native San instances during owned writes."""
import json
import subprocess
import unittest
import test_identity_owner_runtime_v96 as helpers
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

MODULE=PROJECT.parent/'experiment_runs/v99_native_owned_lists_stage.mjs'


def header():
    script="""(async()=>{const m=await import(require('url').pathToFileURL(process.argv[1]));
process.stdout.write('const __installOwnedLists=('+m.installNativeOwnedLists.toString()+');')})()"""
    return subprocess.run(['node','-e',script,str(MODULE)],capture_output=True,text=True,encoding='utf8',check=True,timeout=20).stdout


def fixture(fixed=True,keyed=True):
    rows="[{id:'a',name:'alpha'},{id:'b',name:'beta'},{id:'c',name:'gamma'}]"
    source='''<template><main><button class="rotate" @click="rotate">rotate</button><button class="rename" @click="rename">rename</button><button class="replace" @click="replace">replace</button><button class="append" @click="append">append</button><button class="trim" @click="trim">trim</button><row-view v-for="row in rows" :key="row.id" :task="row"/></main></template><script>
const Row={props:{task:Object},data(){return {draft:this.task.name}},template:`<section :data-row="task.name"><b>{{task.name}}</b><input class="draft" v-model="draft"/></section>`};
module.exports={components:{'row-view':Row},data(){return {rows:'''+rows+'''}},methods:{rotate(){const first=this.rows.shift();this.rows.push(first)},rename(){this.rows[0].id+='x'},replace(){this.rows.splice(0,this.rows.length,{id:'n',name:'new'})},append(){this.rows.push({id:'d',name:'delta'})},trim(){this.rows.pop()}}}</script>'''
    prepare="this.__lists=__installOwnedLists(this,san);" if fixed else ''
    cleanup='this.__lists.dispose();' if fixed else ''
    target='''<template><main><button class="rotate" on-click="rotate">rotate</button><button class="rename" on-click="rename">rename</button><button class="replace" on-click="replace">replace</button><button class="append" on-click="append">append</button><button class="trim" on-click="trim">trim</button><row-view s-for="row in rows trackby row.id" task="{{row}}"/></main></template><script>const san=require('san');'''+helpers.runtime()+header()+'''
const Row=san.defineComponent({initData(){this.__group=this.parentComponent.__group;this.__group.prepare(this,{fields:['task','draft'],owned_fields:['draft'],observe(c){c.get(c.root('task'),'name');c.root('draft')}});return {task:null,draft:''}},
inited(){this.data.set('draft',this.data.get('task').name);this.__off=this.__group.install(this)},disposed(){this.__off.dispose()},template:`<section data-row="{{task.name}}"><b>{{task.name}}</b><input class="draft" value="{=draft=}"/></section>`});
module.exports=san.defineComponent({components:{'row-view':Row},initData(){this.__group='''+helpers.make_group()+''';this.__group.prepare(this,{fields:['rows'],owned_fields:['rows'],nested_fields:['rows'],array_fields:['rows'],observe(c){for(const row of c.iterate(c.root('rows')))c.get(row,'id')}});return {rows:'''+rows+'''}},
inited(){'''+prepare+'''this.__off=this.__group.install(this)},disposed(){this.__off.dispose();'''+cleanup+'''this.__group.dispose()},
rotate(){const first=this.data.shift('rows');this.data.push('rows',first)},rename(){this.data.set('rows[0].id',this.data.get('rows[0].id')+'x')},replace(){this.data.splice('rows',[0,this.data.get('rows').length,{id:'n',name:'new'}])},append(){this.data.push('rows',{id:'d',name:'delta'})},trim(){this.data.pop('rows')}})</script>'''
    if not keyed:
        source=source.replace(' :key="row.id"','')
        target=target.replace(' trackby row.id','')
    return source,target


def evaluate(source,target,actions):
    settings=load_settings(project_root=PROJECT,environ={})
    return BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},actions)


def edit(value='edited'):return {'name':'edit-first-draft','type':'input','selector':'[data-row="alpha"] .draft','value':value}


class NativeOwnedListsTests(unittest.TestCase):
    def check(self,source,target,actions):
        raw=evaluate(source,target,actions)
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        self.assertEqual(len(raw['vue']['snapshots']),len(raw['san']['snapshots']))
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
            self.assertEqual([row['value'] for row in a['styles'] if row['tag']=='input'],
                [row['value'] for row in b['styles'] if row['tag']=='input'],a['name'])
        return raw

    def test_native_transport_without_committed_key_frame_is_a_real_negative_control(self):
        source,target=fixture(False)
        raw=evaluate(source,target,[edit(),{'name':'rotate','type':'click','selector':'.rotate'}])
        self.assertEqual(raw['vue']['errors'],[])
        self.assertTrue(raw['san']['errors'] or compare_dom(raw['vue']['snapshots'][-1]['dom'],raw['san']['snapshots'][-1]['dom'])['raw_metric']['distance']>0)

    def test_keyed_rotation_preserves_every_child_draft_instead_of_recreating_moved_component(self):
        source,target=fixture()
        raw=self.check(source,target,[edit(),{'name':'rotate-once','type':'click','selector':'.rotate'},
            {'name':'rotate-again','type':'click','selector':'.rotate'}])
        self.assertEqual([row['value'] for row in raw['san']['snapshots'][-1]['styles'] if row['tag']=='input'],['gamma','edited','beta'])

    def test_mutated_key_uses_old_committed_value_and_recreates_only_that_child(self):
        source,target=fixture()
        raw=self.check(source,target,[edit(),{'name':'change-key','type':'click','selector':'.rename'}])
        self.assertEqual([row['value'] for row in raw['san']['snapshots'][-1]['styles'] if row['tag']=='input'],['alpha','beta','gamma'])

    def test_all_old_children_can_be_replaced_then_appended_and_removed_using_native_constructors(self):
        source,target=fixture()
        self.check(source,target,[edit(),{'name':'replace-all','type':'click','selector':'.replace'},
            {'name':'append-after-disposal','type':'click','selector':'.append'},
            {'name':'remove-tail','type':'click','selector':'.trim'}])

    def test_unkeyed_rows_keep_local_draft_by_position_while_props_change(self):
        source,target=fixture(keyed=False)
        raw=self.check(source,target,[edit(),{'name':'rotate-unkeyed','type':'click','selector':'.rotate'}])
        self.assertEqual([row['value'] for row in raw['san']['snapshots'][-1]['styles'] if row['tag']=='input'],['edited','beta','gamma'])

    def test_explicit_loop_index_key_is_positional_not_an_item_property(self):
        source,target=fixture()
        source=source.replace('v-for="row in rows" :key="row.id"','v-for="(row, idx) in rows" :key="idx"')
        target=target.replace('s-for="row in rows trackby row.id"','s-for="row, idx in rows trackby idx"')
        self.check(source,target,[edit(),{'name':'rotate-index-key','type':'click','selector':'.rotate'}])

    def test_number_and_string_keys_are_not_conflated_by_native_object_key_maps(self):
        source,target=fixture()
        source=source.replace("id:'a'",'id:1').replace("id:'b'","id:'1'")
        target=target.replace("id:'a'",'id:1').replace("id:'b'","id:'1'")
        self.check(source,target,[edit(),{'name':'rotate-typed-keys','type':'click','selector':'.rotate'}])


if __name__=='__main__':unittest.main()
