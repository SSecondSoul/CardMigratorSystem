"""Sequential await is not concurrent launch or a synthetic timer wrapper."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v44_sequential_async_stage.mjs'
SOURCE='''<template><main><button class="start" @click="run">start</button><button class="first" @click="finishFirst">first</button><button class="second" @click="finishSecond">second</button><button class="reject" @click="failFirst">reject</button><p>{{phase}}|{{trace}}</p></main></template><script>
module.exports={data(){return {phase:'new',events:[],firstResolve:null,firstReject:null,secondResolve:null}},computed:{trace(){return this.events.join('|')}},methods:{
async run(){this.record('start');try{this.phase='loading';await this.first();await this.second();this.record('done')}catch(error){this.record('error:'+error.message)}finally{this.phase='settled'}},
first(){this.record('first');return new Promise((resolve,reject)=>{this.firstResolve=()=>{this.record('first-done');resolve()};this.firstReject=()=>reject(Error('failed'))})},
second(){this.record('second');return new Promise(resolve=>{this.secondResolve=()=>{this.record('second-done');resolve()}})},
finishFirst(){this.firstResolve()},finishSecond(){this.secondResolve()},failFirst(){this.firstReject()},record(value){this.events=[...this.events,value]}}}</script>'''
TARGET='''<template><main><button class="start" on-click="run">start</button><button class="first" on-click="finishFirst">first</button><button class="second" on-click="finishSecond">second</button><button class="reject" on-click="failFirst">reject</button><p>{{phase}}|{{trace}}</p></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {phase:'new',events:[],firstResolve:null,firstReject:null,secondResolve:null}},computed:{trace(){return this.data.get('events').join('|')}},
run(){this.record('start');return new Promise(resolve=>{setTimeout(()=>{try{this.data.set('phase','loading');this.first();this.second();this.record('done')}catch(error){this.record('error:'+error.message)}finally{this.data.set('phase','settled');resolve()}},0)})},
first(){this.record('first');return new Promise((resolve,reject)=>{this.data.set('firstResolve',()=>{this.record('first-done');resolve()});this.data.set('firstReject',()=>reject(Error('failed')))})},
second(){this.record('second');return new Promise(resolve=>{this.data.set('secondResolve',()=>{this.record('second-done');resolve()})})},
finishFirst(){this.data.get('firstResolve')()},finishSecond(){this.data.get('secondResolve')()},failFirst(){this.data.get('firstReject')()},record(value){this.data.set('events',[...this.data.get('events'),value])}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),plan=api.sequentialAsyncPlan(p.source,p.code,require);let code=p.code;
for(const e of [...plan.edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({...plan,code}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    p=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(source=source,code=code,stage=str(STAGE))),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class SequentialAsyncStageTests(unittest.TestCase):
    PRODUCTION_ADMISSION=False
    def test_full_existing_caller_restores_sequential_waits_and_finally_without_changing_callees(self):
        result=propose(SOURCE,TARGET)
        self.assertEqual(len(result['edits']),1,result)
        self.assertEqual(result['production_admission'],self.PRODUCTION_ADMISSION)
        self.assertEqual(result['proofs'][0]['wait_count'],2)
        self.assertIn('await this.first()',result['code'])
        self.assertIn('await this.second()',result['code'])
        self.assertIn("first(){this.record('first');return new Promise((resolve,reject)=>",result['code'])
        self.assertEqual(propose(SOURCE,result['code'])['edits'],[])

    def test_existing_async_caller_with_only_lost_waits_uses_the_same_full_match(self):
        target=TARGET.replace("run(){this.record('start');return new Promise(resolve=>{setTimeout(()=>{try{",
            "async run(){this.record('start');try{").replace(";resolve()}},0)})}","}}",1)
        result=propose(SOURCE,target)
        self.assertEqual(len(result['edits']),1,result)
        self.assertEqual(result['proofs'][0]['wrapper'],'already_async_caller')

    def test_actual_frozen_sequential_refresh_is_detected_without_name_special_cases(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'full_known_corpus_gate_v38/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertEqual([e['method'] for e in result['edits']],['autoRefresh'])
        self.assertEqual(result['proofs'][0]['wait_count'],3)

    def test_changed_order_effects_timer_resolver_and_shadowed_runtime_are_not_rewritten(self):
        targets=[TARGET.replace('this.first();this.second();','this.second();this.first();'),
            TARGET.replace("this.record('done')","this.record('wrong')"),
            TARGET.replace('},0)','},20)'),
            TARGET.replace(';resolve()}',';resolve();resolve()}'),
            TARGET.replace("const san=require('san');","const Promise={};const san=require('san');"),
            TARGET.replace("this.data.set('phase','loading')","this.data.set('phase.extra','loading')")]
        for target in targets:
            with self.subTest(target=target[:30]):self.assertEqual(propose(SOURCE,target)['edits'],[])

    def assert_browser(self,actions):
        result=propose(SOURCE,TARGET);self.assertTrue(result['edits'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},actions)
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),len(raw['san']['snapshots']))
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        return raw

    def test_real_pending_operations_start_in_order_and_finally_waits_for_second(self):
        raw=self.assert_browser([{'name':'pending-first','type':'click','selector':'.start'},
            {'name':'pending-second','type':'click','selector':'.first'},
            {'name':'completed','type':'click','selector':'.second'}])
        pending=next(row['text'] for row in raw['san']['snapshots'][1]['styles'] if row['tag']=='p')
        self.assertEqual(pending,'loading|start|first')
        self.assertIn('settled|start|first|first-done|second|second-done|done',str(raw['san']['snapshots'][-1]['dom']))

    def test_real_rejection_enters_catch_without_starting_later_operation(self):
        raw=self.assert_browser([{'name':'pending-first','type':'click','selector':'.start'},
            {'name':'rejected','type':'click','selector':'.reject'}])
        self.assertIn('settled|start|first|error:failed',str(raw['san']['snapshots'][-1]['dom']))

    def test_original_zero_timer_wrapper_is_a_real_pending_order_counterexample(self):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,TARGET,{},[
            {'name':'both-pages-started','type':'click','selector':'.start'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        a=raw['vue']['snapshots'][-1]['dom'];b=raw['san']['snapshots'][-1]['dom']
        self.assertGreater(compare_dom(a,b)['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
