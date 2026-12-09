"""Source-internal key closure is not a Target writer or public API waiver."""
import json
import subprocess
from hashlib import sha256
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.config import load_settings


def source_plan(vue):
    proc=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/source_internal_key_domain_semantics.cjs')],
        input=json.dumps({'vue':vue}),text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


def watch_check(vue,code,**extra):
    proc=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/source_parent_watch_semantics.cjs')],
        input=json.dumps({'vue':vue,'code':code,'repair':False,**extra}),text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    result=json.loads(proc.stdout)
    if result.get('error'):raise AssertionError(result['error'])
    return result


class InternalKeyDomainProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        cls.row=next(r for r in json.loads((cls.root/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        cls.source=(PROJECT.parent/'experiment_runs'/cls.row['batch']/cls.row['sample']['frozen_vue']).read_text(encoding='utf8')
        cls.code=(cls.root/'frontend_v36_remaining_three/TaskManager/candidate.san').read_text(encoding='utf8')

    def test_source_closure_matrix_and_new_reviver_dom_escape_negatives(self):
        proc=subprocess.run(['node',str(PROJECT.parent/'experiment_runs/v38_source_key_domain.test.cjs')],
            text=True,encoding='utf8',capture_output=True,check=True,timeout=60)
        result=json.loads(proc.stdout)
        self.assertEqual(result['tests'],49)
        self.assertEqual(result['passed'],49)

    def test_source_hash_and_exact_binding_allow_only_known_assignment_key_domain(self):
        plan=source_plan(self.source)
        self.assertTrue(plan['eligible']);self.assertFalse(plan['arbitrary_external_public_keys_proven'])
        self.assertEqual(plan['source_sha256'],sha256(self.source.encode()).hexdigest())
        result=watch_check(self.source,self.code)
        codes={e['code'] for e in result['findings']}
        self.assertNotIn('source_parent_watch_dynamic_key_unproven',codes)
        self.assertIn('source_parent_watch_exception_policy_unproven',codes)
        self.assertIn('source_parent_watch_not_landed',codes)
        proofs=result['key_domain_proofs'];self.assertEqual(len(proofs),1)
        self.assertEqual(proofs[0]['keys'],['autoSave','defaultView','notifications','syncInterval'])
        self.assertFalse(proofs[0]['target_writer_equivalence_proven'])
        self.assertFalse(proofs[0]['arbitrary_external_public_keys_proven'])

    def test_dynamic_source_call_or_unknown_key_retains_block_even_with_forged_input_metadata(self):
        source=self.source.replace("$emit('update', 'defaultView', $event.target.value)","$emit('update', 'outsideKey', $event.target.value)")
        self.assertNotEqual(source,self.source)
        original_plan=source_plan(self.source)
        result=watch_check(source,self.code,source_key_plan=original_plan)
        self.assertIn('source_parent_watch_dynamic_key_unproven',{e['code'] for e in result['findings']})
        self.assertEqual(result['key_domain_proofs'],[])

    def test_real_static_validation_retains_actual_target_watch_and_mutation_defects(self):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=json.loads((PROJECT.parent/self.row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        checked=legacy_stage(settings.repository_root,'validate',source=self.source,code=self.code,ssm=ssm)
        codes={e['code'] for e in checked['validation_errors']}
        self.assertNotIn('source_parent_watch_dynamic_key_unproven',codes)
        self.assertTrue({'nested_state_mutation','source_parent_watch_not_landed','source_parent_watch_exception_policy_unproven'}<=codes)
        proofs=[r for r in checked['source_method_contracts'] if r.get('family')=='source_internal_key_domain']
        self.assertEqual(len(proofs),1)
        self.assertFalse(proofs[0]['target_writer_equivalence_proven'])


if __name__=='__main__':unittest.main()
