"""Native San owner updates compose exact reads, computed caches and watchers."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_group_deferred_render_probe_v47 import fixture as fault_fixture
from test_ordered_owner_jobs_v92 import fixture as priority_fixture
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


def runtime():
    script="""(async()=>{const url=require('url'),p=process.argv[1],fs=require('fs');
const d=await import(url.pathToFileURL(p+'/v94_identity_dependencies_stage.mjs')),
c=await import(url.pathToFileURL(p+'/v95_identity_readonly_cache_stage.mjs')),
o=await import(url.pathToFileURL(p+'/v96_identity_owner_runtime_stage.mjs'));
process.stdout.write('const __makeIdentityDeps=('+d.createIdentityDependencies.toString()+'),__makeIdentityCache=('+c.createIdentityReadonlyCache.toString()+'),__makeOwnerJobs=('+o.createSourceOwnerJobs.toString()+'),__makeOwners=('+o.createIdentityOwnerRuntime.toString()+');');})()"""
    return subprocess.run(['node','-e',script,str(PROJECT.parent/'experiment_runs')],capture_output=True,
        text=True,encoding='utf8',check=True,timeout=20).stdout


def make_group():return '__makeOwners(san,__makeIdentityDeps,__makeIdentityCache,__makeOwnerJobs)'


def error_fixture():
    source,_,_=fault_fixture();injection=source.split('<script>')[1].split('const Form=')[0]
    target='''<template><main><button class="recover" on-click="recover">recover</button><edit-form s-if="visible" on-save="save"/><p>{{visible}}|{{saved}}|{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+injection+runtime()+'''
const san=require('san');
const Form=san.defineComponent({initData(){this.__group=this.parentComponent.__group;
this.__group.prepare(this,{fields:['draft'],owned_fields:['draft'],computed:{normalized:c=>c.invoke(c.invoke(c.root('draft'),'trim',[]),'toUpperCase',[])},observe(c){c.root('draft');c.root('normalized')}});return {draft:'one'}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose()},
computed:{normalized(){return this.data.get('draft').trim().toUpperCase()}},
template:`<section><input class="draft" value="{=draft=}"/><b>{{normalized}}</b><button class="save" on-click="submit">save</button></section>`,submit(){this.fire('save',this.data.get('draft'));this.data.set('draft','reset')}});
module.exports=san.defineComponent({components:{'edit-form':Form},initData(){this.__group='''+make_group()+''';
this.__group.prepare(this,{fields:['visible','saved','state','trace'],owned_fields:['visible','saved','state','trace'],watchers:[{field:'state',deep:true,run(){this.persist()}}],
observe(c){c.root('visible');c.root('saved');c.root('trace')}});return {visible:true,saved:'',state:{n:0},trace:''}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},
save(value){this.data.set('saved',value);this.data.set('state',{n:this.data.get('state').n+1});this.data.set('visible',false)},
recover(){this.data.set('state',{n:this.data.get('state').n+1})},
persist(){this.data.set('trace',this.data.get('trace')+'before;');localStorage.setItem('v47',JSON.stringify(this.data.get('state')));this.data.set('trace',this.data.get('trace')+'after;')}})</script>'''
    return source,target


class IdentityOwnerRuntimeTests(unittest.TestCase):
    def check(self,source,target,actions,errors=0):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},actions)
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),errors,raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
            self.assertEqual([r['value'] for r in a['styles'] if r['tag']=='input'],
                [r['value'] for r in b['styles'] if r['tag']=='input'],a['name'])
        self.assertEqual(len(raw['vue']['snapshots']),len(raw['san']['snapshots']))
        return raw

    def test_parent_watch_failure_does_not_render_live_condition_or_child_reset(self):
        source,target=error_fixture()
        self.check(source,target,[{'name':'edit','type':'input','selector':'.draft','value':'edited'},
            {'name':'parent-watch-fails','type':'click','selector':'.save'},
            {'name':'child-only-recovers','type':'input','selector':'.draft','value':'child-again'},
            {'name':'parent-recovers','type':'click','selector':'.recover'}],errors=1)

    def test_watchers_preserve_enqueue_order_not_declaration_order(self):
        source='''<template><main><button class="step" @click="step">step</button><p>{{trace}}</p></main></template><script>module.exports={data(){return {a:0,b:0,trace:''}},watch:{a(v,o){this.trace+='a'+o+v+';'},b(v,o){this.trace+='b'+o+v+';'}},methods:{step(){this.b++;this.a++;this.b++}}}</script>'''
        target='''<template><main><button class="step" on-click="step">step</button><p>{{trace}}</p></main></template><script>const san=require('san');'''+runtime()+'''
module.exports=san.defineComponent({initData(){this.__group='''+make_group()+''';this.__group.prepare(this,{fields:['a','b','trace'],owned_fields:['a','b','trace'],
watchers:[{field:'a',run(v,o){this.data.set('trace',this.data.get('trace')+'a'+o+v+';')}},{field:'b',run(v,o){this.data.set('trace',this.data.get('trace')+'b'+o+v+';')}}],observe(c){c.root('trace')}});return {a:0,b:0,trace:''}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},step(){this.data.set('b',this.data.get('b')+1);this.data.set('a',this.data.get('a')+1);this.data.set('b',this.data.get('b')+1)}})</script>'''
        raw=self.check(source,target,[{'name':'first','type':'click','selector':'.step'},{'name':'second','type':'click','selector':'.step'}])
        self.assertIn('b02;a01;b24;a12;',str(raw['san']['snapshots'][-1]['dom']))

    def test_parent_record_replacement_and_nested_mutation_have_distinct_shallow_watch_behavior(self):
        source='''<template><main><button class="replace" @click="replace">replace</button><button class="nested" @click="nested">nested</button><edit-form :task="task"/></main></template><script>
const Form={props:{task:Object},data(){return {draft:this.task.title}},watch:{task(task){this.draft=task.title}},template:`<section><b>{{task.title}}</b><input class="draft" v-model="draft"/></section>`};
module.exports={components:{'edit-form':Form},data(){return {task:{title:'one'}}},methods:{replace(){this.task={title:'two'}},nested(){this.task.title='three'}}}</script>'''
        target='''<template><main><button class="replace" on-click="replace">replace</button><button class="nested" on-click="nested">nested</button><edit-form task="{{task}}"/></main></template><script>const san=require('san');'''+runtime()+'''
const Form=san.defineComponent({initData(){this.__group=this.parentComponent.__group;this.__group.prepare(this,{fields:['task','draft'],owned_fields:['draft'],
watchers:[{field:'task',run(task){this.data.set('draft',task.title)}}],observe(c){c.get(c.root('task'),'title');c.root('draft')}});return {task:null,draft:''}},
inited(){this.data.set('draft',this.data.get('task').title);this.__off=this.__group.install(this)},disposed(){this.__off.dispose()},template:`<section><b>{{task.title}}</b><input class="draft" value="{=draft=}"/></section>`});
module.exports=san.defineComponent({components:{'edit-form':Form},initData(){this.__group='''+make_group()+''';this.__group.prepare(this,{fields:['task'],owned_fields:['task'],nested_fields:['task'],observe(c){c.root('task')}});return {task:{title:'one'}}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},replace(){this.data.set('task',{title:'two'})},nested(){this.data.set('task.title','three')}})</script>'''
        self.check(source,target,[{'name':'edit-local-draft','type':'input','selector':'.draft','value':'local'},
            {'name':'replace-record-resets-form','type':'click','selector':'.replace'},
            {'name':'nested-mutation-does-not-reset-form','type':'click','selector':'.nested'}])

    def test_shared_array_notice_is_not_reapplied_through_native_prop_binding(self):
        source='''<template><main><button class="add" @click="add">add</button><p>{{rows.length}}|{{returned}}</p><row-view :items="rows"/></main></template><script>
const Row={props:{items:Array},template:`<section><b>{{items.length}}</b><i v-for="item in items" :key="item.id">{{item.title}}</i></section>`};
module.exports={components:{'row-view':Row},data(){return {rows:[{id:1,title:'a'}],returned:0}},methods:{add(){this.returned=this.rows.push({id:this.rows.length+1,title:'b'})}}}</script>'''
        target='''<template><main><button class="add" on-click="add">add</button><p>{{rows.length}}|{{returned}}</p><row-view items="{{rows}}"/></main></template><script>const san=require('san');'''+runtime()+'''
const Row=san.defineComponent({initData(){this.__group=this.parentComponent.__group;this.__group.prepare(this,{fields:['items'],owned_fields:[],observe(c){const rows=c.root('items');c.get(rows,'length');for(const item of c.iterate(rows))c.get(item,'title')}});return {items:[]}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose()},template:`<section><b>{{items.length}}</b><i s-for="item in items trackBy item.id">{{item.title}}</i></section>`});
module.exports=san.defineComponent({components:{'row-view':Row},initData(){this.__group='''+make_group()+''';this.__group.prepare(this,{fields:['rows','returned'],owned_fields:['rows','returned'],array_fields:['rows'],observe(c){c.get(c.root('rows'),'length');c.root('returned')}});return {rows:[{id:1,title:'a'}],returned:0}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},add(){this.data.set('returned',this.data.push('rows',{id:this.data.get('rows').length+1,title:'b'}))}})</script>'''
        self.check(source,target,[{'name':'append-once','type':'click','selector':'.add'},{'name':'append-again','type':'click','selector':'.add'}])

    def test_parent_commit_is_not_rolled_back_by_later_child_pre_watch_error(self):
        source,_=priority_fixture();injection=source.split('<script>')[1].split('const Row=')[0]
        target='''<template><main><b>{{parentValue}}</b><row-view on-bump="bump"/><pre id="fault-events"></pre></main></template><script>'''+injection+runtime()+'''
const san=require('san');
const Row=san.defineComponent({initData(){this.__group=this.parentComponent.__group;this.__group.prepare(this,{fields:['local'],owned_fields:['local'],watchers:[{field:'local',run(){localStorage.setItem('v92','x')}}],observe(c){c.root('local')}});return {local:0}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose()},step(){this.data.set('local',this.data.get('local')+1);this.fire('bump')},template:`<section><button class="step" on-click="step">step</button><p>{{local}}</p></section>`});
module.exports=san.defineComponent({components:{'row-view':Row},initData(){this.__group='''+make_group()+''';this.__group.prepare(this,{fields:['parentValue'],owned_fields:['parentValue'],observe(c){c.root('parentValue')}});return {parentValue:0}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},bump(){this.data.set('parentValue',this.data.get('parentValue')+1)}})</script>'''
        self.check(source,target,[{'name':'parent-commits-child-watch-fails','type':'click','selector':'.step'},
            {'name':'child-recovers','type':'click','selector':'.step'}],errors=1)

    def test_nested_computed_values_are_lazy_and_preserve_child_shallow_prop_identity(self):
        source='''<template><main><button class="two" @click="two">two</button><button class="one" @click="one">one</button><row-view :items="summary"/></main></template><script>
const Row={props:{items:Array},data(){return {changes:0}},watch:{items(){this.changes++}},template:`<section>{{items[0]}}|{{changes}}</section>`};
module.exports={components:{'row-view':Row},data(){return {count:0}},computed:{parity(){return this.count%2},summary(){return [this.parity]},unused(){return undefined.bad}},methods:{two(){this.count+=2},one(){this.count++}}}</script>'''
        target='''<template><main><button class="two" on-click="two">two</button><button class="one" on-click="one">one</button><row-view items="{{summary}}"/></main></template><script>const san=require('san');'''+runtime()+'''
const Row=san.defineComponent({initData(){this.__group=this.parentComponent.__group;this.__group.prepare(this,{fields:['items','changes'],owned_fields:['changes'],watchers:[{field:'items',run(){this.data.set('changes',this.data.get('changes')+1)}}],observe(c){c.get(c.root('items'),0);c.root('changes')}});return {items:[],changes:0}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose()},template:`<section>{{items[0]}}|{{changes}}</section>`});
module.exports=san.defineComponent({components:{'row-view':Row},initData(){this.__group='''+make_group()+''';this.__group.prepare(this,{fields:['count'],owned_fields:['count'],computed:{parity:c=>c.root('count')%2,summary:c=>[c.root('parity')],unused:c=>c.get(undefined,'bad')},observe(c){c.root('summary')}});return {count:0}},
computed:{parity(){return this.data.get('count')%2},summary(){return [this.data.get('parity')]},unused(){return undefined.bad}},inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},
two(){this.data.set('count',this.data.get('count')+2)},one(){this.data.set('count',this.data.get('count')+1)}})</script>'''
        raw=self.check(source,target,[{'name':'same-parity-does-not-reset-child','type':'click','selector':'.two'},
            {'name':'changed-parity-notifies-child','type':'click','selector':'.one'},
            {'name':'same-new-parity','type':'click','selector':'.two'}])
        self.assertIn('1|1',str(raw['san']['snapshots'][-1]['dom']))

    def test_throwing_watch_callback_advances_old_value_before_handler_like_native(self):
        base,_=priority_fixture();injection=base.split('<script>')[1].split('const Row=')[0]
        source='''<template><main><button class="step" @click="step">step</button><p>{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+injection+'''
module.exports={data(){return {value:0,trace:''}},watch:{value(v,o){this.trace+=o+'>'+v+';';localStorage.setItem('v92','x')}},methods:{step(){this.value++}}}</script>'''
        target='''<template><main><button class="step" on-click="step">step</button><p>{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+injection+runtime()+'''
const san=require('san');module.exports=san.defineComponent({initData(){this.__group='''+make_group()+''';this.__group.prepare(this,{fields:['value','trace'],owned_fields:['value','trace'],
watchers:[{field:'value',run(v,o){this.data.set('trace',this.data.get('trace')+o+'>'+v+';');localStorage.setItem('v92','x')}}],observe(c){c.root('trace')}});return {value:0,trace:''}},
inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},step(){this.data.set('value',this.data.get('value')+1)}})</script>'''
        raw=self.check(source,target,[{'name':'callback-fails','type':'click','selector':'.step'},
            {'name':'callback-recovers','type':'click','selector':'.step'}],errors=1)
        self.assertIn('0>1;1>2;',str(raw['san']['snapshots'][-1]['dom']))


if __name__=='__main__':unittest.main()
