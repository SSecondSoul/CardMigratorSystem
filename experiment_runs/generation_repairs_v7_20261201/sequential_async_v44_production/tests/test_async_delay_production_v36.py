"""Timer continuations through production rules and fresh static checks."""
import json
from hashlib import sha256
import unittest
from unittest.mock import patch
import test_async_delay_staging_v36 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal
from test_async_aggregate_production_v35 import production_propose
import test_async_aggregate_staging_v35 as aggregate


class AsyncDelayProductionControls(controls.AsyncDelayStageTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(controls,'STAGE',PROJECT/'engine/migration_pipeline/utils/source_async_aggregate_semantics.cjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class AsyncDelayProductionDispatch(unittest.TestCase):
    def test_new_error_is_reachable_in_real_rule_dispatch_and_revalidated(self):
        settings=load_settings(project_root=PROJECT,environ={});source=controls.SOURCE
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'Delay.vue',sha256(source.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=source,code=controls.TARGET,ssm=ssm)
        self.assertIn('source_async_delay_continuation_not_landed',{e['code'] for e in before['validation_errors']})
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,controls.TARGET,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('source_matched_async_delay_continuation_v36',str(result['changes']))
        after=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        self.assertNotIn('source_async_delay_continuation_not_landed',{e['code'] for e in after['validation_errors']})
        self.assertEqual(result['model_calls'],0)

    def test_unsupported_method_does_not_suppress_an_independent_proved_aggregate(self):
        source_body=aggregate.SOURCE.split('async start(){',1)[1].split(',first(){',1)[0]
        target_body=aggregate.TARGET.split('start(){',1)[1].split(',first(){',1)[0]
        source=aggregate.SOURCE.replace('async start(){','async blocked(){'+source_body+',async start(){',1)
        target=aggregate.TARGET.replace('start(){','blocked(){'+target_body.replace("set('busy',!0)","set('busy.path',!0)")+',start(){',1)
        result=production_propose(source,target)
        self.assertEqual({e['method'] for e in result['edits']},{'start'})
        self.assertIn("this.data.set('busy.path',!0)",result['code'])

    def test_all_six_real_async_methods_have_distinct_closed_caller_proofs(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v34_composed_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=production_propose(source,code)
        self.assertEqual({e['method'] for e in result['edits']},{'initializeDashboard','manualRefresh','loadChartData','loadInsights','loadActivities','autoRefresh'})
        self.assertEqual(len(result['edits']),6)


if __name__=='__main__':unittest.main()
