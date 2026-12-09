"""The ordinary repair entry emits a proposal, never an acceptance decision."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from test_modular_system import PROJECT, SOURCE, SAN
from test_identity_readonly_cache_v95 import actual
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.stages.normalization import normalize_proposal


class OwnedNormalizationEntryTests(unittest.TestCase):
    def test_real_adapter_proposes_both_complete_pairs_and_is_idempotent(self):
        settings=load_settings(project_root=PROJECT,environ={})
        browser=BrowserEvaluator(settings,profile(settings))
        for name in ('TaskManager','MonitoringDashboard'):
            with self.subTest(sample=name):
                source,code=actual(name)
                result=browser.normalize_owned(source,code)
                self.assertTrue(result['changed'])
                self.assertFalse(result['production_admission'])
                self.assertEqual(result['model_calls'],0)
                self.assertIn('module.exports',result['code'])
                again=browser.normalize_owned(source,result['code'])
                self.assertFalse(again['changed'])
                self.assertEqual(again['code'],result['code'])
                broken=result['code'].replace('count>100','count>101')
                self.assertNotEqual(broken,result['code'])
                self.assertEqual(browser.normalize_owned(source,broken)['code'],broken)

    def test_finish_binds_complete_owner_after_keyed_style_emission_and_keeps_gate_outside(self):
        order=[]
        class Browser:
            def normalize_owned(self,source,code):
                order.append(('owners',code))
                return {'changed':True,'code':'owned','changes':['owners'],'proof':{'scope':'test'}}
            def normalize_styles(self,source,code):
                order.append(('styles',code))
                return {'code':'scoped','after':{'status':'pass'},'changes':['styles']}
        def checks(repository,action,**kwargs):
            if action=='validate':return {'validation_errors':[]}
            return {'code':kwargs['code'],'changes':[]}
        result=normalize_proposal(SimpleNamespace(repository_root=PROJECT/'engine'),checks,Browser(),SOURCE,SAN,{}, {})
        self.assertEqual(order,[('styles',SAN),('owners','scoped')])
        self.assertEqual(result['code'],'owned')
        self.assertEqual(result['model_calls'],0)
        self.assertNotIn('passed',result)
        self.assertEqual(result['passes'][-1]['phase'],'source_native_identity_owner_repair')

    def test_adapter_declines_unavailable_or_hash_unbound_proof(self):
        settings=load_settings(project_root=PROJECT,environ={})
        browser=BrowserEvaluator(settings,profile(settings))
        reply={'changed':True,'code':'altered','changes':['restored_source_bound_native_identity_owners'],
               'model_calls':0,'proof':{'source_sha256':'fake','artifact_sha256':'fake'}}
        with patch('card_migration_system.adapters.browser.subprocess.run',return_value=SimpleNamespace(
                returncode=0,stdout=json.dumps(reply).encode())):
            self.assertEqual(browser.normalize_owned(SOURCE,SAN)['code'],SAN)


if __name__=='__main__':unittest.main()
