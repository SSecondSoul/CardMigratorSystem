"""Fresh production proof must distinguish private stores and reactive state."""
import json
import unittest
from unittest.mock import patch
import test_internal_store_observation_staging_v50 as controls
import test_internal_store_tree_boundary_v54 as tree_controls
from test_modular_system import PROJECT
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from hashlib import sha256

CORE=PROJECT/'engine/migration_pipeline/utils/source_internal_store_observation.cjs'


class InternalStoreProductionControls(controls.InternalStoreObservationStagingTests):
    PRODUCTION_ADMISSION=True
    @classmethod
    def setUpClass(cls):cls.path=patch.object(controls,'STAGE',CORE);cls.path.start()
    @classmethod
    def tearDownClass(cls):cls.path.stop()


class InternalStoreProductionDispatch(unittest.TestCase):
    def checked(self,source,code):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'Stores.vue',sha256(source.encode()).hexdigest())['ssm']
        return legacy_stage(settings.repository_root,'validate',source=source,code=code,ssm=ssm)

    def test_actual_frozen_candidate_clears_only_unobserved_mutation_findings(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v44_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        ssm=json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        settings=load_settings(project_root=PROJECT,environ={})
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=code,ssm=ssm)
        codes={e['code'] for e in checked['validation_errors']}
        self.assertNotIn('nested_state_mutation',codes)
        self.assertIn('watch_registration_not_in_lifecycle',codes)
        proofs=[r for r in checked['source_method_contracts'] if r.get('family')=='source_internal_unobserved_store']
        self.assertEqual(len(proofs),4)
        self.assertTrue(all(r['not_a_method_semantic_or_public_contract_waiver'] for r in proofs))

    def test_new_source_computed_or_watch_readers_are_not_waived(self):
        source=controls.SOURCE.replace('this.visible++','this.visible=this.visible+1')
        normal=self.checked(source,controls.TARGET)
        self.assertNotIn('nested_state_mutation',{e['code'] for e in normal['validation_errors']})
        for changed in [source.replace('methods:{','computed:{cached(){return this.cache.one}},methods:{'),
                        source.replace('methods:{','watch:{cache:{deep:true,handler(){}}},methods:{')]:
            result=self.checked(changed,controls.TARGET)
            self.assertIn('nested_state_mutation',{e['code'] for e in result['validation_errors']})

    def test_same_named_child_mutation_does_not_borrow_parent_proof(self):
        source=controls.SOURCE.replace('this.visible++','this.visible=this.visible+1')
        code=controls.TARGET.replace("module.exports=",'''const Child=san.defineComponent({template:'<p>{{cache.one}}</p>',initData(){return {cache:{one:null}}},save(){this.data.get('cache').one=7}});module.exports=''',1)
        result=self.checked(source,code)
        findings=[e for e in result['validation_errors'] if e['code']=='nested_state_mutation']
        self.assertEqual(len(findings),1)
        self.assertIn('cache',findings[0]['message'])


class InternalStoreProductionTreeControls(tree_controls.InternalStoreTreeBoundaryTests):
    @classmethod
    def setUpClass(cls):cls.path=patch.object(controls,'STAGE',CORE);cls.path.start()
    @classmethod
    def tearDownClass(cls):cls.path.stop()


if __name__=='__main__':unittest.main()
