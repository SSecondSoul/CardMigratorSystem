"""A unique inert extra wrapper is not confused with a Source-owned container."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v30_static_wrapper_stage.mjs'
SOURCE='<template><main><section><h3>Request statistics</h3><p>Ready</p></section></main></template><script>module.exports={}</script>'
TARGET='<template><main><section><div class="header"><h3>Request statistics</h3></div><p>Ready</p></section></main></template><script>const san=require("san");module.exports=san.defineComponent({})</script>'


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.sourceStaticWrapperEdits(p.source,p.code,require);let code=p.code;
for(const e of [...edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,edits}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
    return json.loads(result.stdout)


class StaticWrapperStageTests(unittest.TestCase):
    def test_unique_static_subtree_wrapper_is_removed_without_script_edits(self):
        result=propose(SOURCE,TARGET)
        self.assertEqual(len(result['edits']),2)
        self.assertEqual(result['code'].split('<script>',1)[1],TARGET.split('<script>',1)[1])
        self.assertIn('<section><h3>Request statistics</h3><p>',result['code'])
        self.assertEqual(propose(SOURCE,result['code'])['edits'],[])

    def test_unknown_effects_dynamic_structure_and_changed_static_subtree_refuse(self):
        controls=[(SOURCE,TARGET.replace('class="header"','class="header" on-click="unknown"')),
                  (SOURCE,TARGET.replace('class="header"','class="header" s-if="ready"')),
                  (SOURCE,TARGET.replace('class="header"','class="{{kind}}"')),
                  (SOURCE,TARGET.replace('Request statistics','Other heading')),
                  (SOURCE,TARGET.replace('<h3>','<h3 on-click="unknown">')),
                  (SOURCE,TARGET.replace('<div class="header">','<custom-wrapper class="header">').replace('</div>','</custom-wrapper>')),
                  (SOURCE.replace('<section>','<section v-if="ready">'),TARGET),
                  (SOURCE,TARGET.replace('<p>Ready</p>','<p><b>Ready</b></p>')),
                  (SOURCE,TARGET.replace('<p>Ready</p>','<div class="second"><p>Ready</p></div>'))]
        for source,target in controls:
            with self.subTest(source=source,target=target):self.assertEqual(propose(source,target)['edits'],[])

    def test_raw_browser_dom_matches_after_physical_unwrap(self):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,propose(SOURCE,TARGET)['code'],{},[])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)

    def test_frozen_monitoring_request_heading_restores_source_shape(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='MonitoringDashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        code=(root/'frontend_v24_remaining_three/MonitoringDashboard/candidate.san').read_text(encoding='utf-8')
        result=propose(source,code)
        self.assertEqual(len(result['edits']),2)
        self.assertEqual(propose(source,result['code'])['edits'],[])
        self.assertEqual(result['code'].split('<script>',1)[1],code.split('<script>',1)[1])
        self.assertIn('<h3>服务请求统计</h3>',result['code'])


if __name__=='__main__':unittest.main()
