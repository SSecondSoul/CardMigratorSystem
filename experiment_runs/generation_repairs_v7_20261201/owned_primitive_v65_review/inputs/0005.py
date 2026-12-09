"""Production dispatcher, fresh store proofs and native queue control parity."""
import json
import subprocess
import unittest
from hashlib import sha256
from unittest.mock import patch
import test_owned_primitive_runtime_v64 as controls
from test_primitive_watch_registration_staging_v43 import SOURCE,TARGET
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal


_node=controls.node
def production_node(action,payload=None):
    original=subprocess.run
    def redirect(*args,**kwargs):
        request=json.loads(kwargs['input'])
        expected=str(PROJECT.parent/'experiment_runs/v64_owned_primitive_runtime_stage.mjs')
        if request.get('stage')!=expected:raise AssertionError('unexpected_test_driver_request')
        request['stage']=str(PROJECT/'engine/migration_pipeline/utils/source_owned_primitive_watch.cjs')
        kwargs['input']=json.dumps(request)
        return original(*args,**kwargs)
    with patch.object(controls.subprocess,'run',redirect):return _node(action,payload)


class ProductionOwnedArtifactControls(controls.OwnedPrimitiveArtifactTests):
    @classmethod
    def setUpClass(cls):
        cls.node_patch=patch.object(controls,'node',production_node)
        cls.node_patch.start()

    @classmethod
    def tearDownClass(cls):cls.node_patch.stop()


class ProductionOwnedFaultControls(controls.OwnedPrimitiveFaultControls):
    @classmethod
    def setUpClass(cls):
        cls.node_patch=patch.object(controls,'node',production_node)
        cls.node_patch.start()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.node_patch.stop()


class ProductionOwnedDispatchTests(unittest.TestCase):
    def test_real_normalizer_registers_the_group_and_fresh_static_checks_clear(self):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(SOURCE.encode(),'Signals.vue',sha256(SOURCE.encode()).hexdigest())['ssm']
        before=legacy_stage(settings.repository_root,'validate',source=SOURCE,code=TARGET,ssm=ssm)
        self.assertIn('source_native_primitive_watch_not_landed',{e['code'] for e in before['validation_errors']})
        normalized=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),SOURCE,TARGET,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertEqual(normalized['model_calls'],0)
        self.assertIn('source_owned_native_primitive_watch_render_v65',str(normalized['changes']))
        self.assertNotEqual(normalized['code'],TARGET)
        after=legacy_stage(settings.repository_root,'validate',source=SOURCE,code=normalized['code'],ssm=ssm)
        self.assertEqual({e['code'] for e in after['validation_errors']},
                         {'missing_style_block','missing_require_datatypes','missing_data_types'})
        witnesses=[p for p in after['source_method_contracts'] if p.get('family')=='source_native_primitive_watch']
        self.assertEqual(len(witnesses),1)
        self.assertTrue(witnesses[0]['landed'])
        self.assertFalse(witnesses[0]['arbitrary_external_public_values_proven'])

    def test_complete_component_has_no_remaining_static_diagnostics(self):
        source=SOURCE+'<style>main{display:block}</style>'
        target=TARGET.replace("const san=require('san');","const san=require('san');const DataTypes=san.DataTypes;")
        target=target.replace('san.defineComponent({','san.defineComponent({dataTypes:{},',1)+'<style>main{display:block}</style>'
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'Signals.vue',sha256(source.encode()).hexdigest())['ssm']
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),source,target,ssm,
            {'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('source_owned_native_primitive_watch_render_v65',str(result['changes']))
        after=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        self.assertEqual(after['validation_errors'],[],after['validation_errors'])

    def test_direct_production_and_frozen_staging_emit_identical_artifacts(self):
        payload={'source':SOURCE,'code':TARGET}
        self.assertEqual(_node('compile',payload)['code'],production_node('compile',payload)['code'])

    def test_readonly_does_not_apply_a_candidate_and_changed_runtime_is_blocked(self):
        helper=PROJECT/'engine/migration_pipeline/utils/source_owned_primitive_watch.cjs'
        def run(code,repair=False):
            result=subprocess.run(['node',str(helper)],input=json.dumps({'source':SOURCE,'code':code,'repair':repair}),
                text=True,encoding='utf8',capture_output=True,check=True,timeout=40)
            return json.loads(result.stdout)
        before=run(TARGET)
        self.assertEqual(before['code'],TARGET)
        self.assertEqual(before['changes'],[])
        self.assertIn('source_native_primitive_watch_not_landed',{f['code'] for f in before['findings']})
        fixed=run(TARGET,True)['code']
        changed=fixed.replace('q.enqueue(0)','q.enqueue(1)')
        self.assertNotEqual(changed,fixed)
        after=run(changed,True)
        self.assertEqual(after['code'],changed)
        self.assertEqual(after['changes'],[])
        self.assertIn('source_native_primitive_watch_artifact_unproven',{f['code'] for f in after['findings']})


if __name__=='__main__':unittest.main()
