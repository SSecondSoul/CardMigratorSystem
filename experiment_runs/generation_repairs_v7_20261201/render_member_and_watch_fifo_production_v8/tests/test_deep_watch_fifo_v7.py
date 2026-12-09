"""Vue 3 same-instance default/pre watcher order follows enqueue order."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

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


if __name__=='__main__':unittest.main()
