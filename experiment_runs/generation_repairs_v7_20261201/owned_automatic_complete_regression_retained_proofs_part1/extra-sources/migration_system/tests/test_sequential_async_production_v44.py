"""Detection, actual repair dispatch and fresh recheck for Source await order."""
import json
import unittest
from hashlib import sha256
from unittest.mock import patch
import test_sequential_async_staging_v44 as controls
from test_modular_system import PROJECT
from test_semantic_comparison_v1 import inspect
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal

CORE=PROJECT/'engine/migration_pipeline/utils/source_async_sequential_semantics.cjs'


class SequentialAsyncProductionControls(controls.SequentialAsyncStageTests):
    PRODUCTION_ADMISSION=True
    @classmethod
    def setUpClass(cls):cls.path=patch.object(controls,'STAGE',CORE);cls.path.start()
    @classmethod
    def tearDownClass(cls):cls.path.stop()


class SequentialAsyncProductionDispatch(unittest.TestCase):
    def test_readonly_detects_the_missing_wait_without_changing_target(self):
        result=inspect(controls.SOURCE,controls.TARGET)
        self.assertEqual(result['code'],controls.TARGET)
        self.assertIn('source_async_sequential_wait_not_landed',{f['code'] for f in result['findings']})
        result=inspect(controls.SOURCE,controls.TARGET,True)
        self.assertIn('source_matched_sequential_async_wait_v44',result['changes'])
        checked=inspect(controls.SOURCE,result['code'])
        self.assertNotIn('source_async_sequential_wait_not_landed',{f['code'] for f in checked['findings']})

    def test_real_normalizer_routes_new_diagnostic_and_rechecks_without_models(self):
        settings=load_settings(project_root=PROJECT,environ={});source=controls.SOURCE
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'Sequence.vue',sha256(source.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=source,code=controls.TARGET,ssm=ssm)
        self.assertIn('source_async_sequential_wait_not_landed',{e['code'] for e in before['validation_errors']})
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,controls.TARGET,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('source_matched_sequential_async_wait_v44',str(result['changes']))
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        self.assertNotIn('source_async_sequential_wait_not_landed',{e['code'] for e in checked['validation_errors']})
        self.assertEqual(result['model_calls'],0)

    def test_actual_frozen_refresh_repair_keeps_fresh_owned_watch_proof(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'full_known_corpus_gate_v42/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        ssm=json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        settings=load_settings(project_root=PROJECT,environ={})
        before=legacy_stage(settings.repository_root,'validate',source=source,code=code,ssm=ssm)
        self.assertIn('source_async_sequential_wait_not_landed',{e['code'] for e in before['validation_errors']})
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,code,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('async autoRefresh()',result['code'])
        after=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        codes={e['code'] for e in after['validation_errors']}
        self.assertNotIn('source_async_sequential_wait_not_landed',codes)
        self.assertNotIn('watch_registration_not_in_lifecycle',codes)
        watches=[r for r in after['source_method_contracts'] if r.get('family')=='source_native_primitive_watch']
        self.assertEqual(len(watches),1)
        self.assertTrue(watches[0]['landed'])
        self.assertNotIn('nested_state_mutation',codes)
        stores=[r for r in after['source_method_contracts'] if r.get('family')=='source_internal_unobserved_store']
        self.assertEqual({(r['field'],r['name']) for r in stores},{
            ('dataCache','loadChartData'),('dataCache','manualRefresh'),('dataCache','autoRefresh'),('eventHistory','addEventToHistory')})


if __name__=='__main__':unittest.main()
