"""Owned runtime projection cannot waive arbitrary globals, CSS or RNG drift."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual
import test_random_inputs_v88 as random_tests
import test_scoped_css_ownership_production_v34 as scope_tests
import test_source_owner_artifact as artifact_tests
from unittest.mock import patch

PACKAGE=PROJECT/'engine/migration_pipeline/utils/owners'


class OwnedArtifactEvaluationInputTests(unittest.TestCase):
    def compile(self,source,target):
        with patch.object(artifact_tests,'STAGE',PACKAGE/'artifact.cjs'):
            result=artifact_tests.run(source,target,True)
        self.assertTrue(result['landed'],result.get('reason'))
        return result

    def test_native_download_anchor_does_not_expose_a_second_global_namespace(self):
        source=random_tests.SOURCE.replace('methods:{', '''methods:{download(){const a=document.createElement('a');a.href='blob:example';a.download='x.json';a.click()},''')
        target=random_tests.TARGET.replace('draw(event){', '''download(){const a=document.createElement('a');a.href='blob:example';a.download='x.json';a.click()},draw(event){''')
        self.assertEqual(random_tests.plan(source,target)['mode'],'paired')
        for use in ['const hidden=a.ownerDocument.defaultView.Math.random();','const alias=a;',
                    'window.saved=a;','return a;','a.getRootNode();','a["href"]="x";']:
            with self.subTest(use=use):
                altered=source.replace("a.click()",use+'a.click()')
                self.assertEqual(random_tests.plan(altered,target)['mode'],'native')
        aliased=source.replace("const a=document.createElement('a')","const create=document.createElement;const a=create('a')")
        self.assertEqual(random_tests.plan(aliased,target)['mode'],'native')

    def test_actual_owned_artifacts_preserve_css_ownership_and_use_the_source_rng_policy(self):
        for name in ('TaskManager','MonitoringDashboard'):
            with self.subTest(sample=name):
                source,target=actual(name)
                result=self.compile(source,target)
                plan=scope_tests.scope_plan(source,result['code'])
                self.assertTrue(plan['ownership_proven'],plan)
                self.assertTrue(plan['applied'])
                before=random_tests.plan(source,target)
                after=random_tests.plan(source,result['code'])
                # TaskManager has no Source Math.random call: document safety
                # alone must not invent a paired RNG policy it does not need.
                self.assertEqual(before['mode'],'paired' if name=='MonitoringDashboard' else 'native',before)
                self.assertEqual(after['mode'],before['mode'],after)
                self.assertEqual(before['reasons'],[])
                self.assertEqual(after['reasons'],[])
                self.assertEqual(before['seed'],after['seed'])

    def test_modified_runtime_or_wrong_css_does_not_gain_a_scoping_or_rng_waiver(self):
        source,target=actual('MonitoringDashboard')
        result=self.compile(source,target)
        altered=result['code'].replace('count>100','count>101')
        self.assertNotEqual(altered,result['code'])
        self.assertFalse(scope_tests.scope_plan(source,altered)['ownership_proven'])
        self.assertEqual(random_tests.plan(source,altered)['mode'],'native')
        wrong=result['code'].replace('max-width: 1400px','max-width: 1399px')
        if wrong==result['code']:
            wrong=result['code'].replace('font-family:', 'wrong-property:')
        self.assertNotEqual(wrong,result['code'])
        self.assertFalse(scope_tests.scope_plan(source,wrong)['ownership_proven'])


if __name__=='__main__':
    unittest.main()
