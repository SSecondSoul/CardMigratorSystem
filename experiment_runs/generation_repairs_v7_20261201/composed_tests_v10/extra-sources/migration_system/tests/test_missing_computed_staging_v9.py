"""A missing getter is reconstructed only from a closed readonly source body."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><span v-for="row in visible" :key="row.id">{{row.label}}</span><button @click="toggle">toggle</button></main></template><script>module.exports={data(){return {rows:[{id:1,label:'apple',done:false},{id:2,label:'pear',done:true}],query:'',active:false}},computed:{visible(){let result=[...this.rows];if(this.active){result=result.filter(row=>!this.isDone(row))}if(this.query){const term=this.query.toLowerCase();result=result.filter(row=>row.label.toLowerCase().includes(term))}return result}},methods:{isDone(row){return row.done},toggle(){this.active=!this.active}}}</script>'''
TARGET='''<template><main><span s-for="row in visible trackby row.id">{{row.label}}</span><button on-click="toggle">toggle</button></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,label:'apple',done:false},{id:2,label:'pear',done:true}],query:'',active:false}},isDone(row){return row.done},toggle(){this.data.set('active',!this.data.get('active'))}})</script>'''
RULE='restored_source_missing_readonly_computed_v9'


def repair(source,code,execute=True):
    script=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8'));
const api=require(p.api)(require);process.stdout.write(JSON.stringify(api.run(p.source,p.code,p.repair)));'''
    r=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({
        'api':str(PROJECT.parent/'experiment_runs/missing_computed_v9.cjs'),'source':source,'code':code,'repair':execute}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
    return json.loads(r.stdout)


class MissingComputedStagingTests(unittest.TestCase):
    def test_closed_full_getter_uses_lexical_helper_and_keeps_public_method(self):
        r=repair(SOURCE,TARGET)
        self.assertNotIn('error',r,r)
        self.assertIn(RULE,r['changes'],r)
        self.assertIn('__sourceMissingComputedHelper0',r['code'])
        self.assertIn('isDone(row){return row.done}',r['code'])
        self.assertEqual(repair(SOURCE,r['code'])['changes'],[])
        inspected=repair(SOURCE,r['code'],False)
        self.assertTrue(inspected['proofs'][0]['landed'],inspected)
        self.assertEqual(repair(SOURCE,TARGET,False)['code'],TARGET)
        self.assertFalse(r['production_admission'])

    def test_complete_body_proof_detects_later_drift_without_overwriting_unknown_code(self):
        r=repair(SOURCE,TARGET)
        changed=r['code'].replace('return row.done;','return !row.done;',1)
        self.assertNotEqual(changed,r['code'])
        checked=repair(SOURCE,changed)
        self.assertEqual(checked['code'],changed)
        self.assertEqual(checked['changes'],[])
        self.assertIn('source_readonly_computed_repair_drift',[r['code'] for r in checked['findings']])
        self.assertFalse(checked['proofs'][0]['landed'])

    def test_wrong_existing_getter_method_and_unsafe_source_are_not_overwritten(self):
        for source,code in [(SOURCE,TARGET.replace('initData(){','computed:{visible(){return []}},initData(){')),
            (SOURCE,TARGET.replace('initData(){','visible(){return []},initData(){')),
            (SOURCE.replace('let result=',"this.rows.push({id:3});let result="),TARGET),
            (SOURCE.replace('return row.done','this.active=true;return row.done'),TARGET),
            (SOURCE.replace('return row.done','return this.isDone(row)'),TARGET),
            (SOURCE.replace("const term=this.query.toLowerCase()","const term=external()"),TARGET),
            (SOURCE.replace("label:'apple'","label:{toLowerCase(){this.called=true;return 'apple'}}"),TARGET),
            (SOURCE.replace("label:'apple'","label:{valueOf(){this.called=true;return 'apple'}}"),TARGET),
            (SOURCE.replace('toggle(){','toggle(){Object.defineProperty(this.rows[0],\"label\",{get(){return external()}});'),TARGET),
            (SOURCE,TARGET.replace("rows:[{id:1,label:'apple',done:false},{id:2,label:'pear',done:true}]","rows:null")),
            (SOURCE.replace('module.exports=','const Date=outside;module.exports='),TARGET)]:
            self.assertNotIn(RULE,repair(source,code)['changes'],(source,code))

    def test_real_filter_updates_after_missing_getter_is_added(self):
        r=repair(SOURCE,TARGET)
        self.assertIn(RULE,r['changes'],r)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'active','type':'click','selector':'button'},
            {'name':'all','type':'click','selector':'button'}])
        def walk(n):
            yield n
            for c in n.get('children',[]):yield from walk(c)
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual([sum(n.get('tag')=='span' for n in walk(s['dom'])) for s in raw[side]['snapshots']],[2,1,2])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_both_frozen_missing_filters_are_generic_source_shapes(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        records=json.loads((folder/'before/corpus.json').read_text(encoding='utf-8'))
        for name,computed in [('TaskManager','filteredTasks'),('analytics_dashboard','filteredActivities')]:
            row=next(r for r in records if r['sample']['id']==name)
            source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
            code=(folder/'full_known_corpus_gate_v7'/name/'candidate.san').read_text(encoding='utf-8')
            r=repair(source,code)
            self.assertIn(RULE,r['changes'],(name,r))
            self.assertIn(computed+'()',r['code'])
            self.assertEqual(repair(source,r['code'])['changes'],[],name)

    def test_fresh_local_date_helper_runs_inside_san_computed_without_instance_lookup(self):
        old="{id:1,label:'apple',done:false},{id:2,label:'pear',done:true}"
        values="{id:1,label:'apple',done:false,due:'2000-01-01'},{id:2,label:'pear',done:false,due:'2100-01-01'}"
        helper="if(row.done||!row.due)return true;const due=new Date(row.due);const now=new Date();now.setHours(0,0,0,0);return due<now"
        source=SOURCE.replace(old,values).replace('return row.done',helper)
        code=TARGET.replace(old,values).replace('return row.done',helper)
        r=repair(source,code)
        self.assertIn(RULE,r['changes'],r)
        self.assertIn('isDone',r['proofs'][0]['helpers'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,r['code'],{},[
            {'name':'not-overdue','type':'click','selector':'button'},
            {'name':'all-again','type':'click','selector':'button'}])
        def spans(n):
            return ([n['children'][0]['label']] if n.get('tag')=='span' else [])+[label for c in n.get('children',[]) for label in spans(c)]
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual([spans(s['dom']) for s in raw[side]['snapshots']],
                [['#text:apple','#text:pear'],['#text:pear'],['#text:apple','#text:pear']])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
