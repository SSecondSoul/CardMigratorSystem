"""Real syntax normalization recognizes inert boolean spellings and prop-store keys."""
import unittest
from unittest.mock import patch
import test_inline_initial_state_staging_v17 as controls
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax


class InlineStateProductionControls(controls.InlineLiteralStateStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(controls,'STAGE',PROJECT/'browser/inline-initial-state.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class InlineStateDispatchTests(unittest.TestCase):
    def test_actual_syntax_entrypoint_recovers_the_source_literal_state(self):
        settings=load_settings(project_root=PROJECT,environ={})
        r=target_syntax(settings,controls.SOURCE,controls.TARGET,normalize=True)
        self.assertEqual(r['after']['status'],'pass')
        self.assertIn('source_registered_child_literal_initial_state_v1',{x['rule'] for x in r['changes']})
        self.assertIn('active: false',r['code'])
        self.assertEqual(target_syntax(settings,controls.SOURCE,r['code'],normalize=True)['code'],r['code'])


if __name__=='__main__':unittest.main()
