"""Runtime evidence for extending, not blindly reusing, the deep-watch queue.

This is a scheduler capability probe, not a production recognition/repair rule.
Shallow primitive watchers need old/latest equality and NaN handling as well as
the existing declaration-order coalescing and disposal machinery.
"""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

TEMPLATE='<main><b>{{count}}</b><button @click="flip">flip</button><button @click="advance">next</button><button @click="nan">nan</button></main>'
DATA='{value:0,count:0}'
SOURCE='<template>'+TEMPLATE+'</template><script>module.exports={data(){return '+DATA+'},watch:{value(){this.assign("count",this.count+1)}},created(){this.assign("value",1)},methods:{assign(key,value){this[key]=value},flip(){this.assign("value",2);this.assign("value",1)},advance(){this.assign("value",2)},nan(){this.assign("value",NaN);this.assign("value",NaN)}}}</script>'


def target(guard):
    builder=r'''const fs=require('fs'),p=require('@babel/parser'),g=require('@babel/generator').default;
const {inspection}=require('./migration_pipeline/utils/source_parent_watch_semantics.cjs');
const v=JSON.parse(fs.readFileSync(0,'utf8'));
const handler=p.parseExpression('({value(){this.assign("count",this.count+1)}})').properties[0];
const init=inspection.callbacks({rows:[{field:'value',handler}],fields:new Set(['value','count'])},null);
if(v.guard){
 init.body.body.unshift(p.parse('const previous=[this.data.get("value")];').program.body[0]);
 const handlers=init.body.body.find(s=>s.type==='VariableDeclaration'&&s.declarations.some(d=>d.id.name==='handlers')).declarations.find(d=>d.id.name==='handlers');
 handlers.init.elements[0].body.body.unshift(...p.parse('const current=this.data.get("value");if(!((current!==previous[0]&&(current===current||previous[0]===previous[0]))||(current!==null&&typeof current==="object")))return;previous[0]=current;',{allowReturnOutsideFunction:true}).program.body);
}
init.body.body.push(p.parse('this.assign("value",1);').program.body[0]);
process.stdout.write(g(init).code);'''
    result=subprocess.run(['node','-e',builder],cwd=PROJECT/'engine',input=json.dumps({'guard':guard}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
    return '<template>'+TEMPLATE.replace('@click','on-click')+'</template><script>const san=require("san");module.exports=san.defineComponent({initData(){return '+DATA+'},'+result.stdout+',disposed(){this.__sourceParentWatchDispose_v1()},assign(key,value){this.data.set(key,value)},flip(){this.assign("value",2);this.assign("value",1)},advance(){this.assign("value",2)},nan(){this.assign("value",NaN);this.assign("value",NaN)}})</script>'


class ShallowWatchRuntimeTests(unittest.TestCase):
    def evaluate(self,guard):
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,target(guard),{},[
            {'name':'flip','type':'click','selector':'button:first-of-type'},
            {'name':'advance','type':'click','selector':'button:nth-of-type(2)'},
            {'name':'nan','type':'click','selector':'button:last-of-type'},
            {'name':'same-nan','type':'click','selector':'button:last-of-type'}])

    def test_latest_value_guard_preserves_initial_registration_coalescing_and_nan(self):
        raw=self.evaluate(True)
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),5)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])

    def test_object_watch_queue_without_primitive_equality_guard_is_not_equivalent(self):
        raw=self.evaluate(False)
        self.assertEqual(raw['san']['errors'],[])
        a,b=raw['vue']['snapshots'][1],raw['san']['snapshots'][1]
        self.assertGreater(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0)


if __name__=='__main__':unittest.main()
