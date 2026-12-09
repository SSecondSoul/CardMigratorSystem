"""Async handlers remain ordinary callable native event destinations."""
import unittest
from test_misplaced_events_v7 import SOURCE,TARGET
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax


class AsyncMisplacedEventTests(unittest.TestCase):
    def test_async_source_and_target_handlers_are_relocated_without_changing_functions(self):
        settings=load_settings(project_root=PROJECT,environ={})
        for source,code in [(SOURCE.replace('first(){','async first(){'),TARGET.replace('first(){','async first(){')),
            (SOURCE.replace('second(){','async second(){'),TARGET)]:
            r=target_syntax(settings,source,code,normalize=True)
            self.assertEqual(r['after']['status'],'pass',r)
            self.assertIn('<button on-click="first">A',r['code'])
            self.assertEqual(r['code'].split('<script>')[1],code.split('<script>')[1])


if __name__=='__main__':unittest.main()
