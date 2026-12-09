"""Physical CSS scope ownership, not metric or Vue-baseline relaxation."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v34_scoped_css_stage.mjs'
SOURCE='''<template><main class="app"><h1>Heading</h1><badge-card/><p class="label">Parent</p></main></template><script>const Badge={template:`<div class="badge"><span class="label">Child</span></div>`};module.exports={components:{'badge-card':Badge}}</script><style scoped>.app {padding: 20px} .label {color: rgb(190, 30, 40);font-size: 30px} .badge {border: 2px solid blue}</style>'''
TARGET='''<template><main class="app"><h1>Heading</h1><badge-card/><p class="label">Parent</p></main></template><script>const san=require('san');const Badge=san.defineComponent({template:`<div class="badge"><span class="label">Child</span></div>`});module.exports=san.defineComponent({components:{'badge-card':Badge}})</script><style>.app{padding:20px}.label{color:rgb(190,30,40);font-size:30px}.badge{border:2px solid blue}</style>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.sourceScopedStyleEdits(p.source,p.code,require);let code=p.code;
for(const e of [...edits].sort((a,b)=>b.start-a.start)){code=code.slice(0,e.start)+e.replacement+code.slice(e.end);}
process.stdout.write(JSON.stringify({code,edits}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
    return json.loads(result.stdout)


class ScopedStyleOwnershipStageTests(unittest.TestCase):
    def test_physical_scope_on_outer_native_elements_and_direct_child_root_only(self):
        result=propose(SOURCE,TARGET)
        self.assertEqual(len(result['edits']),5)
        self.assertIn('<main data-v-cm',result['code'])
        self.assertIn('<div data-v-cm',result['code'])
        self.assertIn('<span class="label">Child</span>',result['code'])
        self.assertIn('[data-v-cm',result['code'])
        self.assertEqual(propose(SOURCE,result['code'])['edits'],[])

    def test_real_browser_preserves_scoped_child_boundary_and_pixel_output(self):
        settings=load_settings(project_root=PROJECT,environ={})
        browser=BrowserEvaluator(settings,profile(settings))
        before=browser.evaluate(SOURCE,TARGET,{},[])
        after=browser.evaluate(SOURCE,propose(SOURCE,TARGET)['code'],{},[])
        for side in ('vue','san'):self.assertEqual(after[side]['errors'],[])
        self.assertGreater(before['image']['different_pixel_ratio'],0)
        self.assertEqual(after['image']['different_pixel_ratio'],0)
        self.assertEqual(after['image']['ssim'],1)
        a,b=after['vue']['snapshots'][0],after['san']['snapshots'][0]
        self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        child=next(r for r in b['styles'] if r['tag']=='span')
        self.assertEqual(child['styles']['fontSize'],'16px')

    def test_unknown_css_changes_encoded_templates_dynamic_components_and_opaque_registry_refuse(self):
        controls=[(SOURCE,TARGET.replace('font-size:30px','font-size:31px')),
            (SOURCE.replace('<style scoped>','<style>'),TARGET),
            (SOURCE.replace('.label {',':deep(.label) {'),TARGET),
            (SOURCE,TARGET.replace('<badge-card/>','<component is="badge-card"/>')),
            (SOURCE,TARGET.replace('components:{', 'mixins:[foreign],components:{')),
            (SOURCE,TARGET.replace('const Badge=', 'let Badge=').replace(';module.exports',';Badge=other;module.exports')),
            (SOURCE,TARGET.replace('<span class="label">Child</span>','<foreign-card/>'))]
        for source,target in controls:
            with self.subTest(target=target):self.assertEqual(propose(source,target)['edits'],[])

    def test_real_frozen_component_css_and_inline_ownership_are_detected_generically(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        rows=json.loads((root/'before/corpus.json').read_bytes())
        for name in ('TaskManager','MonitoringDashboard','analytics_dashboard'):
            row=next(r for r in rows if r['sample']['id']==name)
            source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
            code=(root/'full_known_corpus_gate_v30'/name/'candidate.san').read_text(encoding='utf8')
            with self.subTest(component=name):
                result=propose(source,code)
                self.assertTrue(result['edits'])
                self.assertIn('source_sfc_scoped_css_ownership_v34',{e['rule'] for e in result['edits']})
                self.assertEqual(propose(source,result['code'])['edits'],[])


if __name__=='__main__':unittest.main()
