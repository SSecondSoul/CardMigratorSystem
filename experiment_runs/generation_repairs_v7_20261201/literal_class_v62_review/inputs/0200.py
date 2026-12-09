"""The staged emitter must use Source proof and retain independent failures."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_primitive_watch_registration_staging_v43 import SOURCE,TARGET
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.config import load_settings
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


def propose(source,code,fields):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(api.primitiveRenderPlan(p.source,p.code,{renderFields:p.fields},require)));})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,'fields':fields,
        'stage':str(PROJECT.parent/'experiment_runs/v55_primitive_watch_render_emitter_stage.mjs')}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


class PrimitiveWatchRenderEmitterTests(unittest.TestCase):
    def test_existing_target_writers_and_callbacks_remain_source_matched(self):
        plan=propose(SOURCE,TARGET,['a','b','eventText'])
        self.assertTrue(plan['eligible'],plan.get('reason'))
        self.assertFalse(plan['production_admission'])
        self.assertFalse(plan['original_business_methods_changed'])
        self.assertFalse(plan['full_source_render_dependency_proven'])
        self.assertIn("record(name,value,old){this.data.set('events'",plan['code'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,plan['code'],{},[
            {'name':'reverse-enqueue','type':'click','selector':'.reverse'},
            {'name':'same-turn-bounce','type':'click','selector':'.bounce'},
            {'name':'second-enqueue','type':'click','selector':'.reverse'},
        ])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_numeric_domain_and_changed_effect_are_not_native_watch_proofs(self):
        for a,b in [(SOURCE.replace('a:false','a:0'),TARGET.replace('a:false','a:0')),
                    (SOURCE,TARGET.replace("this.record('a',value,old)","this.record('a',old,value)"))]:
            self.assertFalse(propose(a,b,['a','b','eventText'])['eligible'])

    def test_actual_frozen_owner_reaches_registration_validation_without_admission(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v54_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        fields=['isDarkMode','isCompactView','isLoading','selectedPeriod','searchQuery','activityFilter','statistics','chartData','insights','activities','filteredActivities']
        plan=propose(source,code,fields)
        self.assertTrue(plan['eligible'],plan.get('reason'))
        self.assertFalse(plan['production_admission'])
        self.assertEqual(plan['fields'],['isDarkMode','isCompactView'])
        self.assertEqual(plan['condition_count'],1)
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=plan['code'],ssm=ssm)
        self.assertNotIn('watch_registration_not_in_lifecycle',{e['code'] for e in checked['validation_errors']})
        self.assertNotIn('missing_watch_migration',{e['code'] for e in checked['validation_errors']})


if __name__=='__main__':unittest.main()
