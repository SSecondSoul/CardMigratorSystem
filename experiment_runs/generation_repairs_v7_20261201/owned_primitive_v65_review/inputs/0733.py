"""The real syntax entrypoint uses the registered-prop direction proof."""
import unittest
from unittest.mock import patch
import test_component_prop_modes_staging_v15 as controls
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax


class ComponentPropModeProductionControls(controls.ComponentPropModeStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(controls,'STAGE',PROJECT/'browser/source-prop-schema.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class ComponentPropDispatchTests(unittest.TestCase):
    def test_actual_syntax_dispatch_restores_props_but_does_not_claim_vnode_key_semantics(self):
        settings=load_settings(project_root=PROJECT,environ={})
        r=target_syntax(settings,controls.SOURCE,controls.TARGET,normalize=True)
        self.assertEqual(r['after']['status'],'pass')
        self.assertIn('source_registered_prop_one_way_v15',{e['rule'] for e in r['changes']})
        self.assertIn('record="{{ row }}"',r['code'])
        self.assertEqual(target_syntax(settings,controls.SOURCE,r['code'],normalize=True)['code'],r['code'])


if __name__=='__main__':unittest.main()
