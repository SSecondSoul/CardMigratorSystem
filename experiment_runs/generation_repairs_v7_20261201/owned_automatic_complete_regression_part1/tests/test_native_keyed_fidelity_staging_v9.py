"""Physical native attributes for closed ordinary-data keyed reads; staged."""
import json
import subprocess
import unittest
from pathlib import Path
from test_modular_system import PROJECT
from test_void_sibling_order_staging_v9 import repair as reorder
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><div v-for="row in rows" :key="row.id"><label v-for="column in columns" :key="column.key"><input type="number" :value="row.values[column.key]" :class="tone(row.values[column.key])" @input="change($event)"></label></div></main></template><script>module.exports={data(){return {rows:[{id:1,values:{a:40}}],columns:[{key:'a'}]}},methods:{tone(value){return value>=90?'high':''},change(event){this.rows=[{id:1,values:{a:Number(event.target.value)}}]}}}</script>'''
TARGET='''<template><main><div s-for="row in rows trackby row.id"><label s-for="column in columns trackby column.key"><input type="number" value="{{row.values[column.key]}}" class="{{tone(row.values[column.key])}}" on-input="change($event)"/></label></div></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,values:{a:40}}],columns:[{key:'a'}]}},tone(input){return input>=90?"high":""},change(event){this.data.set('rows',[{id:1,values:{a:Number(event.target.value)}}])}})</script>'''
RULE='source_owned_finite_helper_class_presence_v9'


def repair(source,code):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.api));const edits=api.nativeFidelityEdits(p.source,p.code,require);
let code=p.code;edits.sort((a,b)=>b.start-a.start);for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,edits}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({
        'api':str(PROJECT.parent/'experiment_runs/attribute_syntax_keyed_v9.mjs'),'source':source,'code':code}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
    return json.loads(r.stdout)


class NativeKeyedFidelityStagingTests(unittest.TestCase):
    def test_keyed_value_and_normalized_finite_helper_are_reflected_without_script_changes(self):
        for old,new in [('tone','tone'),('tone','getLevel')]:
            source=SOURCE.replace(old,new);target=TARGET.replace(old,new)
            r=repair(source,target)
            self.assertIn(RULE,[e['rule'] for e in r['edits']])
            self.assertIn('source_ordinary_keyed_value_reflection_v9',[e['rule'] for e in r['edits']])
            self.assertTrue(all('not_arbitrary_getters_proxies' in e['proof_scope'] for e in r['edits'] if e['rule'].endswith('_v9')))
            self.assertIn('VALUE="{{row.values[column.key]}}"',r['code'])
            self.assertIn('className="{{'+new+'(row.values[column.key])}}"',r['code'])
            self.assertEqual(r['code'].split('<script>',1)[1],target.split('<script>',1)[1])
            self.assertEqual(repair(source,r['code'])['edits'],[])

    def test_unknown_coercion_captures_runtime_shadowing_and_wrong_helper_are_not_certified(self):
        for source,target in [(SOURCE.replace("a:40","get a(){return 40}"),TARGET),
            (SOURCE.replace("values:{a:40}","values:new Proxy({a:40},{})"),TARGET),
            (SOURCE.replace('module.exports=','const Number=unknown;module.exports='),TARGET),
            (SOURCE.replace("columns:[{key:'a'}]","columns:external()"),TARGET),
            (SOURCE.replace("key:'a'","key:{toString(){return 'a'}}"),TARGET),
            (SOURCE,TARGET.replace('input>=90','input>=89')),
            (SOURCE,TARGET.replace('change(event){','attached(){this.tone=()=>"wrong"},change(event){')),
            (SOURCE.replace('column.key','resolve(column)'),TARGET.replace('column.key','resolve(column)'))]:
            self.assertNotIn(RULE,[e['rule'] for e in repair(source,target)['edits']],source)

    def test_existing_identifier_helper_serializer_does_not_receive_a_second_alias(self):
        source=SOURCE.replace('tone(row.values[column.key])','tone(row)').replace('value>=90','value.id>=90')
        target=TARGET.replace('tone(row.values[column.key])','tone(row)').replace('input>=90','input.id>=90')
        r=repair(source,target)
        self.assertNotIn(RULE,[e['rule'] for e in r['edits']])
        self.assertIn('source_finite_class_serialization_v19',[e['rule'] for e in r['edits']])
        self.assertEqual(r['code'].count('className='),1)
        self.assertEqual(repair(source,r['code'])['edits'],[])

    def test_raw_attributes_and_controls_match_before_and_after_input(self):
        r=repair(SOURCE,TARGET)
        self.assertIn(RULE,[e['rule'] for e in r['edits']])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'new-score','type':'input','selector':'input','value':'95'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual([next(n['value'] for n in s['styles'] if n['tag']=='input') for s in raw[side]['snapshots']],['40','95'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_frozen_matrix_keeps_strict_dom_comparison_without_ignoring_attributes(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        records=json.loads((folder/'before/corpus.json').read_text(encoding='utf-8'))
        row=next(r for r in records if r['sample']['id']=='gradebook_matrix')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        previous=(folder/'table_row_loop_owner_replay_v8/gradebook_matrix/candidate.san').read_text(encoding='utf-8')
        r=repair(source,reorder(source,previous)['code'])
        self.assertIn(RULE,[e['rule'] for e in r['edits']])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,r['code'],{},[
            {'name':'edit-weight','type':'input','selector':'thead input','value':'50'},
            {'name':'edit-grade','type':'input','selector':'tbody tr:first-of-type td input','value':'99'},
            {'name':'sort-score','type':'select','selector':'.toolbar select','value':'score'},
            {'name':'filter-failing','type':'click','selector':'input[type=checkbox]'},
            {'name':'publish','type':'click','selector':'header button'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),6)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
            av=[(n['path'],n['tag'],n['value'],n['checked'],n['selected_values']) for n in a['styles'] if n['tag'] in ['input','select']]
            bv=[(n['path'],n['tag'],n['value'],n['checked'],n['selected_values']) for n in b['styles'] if n['tag'] in ['input','select']]
            self.assertEqual(av,bv,a['name'])


if __name__=='__main__':unittest.main()
