"""Production entrypoint and source-bound positive/negative browser controls."""
import json
import unittest
from unittest.mock import patch
import test_inline_any_props_staging_v12 as props_tests
import test_redundant_model_handlers_staging_v12 as model_tests
import test_child_factory_bootstrap_staging_v13 as factory_tests
import test_inline_emit_routes_staging_v14 as event_tests
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal


class NativePropSchemaProductionTests(props_tests.InlineAnyPropsStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(props_tests,'STAGE',PROJECT/'browser/source-prop-schema.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class NativeModelHandlerProductionTests(model_tests.RedundantModelHandlerStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(model_tests,'STAGE',PROJECT/'browser/source-model-handlers.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class NativeChildFactoryProductionTests(factory_tests.ChildFactoryBootstrapStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.paths=[patch.object(factory_tests,'STAGE',PROJECT/'browser/source-child-factory.mjs'),
                   patch.object(props_tests,'STAGE',PROJECT/'browser/source-prop-schema.mjs')]
        for p in cls.paths:p.start()

    @classmethod
    def tearDownClass(cls):
        for p in reversed(cls.paths):p.stop()


class NativeInlineEventProductionTests(event_tests.InlineEmitRouteStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(event_tests,'STAGE',PROJECT/'browser/source-inline-events.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class FrontendSourceDispatchProductionTests(unittest.TestCase):
    def test_actual_syntax_entrypoint_uses_all_three_independent_families(self):
        settings=load_settings(project_root=PROJECT,environ={})
        for source,code,rule in [
            (props_tests.SOURCE,props_tests.TARGET,'source_array_props_to_native_any_v13'),
            (model_tests.SOURCE,model_tests.TARGET,'source_v_model_redundant_handler_v13'),
            (event_tests.SOURCE,event_tests.TARGET,'source_inline_emit_route_v14'),
            (factory_tests.SOURCE,factory_tests.TARGET,'source_child_factory_bootstrap_v13')]:
            r=target_syntax(settings,source,code,normalize=True)
            self.assertIn(rule,{e['rule'] for e in r['changes']})
            self.assertEqual(r['after']['status'],'pass')
            self.assertEqual(target_syntax(settings,source,r['code'],normalize=True)['code'],r['code'])

    def test_normalization_from_real_frozen_input_closes_child_failures_without_waivers(self):
        root=PROJECT.parent
        capsule=root/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((capsule/'before/corpus.json').read_bytes())
                 if r['sample']['id']=='TaskManager')
        source=(root/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(capsule/'full_known_corpus_gate_v12/TaskManager/candidate.san').read_text(encoding='utf-8')
        ssm=json.loads((root/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        settings=load_settings(project_root=PROJECT,environ={})
        normalized=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),
            source,target,ssm,row['assessment'],prefer_runtime_recovery=False)
        changes=str(normalized['changes'])
        for rule in ('source_array_props_to_native_any_v13','source_v_model_redundant_handler_v13',
                     'source_child_factory_bootstrap_v13'):
            self.assertIn(rule,changes)
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=normalized['code'],ssm=ssm)
        codes={d['code'] for d in checked['validation_errors']}
        for fixed in ('source_child_factory_not_landed','source_child_watch_not_landed',
                      'invalid_san_init_data_store_access','invalid_san_multi_argument_fire','vue_props_option'):
            self.assertNotIn(fixed,codes)
        self.assertFalse(checked['validation_passed'])
        self.assertIn('source_parent_watch_not_landed',codes)
        self.assertEqual(normalized['model_calls'],0)


if __name__=='__main__':unittest.main()
