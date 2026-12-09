"""Production gate must retain source-bound existing-getter proofs by owner."""
from copy import deepcopy
import unittest
from card_migration_system.stages.evaluation import candidate_decision


def assessment():
    return {'dimensions':{'compile_runtime':'pass','source_baseline':'pass','static':'fail',
        'structure':'fail','visual':'pass','interaction':'not_run'},'source_blocked':False,'passed':False,
        'diagnostics':[{'code':'other_remaining_issue'}],'structure_ted':{'similarity':0.8},
        'dom_ted':{'similarity':0.8},'ui_restoration':90,
        'source_method_contracts':[{'family':'source_readonly_computed','name':'points',
            'component_path':'@parent.plot-card','contract':'source_owned_existing_readonly_getter_v16',
            'source_body_sha256':'a'*64,'landed':True,'existing_definitions_replaced':True,
            'private_helpers_are_lexical_not_instance_calls':True,'data_or_template_generated':False,
            'public_methods_changed':False}]}


def improved(previous):
    result=deepcopy(previous)
    result['dimensions']['static']='pass';result['dimensions']['structure']='pass'
    result['passed']=True;result['diagnostics']=[]
    result['structure_ted']['similarity']=1;result['dom_ted']['similarity']=1;result['ui_restoration']=100
    return result


class ExistingComputedProofGateTests(unittest.TestCase):
    def test_better_default_screenshot_does_not_authorize_losing_the_getter_proof(self):
        previous=assessment();candidate=improved(previous);candidate['source_method_contracts']=[]
        gate=candidate_decision(previous,candidate)
        self.assertFalse(gate['accepted'])
        self.assertEqual(gate['reason'],'source_readonly_computed_proof_lost')

    def test_proof_cannot_transfer_to_another_registered_child_with_the_same_getter_name(self):
        previous=assessment();candidate=improved(previous)
        candidate['source_method_contracts'][0]['component_path']='@parent.other-card'
        self.assertFalse(candidate_decision(previous,candidate)['accepted'])

    def test_a_real_retained_proof_still_allows_strict_quality_improvement(self):
        previous=assessment();candidate=improved(previous)
        self.assertTrue(candidate_decision(previous,candidate)['accepted'])


if __name__=='__main__':unittest.main()
