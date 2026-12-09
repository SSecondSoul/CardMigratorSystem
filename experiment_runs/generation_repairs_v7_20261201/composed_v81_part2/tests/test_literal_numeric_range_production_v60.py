"""Real validation -> generic normalization -> independent range recheck."""
import json
import unittest
from hashlib import sha256
from unittest.mock import patch
import test_literal_numeric_range_v60 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal
from card_migration_system.prompts.san_contract import CONSTRAINTS,repair_targets

CORE=PROJECT/'engine/migration_pipeline/utils/source_literal_range_semantics.cjs'


class LiteralNumericRangeProductionControls(controls.LiteralNumericRangeTests):
    PRODUCTION_ADMISSION=True
    @classmethod
    def setUpClass(cls):cls.path=patch.object(controls,'STAGE',CORE);cls.path.start()
    @classmethod
    def tearDownClass(cls):cls.path.stop()


class LiteralNumericRangeProductionDispatch(unittest.TestCase):
    def test_real_semantic_diagnostic_routes_to_physical_array_repair_without_models(self):
        source,code=controls.SOURCE,controls.TARGET
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'Range.vue',sha256(source.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=source,code=code,ssm=ssm)
        self.assertIn('source_literal_numeric_range_not_landed',{r['code'] for r in before['validation_errors']})
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,code,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('source_literal_numeric_ranges_v60',str(result['changes']))
        self.assertIn('[1,2,3,4,5]',result['code'])
        after=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        self.assertNotIn('source_literal_numeric_range_not_landed',{r['code'] for r in after['validation_errors']})
        proofs=[r for r in after['source_method_contracts'] if r.get('family')=='source_literal_numeric_range']
        self.assertEqual(len(proofs),1)
        self.assertTrue(proofs[0]['landed'])
        self.assertEqual(result['model_calls'],0)

    def test_actual_svg_grid_is_restored_with_fresh_owned_watch_proof(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v54_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=source,code=code,ssm=ssm)
        codes={r['code'] for r in before['validation_errors']}
        self.assertTrue({'source_literal_numeric_range_not_landed','source_literal_range_key_representation_not_landed'}<=codes)
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,code,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        after=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        codes={r['code'] for r in after['validation_errors']}
        self.assertNotIn('source_literal_numeric_range_not_landed',codes)
        self.assertNotIn('source_literal_range_key_representation_not_landed',codes)
        self.assertNotIn('watch_registration_not_in_lifecycle',codes)
        watches=[r for r in after['source_method_contracts'] if r.get('family')=='source_native_primitive_watch']
        self.assertEqual(len(watches),1)
        self.assertTrue(watches[0]['landed'])
        self.assertNotIn('nested_state_mutation',codes)

    def test_shared_generation_and_repair_contract_explains_native_range_and_key_semantics(self):
        self.assertIn('Vue numeric v-for literals',CONSTRAINTS)
        self.assertIn('one-based values 1..N',CONSTRAINTS)
        self.assertIn('legitimate business attributes named trackby',CONSTRAINTS)
        hints=repair_targets([{'code':'source_literal_numeric_range_not_landed'},{'code':'source_literal_range_key_representation_not_landed'}])
        self.assertEqual(hints[0]['family'],'literal_iteration')
        self.assertEqual(len(hints[0]['codes']),2)


if __name__=='__main__':unittest.main()
