"""Production detection -> actual Target repair -> independent fresh checks."""
from hashlib import sha256
import json
import subprocess
import unittest
from unittest.mock import patch
import test_async_aggregate_staging_v35 as controls
from test_modular_system import PROJECT
from test_semantic_comparison_v1 import inspect
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal


def production_propose(source,code):
    p=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/source_async_aggregate_semantics.cjs')],
        input=json.dumps({'vue':source,'code':code,'repair':True}),text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class AsyncAggregateProductionControls(controls.AsyncAggregateStageTests):
    @classmethod
    def setUpClass(cls):
        cls.proposal=patch.object(controls,'propose',production_propose)
        cls.proposal.start()

    @classmethod
    def tearDownClass(cls):cls.proposal.stop()


class AsyncAggregateProductionDispatch(unittest.TestCase):
    def test_readonly_detects_the_real_lost_wait_and_does_not_silently_apply_it(self):
        before=inspect(controls.SOURCE,controls.TARGET)
        self.assertEqual(before['code'],controls.TARGET)
        self.assertEqual(before['changes'],[])
        self.assertIn('source_async_aggregate_wait_not_landed',{e['code'] for e in before['findings']})
        fixed=inspect(controls.SOURCE,controls.TARGET,True)
        self.assertIn('source_matched_async_aggregate_wait_v35',fixed['changes'])
        after=inspect(controls.SOURCE,fixed['code'])
        self.assertNotIn('source_async_aggregate_wait_not_landed',{e['code'] for e in after['findings']})

    def test_actual_composer_repairs_before_fresh_validation_without_models(self):
        settings=load_settings(project_root=PROJECT,environ={});source=controls.SOURCE
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'AsyncGroup.vue',sha256(source.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=source,code=controls.TARGET,ssm=ssm)
        self.assertIn('source_async_aggregate_wait_not_landed',{e['code'] for e in before['validation_errors']})
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,controls.TARGET,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('source_matched_async_aggregate_wait_v35',str(result['changes']))
        self.assertIn('async start()',result['code'])
        after=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        self.assertNotIn('source_async_aggregate_wait_not_landed',{e['code'] for e in after['validation_errors']})
        self.assertEqual(result['model_calls'],0)

    def test_changed_await_callee_and_invented_native_event_override_are_not_certified(self):
        for code in (controls.TARGET.replace('this.first();this.second();','this.first();this.unknown();'),
            controls.TARGET.replace('attached(){', 'fire(){throw Error("extra")},attached(){')):
            self.assertEqual(production_propose(controls.SOURCE,code)['edits'],[])

    def test_accessor_data_and_readonly_assignment_values_are_not_guessed(self):
        source=controls.SOURCE.replace('busy:false,','get busy(){return false},')
        self.assertEqual(production_propose(source,controls.TARGET)['edits'],[])
        target=controls.TARGET.replace("this.data.set('busy',!0);","const result=this.data.set('busy',!0);")
        self.assertEqual(production_propose(controls.SOURCE,target)['edits'],[])

    def test_shared_prompts_preserve_scope_and_async_control_flow_in_both_phases(self):
        from card_migration_system.prompts.san_contract import POLICY,CONSTRAINTS
        self.assertEqual(POLICY,'san-shared-generation-repair-v16')
        for phrase in ('Promise.all concurrency','catch/finally timing','source SFC scoped CSS ownership'):
            self.assertIn(phrase,CONSTRAINTS)

    def test_frozen_analytics_rechecks_async_repair_and_fresh_owned_watch_proof(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v34_composed_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        artifact=PROJECT.parent/row['folder']/'artifacts';ssm=json.loads((artifact/'ssm.json').read_bytes())['ssm']
        settings=load_settings(project_root=PROJECT,environ={})
        before=legacy_stage(settings.repository_root,'validate',source=source,code=code,ssm=ssm)
        self.assertIn('source_async_aggregate_wait_not_landed',{e['code'] for e in before['validation_errors']})
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,code,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('async initializeDashboard()',result['code'])
        after=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        codes={e['code'] for e in after['validation_errors']}
        self.assertNotIn('source_async_aggregate_wait_not_landed',codes)
        self.assertNotIn('nested_state_mutation',codes)
        private_stores=[r for r in after['source_method_contracts'] if r.get('family')=='source_internal_unobserved_store']
        self.assertEqual({(r['field'],r['name']) for r in private_stores},{
            ('dataCache','loadChartData'),('dataCache','manualRefresh'),('dataCache','autoRefresh'),('eventHistory','addEventToHistory')})
        self.assertNotIn('watch_registration_not_in_lifecycle',codes)
        watches=[r for r in after['source_method_contracts'] if r.get('family')=='source_native_primitive_watch']
        self.assertEqual(len(watches),1)
        self.assertTrue(watches[0]['landed'])


if __name__=='__main__':unittest.main()
