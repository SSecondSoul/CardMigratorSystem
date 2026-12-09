"""Production-path closure, not direct calls to development-stage modules."""
import unittest
from copy import deepcopy
from test_modular_system import PROJECT
from test_semantic_comparison_v1 import inspect
from test_missing_computed_staging_v9 import SOURCE as COMPUTED_SOURCE, TARGET as COMPUTED_TARGET
from test_native_keyed_fidelity_staging_v9 import SOURCE as KEYED_SOURCE, TARGET as KEYED_TARGET
from test_void_sibling_order_staging_v9 import SOURCE as ORDER_SOURCE, TARGET as ORDER_TARGET
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.evaluation import candidate_decision
from card_migration_system.stages.dom_comparison import compare_dom


class GenerationV9ProductionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_real_syntax_pipeline_reorders_before_native_attributes(self):
        r=target_syntax(self.settings,ORDER_SOURCE,ORDER_TARGET,normalize=True)
        self.assertIn('source_owned_void_text_sibling_order_v9',str(r['changes']))
        self.assertIn('<label>{{name}}<input',r['code'])
        self.assertEqual(r['after']['status'],'pass')
        self.assertEqual(target_syntax(self.settings,ORDER_SOURCE,r['code'],normalize=True)['code'],r['code'])

    def test_unparseable_region_does_not_abort_other_syntax_repairs(self):
        from test_missing_event_quote_v7 import SOURCE as source, BROKEN as target
        r=target_syntax(self.settings,source,target,normalize=True)
        self.assertEqual(r['after']['status'],'pass',r)
        # A broken unrelated script cannot supply native-component ownership.
        broken=ORDER_TARGET.replace('const san=', 'const invalid = ;const san=')
        r=target_syntax(self.settings,ORDER_SOURCE,broken,normalize=True)
        self.assertNotIn('source_owned_void_text_sibling_order_v9',str(r['changes']))
        self.assertEqual(r['after']['status'],'fail')

    def test_keyed_native_reflection_runs_in_production_with_no_duplicate_alias(self):
        r=target_syntax(self.settings,KEYED_SOURCE,KEYED_TARGET,normalize=True)
        self.assertIn('source_owned_finite_helper_class_presence_v9',str(r['changes']))
        self.assertIn('source_ordinary_keyed_value_reflection_v9',str(r['changes']))
        self.assertEqual(r['code'].count('className='),1)
        self.assertEqual(r['code'].split('<script>',1)[1],KEYED_TARGET.split('<script>',1)[1])
        self.assertEqual(target_syntax(self.settings,KEYED_SOURCE,r['code'],normalize=True)['code'],r['code'])
        raw=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(KEYED_SOURCE,r['code'],{},[
            {'name':'edit','type':'input','selector':'input','value':'95'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_bounded_engine_adds_missing_getter_and_rechecks_its_full_body(self):
        r=inspect(COMPUTED_SOURCE,COMPUTED_TARGET,True)
        self.assertIn('restored_source_missing_readonly_computed_v9',r['changes'])
        checked=inspect(COMPUTED_SOURCE,r['code'])
        proofs=[p for p in checked['computed_collection_contracts'] if p.get('contract')=='source_owned_missing_readonly_getter_v9']
        self.assertEqual(len(proofs),1)
        self.assertTrue(proofs[0]['landed'])
        self.assertNotIn('source_computed_option_not_landed',[p['code'] for p in checked['findings']])
        self.assertEqual(inspect(COMPUTED_SOURCE,r['code'],True)['code'],r['code'])
        other_scope=r['code'].replace('initData(){',
            'unrelated(__sourceMissingComputedHelper0){return __sourceMissingComputedHelper0},initData(){')
        other_proofs=inspect(COMPUTED_SOURCE,other_scope)['computed_collection_contracts']
        self.assertTrue(next(p for p in other_proofs if p.get('contract')=='source_owned_missing_readonly_getter_v9')['landed'])
        changed=r['code'].replace('return row.done;','return !row.done;',1)
        self.assertIn('source_readonly_computed_repair_drift',[p['code'] for p in inspect(COMPUTED_SOURCE,changed)['findings']])

    def test_candidate_guard_keeps_a_real_proof_even_when_a_marker_is_removed(self):
        r=inspect(COMPUTED_SOURCE,COMPUTED_TARGET,True)
        proof=next(p for p in inspect(COMPUTED_SOURCE,r['code'])['computed_collection_contracts']
            if p.get('contract')=='source_owned_missing_readonly_getter_v9')
        previous={'dimensions':{'static':'fail','structure':'fail'},'diagnostics':[],'source_blocked':False,
            'structure_ted':{'similarity':.5},'ui_restoration':90,'passed':False,
            'source_method_contracts':[{'family':'source_readonly_computed',**proof}]}
        candidate=deepcopy(previous);candidate['ui_restoration']=100
        self.assertTrue(candidate_decision(previous,candidate)['accepted'])
        candidate['source_method_contracts']=[]
        gate=candidate_decision(previous,candidate)
        self.assertFalse(gate['accepted'])
        self.assertEqual(gate['reason'],'source_readonly_computed_proof_lost')
        self.assertEqual(gate['lost_source_getters'][0]['name'],'visible')
        changed=r['code'].replace('return row.done;','return !row.done;',1)
        import re
        changed=re.sub(r'/\*__sourceReadonlyComputed_v9:[0-9a-f]+\*/','',changed)
        self.assertFalse(any(p.get('landed') is True for p in inspect(COMPUTED_SOURCE,changed)['computed_collection_contracts']
            if p.get('contract')=='source_owned_missing_readonly_getter_v9'))


if __name__=='__main__':unittest.main()
