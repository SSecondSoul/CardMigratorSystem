"""Real static entry accepts only a complete alternative native owner contract."""
import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch
from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual
import test_source_owner_artifact as artifact_tests
from card_migration_system.adapters.legacy_checks import legacy_stage

PACKAGE=PROJECT/'engine/migration_pipeline/utils/owners'
BASE=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'


def ssm(name):
    row=next(row for row in json.loads((BASE/'before/corpus.json').read_bytes()) if row['sample']['id']==name)
    return json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']


def compile_pair(name,target=None):
    source,parent=actual(name)
    with patch.object(artifact_tests,'STAGE',PACKAGE/'artifact.cjs'):
        result=artifact_tests.run(source,parent if target is None else target,True)
    if not result['landed']:
        raise AssertionError(result.get('reason'))
    return source,result['code']


class OwnedStaticContractTests(unittest.TestCase):
    def test_real_static_entry_checks_both_actual_complete_artifacts(self):
        for name in ('TaskManager','MonitoringDashboard'):
            with self.subTest(sample=name):
                source,code=compile_pair(name)
                checked=legacy_stage(PROJECT/'engine','validate',source=source,code=code,ssm=ssm(name))
                self.assertTrue(checked['validation_passed'],checked['validation_errors'])
                contracts=[row for row in checked['source_method_contracts'] if row.get('family')=='source_native_identity_owner']
                self.assertTrue(contracts)
                self.assertTrue(any(row.get('contract')=='source_default_async_native_identity_owner_v1' for row in contracts))

    def test_changed_runtime_and_wrong_first_prop_initialization_still_fail(self):
        source,code=compile_pair('TaskManager')
        broken=code.replace('count>100','count>101')
        checked=legacy_stage(PROJECT/'engine','validate',source=source,code=broken,ssm=ssm('TaskManager'))
        self.assertFalse(checked['validation_passed'])
        self.assertIn('source_owned_runtime_contract_unproven',[row['code'] for row in checked['validation_errors']])
        source,parent=actual('TaskManager')
        wrong=parent.replace('this.createFormData(this.data.get("task"))','this.createFormData(null)',1)
        self.assertTrue(wrong!=parent,'first prop initializer must change')
        _,wrong_code=compile_pair('TaskManager',wrong)
        checked=legacy_stage(PROJECT/'engine','validate',source=source,code=wrong_code,ssm=ssm('TaskManager'))
        self.assertFalse(checked['validation_passed'])
        self.assertIn('source_owned_runtime_contract_unproven',[row['code'] for row in checked['validation_errors']])

    def test_unrelated_obligations_and_other_owner_locations_are_not_discharged(self):
        program='''import sys,json
sys.path.insert(0,sys.argv[1])
from migration_pipeline.utils.source_owned_component_semantics import discharges_finding
proof={'eligible':True,'watch_contracts':[{'owner':'parent','fields':['state']}],
'initialization_contracts':[],'transaction_contracts':[{'owner':'parent','name':'move','owned_fields':['rows']}]}
requests=[{'code':'nested_state_mutation','location':'script'},
{'code':'source_parent_watch_dynamic_key_unproven','location':'script.parent.watch@state'},
{'code':'source_array_transaction_not_landed','location':'script.methods.move@other'},
{'code':'source_array_transaction_not_landed','location':'script.child.methods.move@rows'},
{'code':'source_array_transaction_not_landed','location':'script.methods.move@rows'}]
print(json.dumps([discharges_finding(proof,p) for p in requests]))'''
        import sys
        proc=subprocess.run([sys.executable,'-c',program,str(PROJECT/'engine')],capture_output=True,cwd=PROJECT,timeout=30)
        self.assertEqual(proc.returncode,0,proc.stderr.decode('utf8','replace')[:500])
        self.assertEqual(json.loads(proc.stdout),[False,False,False,False,True])


if __name__=='__main__':
    unittest.main()
