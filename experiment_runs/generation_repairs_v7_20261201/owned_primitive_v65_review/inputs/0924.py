"""Literal !0/!1 are inert bootstrap values, not unknown initialization effects."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/inline_initial_state_v17.mjs'
SOURCE='''<template><main><flag-card title="ready"/></main></template><script>
const Flag={name:'Flag',props:['title'],data(){return {active:false}},methods:{activate(){this.active=true}},template:`<button @click="activate">{{active}}</button>`};
module.exports={components:{'flag-card':Flag}};</script>'''
TARGET='''<template><main><flag-card title="ready"/></main></template><script>
const san=require('san');const Flag=san.defineComponent({name:'Flag',dataTypes:{title:san.DataTypes.any},initData(){return {title:'',spare:!1}},activate(){this.data.set('active',true)},template:`<button on-click="activate">{{active}}</button>`});
module.exports=san.defineComponent({components:{'flag-card':Flag}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.inlineInitialStateEdits(p.source,p.code,require);let code=p.code;
for(const e of [...edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,edits,production_admission:false}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
        input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(r.stdout)


class InlineLiteralStateStagingTests(unittest.TestCase):
    def test_negated_primitive_literals_do_not_prevent_missing_source_state_recovery(self):
        for literal in ('!0','!1','!false','!true','!null','!""'):
            target=TARGET.replace('!1',literal)
            r=propose(SOURCE,target)
            self.assertTrue(r['edits'],literal)
            self.assertIn('active: false',r['code'])
            self.assertEqual(propose(SOURCE,r['code'])['edits'],[])

    def test_unknown_negated_reads_and_calls_are_never_discarded_or_executed(self):
        for value in ('!this.unknown','!outside()','!record.value','!Object.create(null)'):
            self.assertEqual(propose(SOURCE,TARGET.replace('!1',value))['edits'],[])

    def test_declared_prop_store_keys_do_not_confuse_the_component_instance_namespace(self):
        source=SOURCE.replace("props:['title']", "props:['data']")
        target=TARGET.replace('title:san.DataTypes.any','data:san.DataTypes.any').replace("title:''",'data:[]')
        self.assertTrue(propose(source,target)['edits'])
        self.assertEqual(propose(SOURCE,target)['edits'],[]) # data was not declared by this source.

    def test_browser_initial_false_text_and_click_match(self):
        r=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'activate','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_real_frozen_child_gets_only_its_missing_literal_hover_state(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v14_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf-8')
        r=propose(source,target)
        self.assertTrue(r['edits'])
        self.assertIn('hoveredIndex: null',r['code'])
        self.assertEqual(propose(source,r['code'])['edits'],[])


if __name__=='__main__':unittest.main()
