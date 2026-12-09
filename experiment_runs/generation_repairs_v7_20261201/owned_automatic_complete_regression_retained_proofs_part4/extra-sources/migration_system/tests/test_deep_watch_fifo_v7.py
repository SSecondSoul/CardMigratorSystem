"""Vue 3 same-instance default/pre watcher order follows enqueue order."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from test_reused_source_contract_witnesses_v17 import parent_watch,inspect

TEMPLATE='<main><b>{{last}}</b><button @click="change">both</button><button @click="one">one</button></main>'
SOURCE='<template>'+TEMPLATE+'</template><script>module.exports={data(){return {left:[],right:[],last:"none"}},watch:{left:{handler(){this.leftChanged()},deep:true},right:{handler(){this.rightChanged()},deep:true}},mounted(){},beforeDestroy(){},methods:{leftChanged(){this.last="left"},rightChanged(){this.last="right"},change(){this.right.push(1);this.left.push(1)},one(){this.right.push(1)}}}</script>'


def generated():
    code=r'''const p=require('@babel/parser'),g=require('@babel/generator').default;
const {inspection}=require('./migration_pipeline/utils/source_parent_watch_semantics.cjs');
const handlers=p.parseExpression('({left(){this.leftChanged()},right(){this.rightChanged()}})').properties;
const init=inspection.callbacks({rows:handlers.map(handler=>({field:handler.key.name,handler})),fields:new Set(['left','right','last'])},null);
process.stdout.write(g(init).code);'''
    result=subprocess.run(['node','-e',code],cwd=PROJECT/'engine',text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
    return '<template>'+TEMPLATE.replace('@click','on-click')+'</template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {left:[],right:[],last:"none"}},'+result.stdout+',attached(){},disposed(){this.__sourceParentWatchDispose_v1()},leftChanged(){this.data.set("last","left")},rightChanged(){this.data.set("last","right")},change(){this.data.set("right",this.data.get("right").concat(1));this.data.set("left",this.data.get("left").concat(1))},one(){this.data.set("right",this.data.get("right").concat(1))}})</script>'


class DeepWatchFifoTests(unittest.TestCase):
    def compare(self,selector):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,generated(),{},[
            {'name':'change','type':'click','selector':selector}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,
                json.dumps({'action':a['name'],'source':a['dom'],'target':b['dom']},ensure_ascii=True))

    def test_same_component_watchers_preserve_reverse_declaration_enqueue_order(self):
        self.compare('button:first-of-type')

    def test_single_queued_watcher_still_runs_once(self):
        self.compare('button:last-of-type')

    def test_only_exact_old_generated_scheduler_is_physically_upgraded(self):
        code,source=parent_watch()
        current=inspect('source_parent_watch_semantics',code,source,True)['code']
        program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8')),parser=require('@babel/parser'),g=require('@babel/generator').default;
const {parse}=require('@vue/compiler-sfc'),{sourceParent}=require('./migration_pipeline/utils/source_render_call_semantics.cjs');
const {parentOf}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),{inspection}=require('./migration_pipeline/utils/source_parent_watch_semantics.cjs');
const a=parse(p.source).descriptor.script,b=parse(p.code).descriptor.script,src=sourceParent(parser.parse(a.content,{sourceType:'unambiguous'})),dst=parentOf(parser.parse(b.content,{sourceType:'unambiguous'}));
const old=inspection.callbacks(inspection.sourceSpec(src),dst,true),node=dst.properties.find(n=>n.key.name==='inited');
process.stdout.write(p.code.slice(0,b.loc.start.offset+node.start)+g(old).code+p.code.slice(b.loc.start.offset+node.end));'''
        result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':current}),
            text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
        legacy=result.stdout
        self.assertIn('queue.sort',legacy)
        before=inspect('source_parent_watch_semantics',legacy,source)
        self.assertIn('source_parent_watch_not_landed',{f['code'] for f in before['findings']})
        self.assertTrue(before['proofs'][0]['legacy_queue_requires_physical_upgrade'])
        repaired=inspect('source_parent_watch_semantics',legacy,source,True)
        self.assertIn('restored_source_parent_async_watch_group',repaired['changes'])
        self.assertNotIn('queue.sort',repaired['code'])
        self.assertEqual(inspect('source_parent_watch_semantics',repaired['code'],source,True)['code'],repaired['code'])
        wrong=legacy.replace('flushing = true;','flushing = true;window.extra();')
        self.assertNotEqual(wrong,legacy)
        self.assertEqual(inspect('source_parent_watch_semantics',wrong,source,True)['code'],wrong)


if __name__=='__main__':unittest.main()
