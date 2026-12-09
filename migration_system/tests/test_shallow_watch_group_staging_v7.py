"""Staged scheduler: ordering, coalescing, NaN and per-instance isolation.

This does not assert that the production validator or repair path admits it yet.
"""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGED=PROJECT.parent/'experiment_runs/shallow_watch_group_v7.cjs'


def build(handlers,fields):
    script=r'''const fs=require('fs'),p=require('@babel/parser'),g=require('@babel/generator').default;
const input=JSON.parse(fs.readFileSync(0,'utf8')),api=require(input.path)(require);
const props=p.parseExpression('({'+input.handlers+'})').properties;
try{const r=api.build(props.map(handler=>({field:handler.key.name,handler})),input.fields,['assign']);
process.stdout.write(JSON.stringify({code:r.code,cleanup:g(r.cleanup).code,scope:r.scope,production_admission:r.production_admission}));}
catch(e){process.stdout.write(JSON.stringify({error:e.message}));}'''
    result=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'path':str(STAGED),'handlers':handlers,'fields':fields}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
    return json.loads(result.stdout)


class ShallowWatchGroupStagingTests(unittest.TestCase):
    def test_source_callback_values_not_names_control_admission(self):
        good=build('value(){this.assign("flag",false)},other(){this.assign("items",[])}',['value','other','flag','items'])
        self.assertIn('code',good,good)
        self.assertFalse(good['production_admission'])
        for handler in ['value(){this.assign("value",1)}','value(arg){this.assign("flag",false)}',
            'value(){this.assign("flag",outside)}','value(){this.assign("flag",this.other)}',
            'value(){this.send("flag",false)}','value(){this.flag=false}',
            'value(){localStorage.setItem("x","y")}']:
            self.assertIn('error',build(handler,['value','other','flag']))

    def test_default_async_order_latest_equality_and_nan_match_vue(self):
        handlers='value(){this.assign("first",false);this.assign("last",1)},other(){this.assign("second",false);this.assign("last",2)}'
        queue=build(handlers,['value','other','first','second','last'])
        self.assertIn('code',queue,queue)
        template='<main><b>{{first}}</b><i>{{second}}</i><em>{{last}}</em><button @click="change">change</button><button @click="flip">flip</button><button @click="nan">nan</button></main>'
        factory='return {value:0,other:0,first:true,second:true,last:0}'
        source='<template>'+template+'</template><script>module.exports={data(){'+factory+'},watch:{'+handlers+'},created(){this.assign("value",1)},methods:{assign(key,value){this[key]=value},change(){this.assign("other",1);this.assign("value",2)},flip(){this.assign("first",true);this.assign("value",3);this.assign("value",2)},nan(){this.assign("value",NaN);this.assign("value",NaN)}}}</script>'
        target='<template>'+template.replace('@click','on-click')+'</template><script>const san=require("san");module.exports=san.defineComponent({initData(){'+factory+'},inited(){'+queue['code']+'this.assign("value",1)},disposed(){'+queue['cleanup']+'},assign(key,value){this.data.set(key,value)},change(){this.assign("other",1);this.assign("value",2)},flip(){this.assign("first",true);this.assign("value",3);this.assign("value",2)},nan(){this.assign("value",NaN);this.assign("value",NaN)}})</script>'
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'change','type':'click','selector':'button:first-of-type'},
            {'name':'flip','type':'click','selector':'button:nth-of-type(2)'},
            {'name':'nan','type':'click','selector':'button:last-of-type'},
            {'name':'same-nan','type':'click','selector':'button:last-of-type'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),5)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,
                json.dumps({'action':a['name'],'source':a['dom'],'target':b['dom']},ensure_ascii=True))

    def test_two_child_instances_do_not_share_scheduler_or_previous_value_state(self):
        queue=build('value(){this.assign("flag",false)}',['value','flag'])
        self.assertIn('code',queue,queue)
        template='<section><b>{{flag}}</b><button @click="change">change</button></section>'
        source_child='{template:'+json.dumps(template)+',data(){return {value:0,flag:true}},watch:{value(){this.assign("flag",false)}},methods:{assign(key,value){this[key]=value},change(){this.assign("value",1)}}}'
        target_child='{template:'+json.dumps(template.replace('@click','on-click'))+',initData(){return {value:0,flag:true}},inited(){'+queue['code']+'},disposed(){'+queue['cleanup']+'},assign(key,value){this.data.set(key,value)},change(){this.assign("value",1)}}'
        outer='<main><first-card/><second-card/></main>'
        source='<template>'+outer+'</template><script>const Child='+source_child+';module.exports={components:{FirstCard:Child,SecondCard:Child}}</script>'
        target='<template>'+outer+'</template><script>const san=require("san");const Child=san.defineComponent('+target_child+');module.exports=san.defineComponent({components:{"first-card":Child,"second-card":Child}})</script>'
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'first-only','type':'click','selector':'section:first-of-type button'},
            {'name':'second','type':'click','selector':'section:nth-of-type(2) button'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
