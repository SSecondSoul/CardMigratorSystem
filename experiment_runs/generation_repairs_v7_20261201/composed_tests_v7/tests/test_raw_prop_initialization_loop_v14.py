"""The source initialization proof must route through real production recovery."""
import unittest
from test_raw_prop_initialization_v14 import SOURCE,RAW
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.stages.normalization import normalize_proposal


class RawPropInitializationLoopTests(unittest.TestCase):
    def test_validator_and_normalizer_share_source_proof_and_return_a_retested_candidate(self):
        settings=load_settings(project_root=PROJECT,environ={})
        code='source_data_initialization_phase_not_landed'
        before=legacy_stage(PROJECT/'engine','validate',source=SOURCE,code=RAW,ssm={})
        self.assertIn(code,[e['code'] for e in before['validation_errors']])
        proposal=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),SOURCE,RAW,{},
            {'dimensions':{'compile_runtime':'fail'},'syntax':{'status':'pass'},
             'diagnostics':[{'code':code}]})
        self.assertEqual(proposal['stop'],'source_data_initialization_runtime_recovery_first')
        self.assertEqual(proposal['model_calls'],0)
        self.assertNotIn('this.entries',proposal['code'])
        after=legacy_stage(PROJECT/'engine','validate',source=SOURCE,code=proposal['code'],ssm={})
        self.assertNotIn(code,[e['code'] for e in after['validation_errors']])


if __name__=='__main__':unittest.main()
