"""The production syntax entrypoint removes only the invented native-forwarder shell."""
import unittest
from unittest.mock import patch
import test_native_emit_wrapper_staging_v20 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings


class ProductionEmitWrapperControls(controls.NativeEmitWrapperStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(controls,'STAGE',PROJECT/'browser/option-shapes.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class ProductionEmitWrapperDispatch(unittest.TestCase):
    def test_real_syntax_dispatch_lifts_source_methods_without_recursive_native_fire(self):
        settings=load_settings(project_root=PROJECT,environ={})
        result=target_syntax(settings,controls.SOURCE,controls.TARGET,normalize=True)
        self.assertIn('source_owned_methods_without_recursive_native_shim_v20',str(result['changes']))
        self.assertEqual(result['after']['status'],'pass')
        self.assertNotIn('methods:',result['code'])
        self.assertNotIn('fire:function',result['code'])
        self.assertEqual(target_syntax(settings,controls.SOURCE,result['code'],normalize=True)['code'],result['code'])


if __name__=='__main__':unittest.main()
