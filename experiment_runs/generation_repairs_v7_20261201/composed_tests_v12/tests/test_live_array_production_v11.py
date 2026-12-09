"""Production repair/validation/candidate gates, not proposal metadata trust."""
from copy import deepcopy
import unittest
from test_modular_system import PROJECT
from test_live_array_method_staging_v11 import SOURCE,TARGET
from test_semantic_comparison_v1 import inspect
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.stages.evaluation import candidate_decision


def validate(source,code):return legacy_stage(PROJECT/'engine','validate',source=source,code=code,ssm={})


class LiveArrayProductionTests(unittest.TestCase):
    def test_production_restores_full_method_and_recomputes_exact_proof(self):
        raw=validate(SOURCE,TARGET)
        self.assertIn('nested_state_mutation',{r['code'] for r in raw['validation_errors']})
        r=inspect(SOURCE,TARGET,True)
        self.assertIn('restored_source_owned_live_array_method_v11',r['changes'])
        checked=validate(SOURCE,r['code'])
        self.assertNotIn('nested_state_mutation',{r['code'] for r in checked['validation_errors']},checked['validation_errors'])
        self.assertNotIn('source_live_array_method_not_landed',{r['code'] for r in checked['validation_errors']})
        proofs=[p for p in checked['source_method_contracts'] if p.get('family')=='source_live_array_transaction']
        self.assertEqual({p['name'] for p in proofs},{'add','cycle'})
        self.assertTrue(all(p['landed'] and p['reactive_commit_proven'] for p in proofs))
        self.assertEqual(inspect(SOURCE,r['code'],True)['code'],r['code'])

    def test_exact_body_owner_position_and_commit_are_not_global_waivers(self):
        repaired=inspect(SOURCE,TARGET,True)['code']
        for code in [repaired.replace('force:true','force:false',1),
            repaired.replace('this.notify();','outside();this.notify();',1),
            repaired.replace('indexOf(row)','indexOf(other)',1),
            repaired.replace('initData(){','inited(){this.watch("rows",()=>{})},initData(){')]:
            result=validate(SOURCE,code)
            self.assertIn('nested_state_mutation',{r['code'] for r in result['validation_errors']})
        # The same name in an added owner cannot inherit an old root proof.
        changed=repaired.replace('initData(){',
            'unrelated(){const rows=this.data.get("rows");rows[0].status="other"},initData(){')
        self.assertIn('nested_state_mutation',{r['code'] for r in validate(SOURCE,changed)['validation_errors']})

    def test_later_candidate_cannot_discard_a_previously_verified_method(self):
        code=inspect(SOURCE,TARGET,True)['code']
        proof=next(p for p in validate(SOURCE,code)['source_method_contracts']
            if p.get('name')=='add' and p.get('family')=='source_live_array_transaction')
        previous={'dimensions':{'static':'fail','structure':'fail'},'diagnostics':[],'source_blocked':False,
            'structure_ted':{'similarity':.5},'ui_restoration':90,'passed':False,'source_method_contracts':[proof]}
        candidate=deepcopy(previous);candidate['ui_restoration']=100
        self.assertTrue(candidate_decision(previous,candidate)['accepted'])
        candidate['source_method_contracts']=[]
        self.assertEqual(candidate_decision(previous,candidate)['reason'],'source_live_array_proof_lost')
        candidate=deepcopy(previous);candidate['source_method_contracts'][0]['landed']=False
        self.assertEqual(candidate_decision(previous,candidate)['reason'],'source_live_array_proof_lost')

    def test_actual_rule_dispatch_routes_the_new_diagnostic_to_the_repair(self):
        from card_migration_system.config import load_settings
        from card_migration_system.runtime import profile
        from card_migration_system.adapters.browser import BrowserEvaluator
        from card_migration_system.stages.normalization import normalize_proposal
        settings=load_settings(project_root=PROJECT,environ={})
        observed=validate(SOURCE,TARGET)
        self.assertIn('source_live_array_method_not_landed',{r['code'] for r in observed['validation_errors']})
        r=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),SOURCE,TARGET,{},
            {'dimensions':{},'diagnostics':[],'syntax':{'status':'pass'}})
        self.assertIn('restored_source_owned_live_array_method_v11',str(r['changes']))
        checked=validate(SOURCE,r['code'])
        self.assertNotIn('source_live_array_method_not_landed',{i['code'] for i in checked['validation_errors']})
        self.assertNotIn('nested_state_mutation',{i['code'] for i in checked['validation_errors']})


if __name__=='__main__':unittest.main()
