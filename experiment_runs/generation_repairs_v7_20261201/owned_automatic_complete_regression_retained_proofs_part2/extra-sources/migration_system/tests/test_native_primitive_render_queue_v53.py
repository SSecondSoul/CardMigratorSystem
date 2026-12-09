"""Real native watches plus deferred records must preserve failure/recovery."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


def fixture(start_before_watches=False):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const base=await import(pathToFileURL(p.runner)),api=await import(pathToFileURL(p.stage));
process.stdout.write(JSON.stringify({injection:base.source.split('<script>')[1].split('module.exports=')[0],helper:api.createPrimitiveRenderQueue.toString(),scope:api.scope}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({
        'runner':str(PROJECT.parent/'experiment_runs/v27_watch_policy_runner.mjs'),
        'stage':str(PROJECT.parent/'experiment_runs/v53_native_primitive_render_queue_stage.mjs')}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    parts=json.loads(proc.stdout)
    source='''<template><main><button class="trigger" @click="trigger">trigger</button><button class="unused" @click="unused">unused</button><button class="recover" @click="recover">recover</button><article v-if="a">open</article><p>{{sum}}|{{a}}|{{b}}|{{first}}|{{second}}|{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+parts['injection']+'''
module.exports={data(){return {a:false,b:false,first:0,second:0,trace:'',noise:0}},computed:{sum(){return Number(this.a)+Number(this.b)}},
watch:{a(value,old){this.onA(value,old)},b(value,old){this.onB(value,old)}},methods:{
trigger(){this.a=!this.a;this.b=!this.b;this.trace+='click;'},unused(){this.noise++},
recover(){this.a=false;this.a=true;this.b=false;this.b=true;this.trace+='recover;'},
onA(value,old){this.trace+='A:'+old+'>'+value+';';localStorage.setItem('v53',String(value));this.first++},
onB(value,old){this.trace+='B:'+old+'>'+value+';';this.second++}}}</script>'''
    target='''<template><main><button class="trigger" on-click="trigger">trigger</button><button class="unused" on-click="unused">unused</button><button class="recover" on-click="recover">recover</button><article s-if="__viewA">open</article><p>{{sum}}|{{a}}|{{b}}|{{first}}|{{second}}|{{trace}}</p><pre id="fault-events"></pre></main></template><script>'''+parts['injection']+'''
const __createQueue=('''+parts['helper']+''');const san=require('san');module.exports=san.defineComponent({
initData(){return {a:false,b:false,first:0,second:0,trace:'',noise:0,__viewA:false}},computed:{sum(){return Number(this.data.get('a'))+Number(this.data.get('b'))}},
inited(){const q=__createQueue(this,[{field:'a',run:(value,old)=>this.onA(value,old)},{field:'b',run:(value,old)=>this.onB(value,old)}],['a','b','sum','first','second','trace'],()=>this.data.set('__viewA',this.data.get('a'),{silent:true}));this.__queue=q;
this.watch('a',()=>q.enqueue(0));this.watch('b',()=>q.enqueue(1));q.start()},disposed(){this.__queue.dispose()},
trigger(){this.data.set('a',!this.data.get('a'));this.data.set('b',!this.data.get('b'));this.data.set('trace',this.data.get('trace')+'click;')},unused(){this.data.set('noise',this.data.get('noise')+1)},
recover(){this.data.set('a',false);this.data.set('a',true);this.data.set('b',false);this.data.set('b',true);this.data.set('trace',this.data.get('trace')+'recover;')},
onA(value,old){this.data.set('trace',this.data.get('trace')+'A:'+old+'>'+value+';');localStorage.setItem('v53',String(value));this.data.set('first',this.data.get('first')+1)},
onB(value,old){this.data.set('trace',this.data.get('trace')+'B:'+old+'>'+value+';');this.data.set('second',this.data.get('second')+1)}})</script>'''
    if start_before_watches:target=target.replace("this.watch('a',()=>q.enqueue(0));this.watch('b',()=>q.enqueue(1));q.start()", "q.start();this.watch('a',()=>q.enqueue(0));this.watch('b',()=>q.enqueue(1))")
    return source,target,parts['scope']


class NativePrimitiveRenderQueueTests(unittest.TestCase):
    def evaluate(self,bad_order=False):
        source,target,scope=fixture(bad_order)
        self.assertFalse(scope['production_admission'])
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'failed-watch-turn','type':'click','selector':'.trigger'},
            {'name':'unrelated-field','type':'click','selector':'.unused'},
            {'name':'successful-watch-recovery','type':'click','selector':'.recover'},
        ])

    def test_real_native_watch_registration_retains_source_error_abort_and_recovery(self):
        raw=self.evaluate()
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        self.assertEqual(len(raw['vue']['snapshots']),4)
        self.assertEqual(len(raw['san']['snapshots']),4)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        after=raw['san']['snapshots'][-1]
        self.assertIn('A:false&gt;true;',str(after['dom']).replace('>','&gt;'))
        text=next(r['text'] for r in after['styles'] if r['tag']=='p')
        self.assertIn('|0|1|',text)
        self.assertEqual(text.count('A:false>true;'),1)
        self.assertTrue(any(r['tag']=='article' for r in after['styles']))

    def test_installing_observer_before_native_watches_is_not_equivalent(self):
        raw=self.evaluate(True)
        self.assertEqual(len(raw['vue']['errors']),1)
        self.assertEqual(len(raw['san']['errors']),1)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][1]['dom'],raw['san']['snapshots'][1]['dom'])['raw_metric']['distance'],0)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][-1]['dom'],raw['san']['snapshots'][-1]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
