"""Finite string-class getter restoration through the real syntax pipeline."""
import unittest
from unittest.mock import patch
import test_finite_string_getter_class_staging_v28 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings


class FiniteGetterProductionControls(controls.FiniteGetterClassStageTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(controls,'STAGE',PROJECT/'browser/source-class-getter.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class FiniteGetterProductionDispatch(unittest.TestCase):
    def test_actual_syntax_entrypoint_restores_source_string_class_getter(self):
        settings=load_settings(project_root=PROJECT,environ={})
        result=target_syntax(settings,controls.SOURCE,controls.TARGET,normalize=True)
        self.assertEqual(result['after']['status'],'pass')
        self.assertIn('source_finite_string_getter_class_v28',{e['rule'] for e in result['changes']})
        self.assertIn('class="change {{tone}}"',result['code'])
        self.assertEqual(target_syntax(settings,controls.SOURCE,result['code'],normalize=True)['code'],result['code'])


if __name__=='__main__':unittest.main()
