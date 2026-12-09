"""Isolated source-text/one-void permutation proof; no production admission."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><label>{{name}}<input type="number" :value="count" @input="change($event)">%</label></main></template><script>module.exports={data(){return {name:'Limit',count:40}},methods:{change(event){this.count=Number(event.target.value)}}}</script>'''
TARGET='''<template><main><label><input type="number" value="{{count}}" on-input="change($event)"/>{{name}}%</label></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {name:'Limit',count:40}},change(event){this.data.set('count',Number(event.target.value))}})</script>'''


def repair(source,code):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.api));const edits=api.voidSiblingEdits(p.source,p.code,require);
let code=p.code;edits.sort((a,b)=>b.start-a.start);for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,edits}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({
        'api':str(PROJECT.parent/'experiment_runs/void_sibling_order_v9.mjs'),'source':source,'code':code}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
    return json.loads(r.stdout)


class VoidSiblingOrderStagingTests(unittest.TestCase):
    def test_only_existing_void_and_matching_text_tokens_are_reordered(self):
        r=repair(SOURCE,TARGET)
        self.assertEqual(len(r['edits']),1)
        self.assertIn('<label>{{name}}<input',r['code'])
        self.assertEqual(repair(SOURCE,r['code'])['edits'],[])
        for wrong in [TARGET.replace('{{name}}%','{{other}}%'),TARGET.replace('value="{{count}}"','value="{{other}}"'),
            TARGET.replace('change($event)','change(other)'),TARGET.replace('</label>','<br/></label>'),
            TARGET.replace('<main>','<main s-if="visible">')]:
            self.assertEqual(repair(SOURCE,wrong)['edits'],[],wrong)
        self.assertEqual(repair(SOURCE.replace('{{name}}','{{name.toUpperCase()}}'),TARGET)['edits'],[])

    def test_cooked_inline_literal_offsets_round_trip_without_rewriting_script(self):
        left=SOURCE.split('<template>')[1].split('</template>')[0]
        right=TARGET.split('<template>')[1].split('</template>')[0]
        source='<template><leaf-box/></template><script>const Leaf={name:"Leaf",data(){return {name:"Limit",count:40}},template:'+json.dumps(left)+',methods:{change(event){this.count=Number(event.target.value)}}};module.exports={components:{"leaf-box":Leaf}}</script>'
        target='<template><leaf-box/></template><script>const san=require("san");const Leaf=san.defineComponent({name:"Leaf",initData(){return {name:"Limit",count:40}},template:'+json.dumps(right)+',change(event){this.data.set("count",Number(event.target.value))}});module.exports=san.defineComponent({components:{"leaf-box":Leaf}})</script>'
        r=repair(source,target)
        self.assertEqual(len(r['edits']),1)
        self.assertEqual(repair(source,r['code'])['edits'],[])
        self.assertIn('change(event){this.data.set("count",Number(event.target.value))}',r['code'])
        settings=load_settings(project_root=PROJECT,environ={})
        self.assertEqual(target_syntax(settings,source,r['code'],normalize=False)['status'],'pass')

    def test_frozen_failure_has_one_proven_header_permutation_without_script_changes(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        records=json.loads((root/'before/corpus.json').read_text(encoding='utf-8'))
        row=next(r for r in records if r['sample']['id']=='gradebook_matrix')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        code=(root/'table_row_loop_owner_replay_v8/gradebook_matrix/candidate.san').read_text(encoding='utf-8')
        result=repair(source,code)
        self.assertEqual(len(result['edits']),1)
        self.assertEqual(code.split('<script>',1)[1],result['code'].split('<script>',1)[1])
        self.assertIn('{{ assignment.label }}<input',result['code'])
        self.assertEqual(repair(source,result['code'])['edits'],[])

    def test_browser_text_and_live_input_survive_an_update(self):
        r=repair(SOURCE,TARGET)
        self.assertEqual(len(r['edits']),1)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'change-number','type':'input','selector':'input','value':'62'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        # Root-identifier HTML value reflection is an existing independent
        # strict-policy contract; compare sibling order and live value here.
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            def labels(n):return [n.get('tag'),n.get('label','').split('|')[0],[labels(c) for c in n.get('children',[])]]
            self.assertEqual(labels(a['dom']),labels(b['dom']))
        for side in ('vue','san'):
            values=[next(n['value'] for n in frame['styles'] if n['tag']=='input') for frame in raw[side]['snapshots']]
            self.assertEqual(values,['40','62'])


if __name__=='__main__':unittest.main()
