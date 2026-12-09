"""Source-proven lost Promise.all wait, not a longer screenshot settle delay."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v35_async_aggregate_stage.mjs'
SOURCE='''<template><main><p>{{busy}}|{{done}}|{{state}}</p><button @click="start">again</button></main></template><script>module.exports={props:{fail:{default:false}},data(){return {busy:false,done:0,state:'idle'}},mounted(){this.start()},methods:{async start(){this.busy=true;try{await Promise.all([this.first(),this.second()]);this.state='ready'}catch(error){this.state=error.message}finally{this.busy=false}},first(){return new Promise(resolve=>setTimeout(()=>{this.done++;resolve()},50))},second(){return new Promise((resolve,reject)=>setTimeout(()=>{if(this.fail)reject(new Error('failed'));else{this.done++;resolve()}},70))}}}</script>'''
TARGET='''<template><main><p>{{busy}}|{{done}}|{{state}}</p><button on-click="start">again</button></main></template><script>const san=require('san');module.exports=san.defineComponent({dataTypes:{fail:san.DataTypes.bool},initData(){return {busy:false,done:0,state:'idle',fail:false}},attached(){this.start()},start(){this.data.set('busy',!0);return new Promise(resolve=>{setTimeout(()=>{try{this.first();this.second();this.data.set('state','ready')}catch(error){this.data.set('state',error.message)}finally{this.data.set('busy',!1);resolve()}},0)})},first(){return new Promise(resolve=>setTimeout(()=>{this.data.set('done',this.data.get('done')+1);resolve()},50))},second(){return new Promise((resolve,reject)=>setTimeout(()=>{if(this.data.get('fail'))reject(new Error('failed'));else{this.data.set('done',this.data.get('done')+1);resolve()}},70))}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.sourceAsyncAggregateEdits(p.source,p.code,require);let code=p.code;
for(const e of [...edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,edits}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    p=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class AsyncAggregateStageTests(unittest.TestCase):
    def test_exact_target_wrapper_is_unwrapped_and_source_wait_restored(self):
        result=propose(SOURCE,TARGET)
        self.assertEqual(len(result['edits']),1)
        self.assertIn('async start()',result['code'])
        self.assertIn('await Promise.all([this.first(), this.second()])',result['code'])
        self.assertEqual(result['code'].split('first(){return new Promise',1)[1],TARGET.split('first(){return new Promise',1)[1])
        self.assertEqual(propose(SOURCE,result['code'])['edits'],[])

    def test_changed_effect_callee_delay_resolver_and_shadowed_namespace_refuse(self):
        for source,target in ((SOURCE,TARGET.replace('this.first();this.second();','this.second();this.first();')),
            (SOURCE,TARGET.replace("'state','ready'","'state','different'")),
            (SOURCE,TARGET.replace('},0)})','},1)})')),
            (SOURCE,TARGET.replace('resolve()}},0)','resolve();resolve()}},0)')),
            (SOURCE.replace('module.exports=', 'const Promise=foreign;module.exports='),TARGET)):
            with self.subTest(target=target):self.assertEqual(propose(source,target)['edits'],[])

    def test_real_browser_pending_completion_and_rejection_paths_match(self):
        settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings);runtime['browser']['settle_ms']=10
        # Explicit completion controls avoid a 50/70-ms font/render race. These
        # are real pending/rejected Promises, not timeouts stretched until green.
        source=SOURCE.replace('<button @click="start">again</button>', '<button class="again" @click="start">again</button><button class="finish" @click="finish">finish</button>')
        target=TARGET.replace('<button on-click="start">again</button>', '<button class="again" on-click="start">again</button><button class="finish" on-click="finish">finish</button>')
        source=source.replace('first(){return new Promise(resolve=>setTimeout(()=>{this.done++;resolve()},50))}',
            'first(){return new Promise(resolve=>{this.completeFirst=()=>{this.done++;resolve()}})}')
        source=source.replace("second(){return new Promise((resolve,reject)=>setTimeout(()=>{if(this.fail)reject(new Error('failed'));else{this.done++;resolve()}},70))}",
            "second(){return new Promise((resolve,reject)=>{this.completeSecond=()=>{if(this.fail)reject(new Error('failed'));else{this.done++;resolve()}}})}")
        target=target.replace("first(){return new Promise(resolve=>setTimeout(()=>{this.data.set('done',this.data.get('done')+1);resolve()},50))}",
            "first(){return new Promise(resolve=>{this.completeFirst=()=>{this.data.set('done',this.data.get('done')+1);resolve()}})}")
        target=target.replace("second(){return new Promise((resolve,reject)=>setTimeout(()=>{if(this.data.get('fail'))reject(new Error('failed'));else{this.data.set('done',this.data.get('done')+1);resolve()}},70))}",
            "second(){return new Promise((resolve,reject)=>{this.completeSecond=()=>{if(this.data.get('fail'))reject(new Error('failed'));else{this.data.set('done',this.data.get('done')+1);resolve()}}})}")
        for name in ('source','target'):
            value=locals()[name].replace('first(){return', 'finish(){this.completeFirst();this.completeSecond()},first(){return')
            if name=='source':source=value
            else:target=value
        browser=BrowserEvaluator(settings,runtime);proposal=propose(source,target)
        self.assertEqual(len(proposal['edits']),1)
        code=proposal['code']
        for fail in (False,True):
            raw=browser.evaluate(source,code,{'fail':fail},[
                {'name':'complete-first-load','type':'click','selector':'.finish'},
                {'name':'start-again','type':'click','selector':'.again'},
                {'name':'complete-again','type':'click','selector':'.finish'}])
            for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
            for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
                self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,(fail,a['name']))

    def test_frozen_analytics_async_startup_uses_same_full_method_match(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'full_known_corpus_gate_v30/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertTrue(result['edits'])
        self.assertIn('async initializeDashboard()',result['code'])
        self.assertIn('await Promise.all([this.loadChartData(), this.loadInsights(), this.loadActivities()])',result['code'])


if __name__=='__main__':unittest.main()
