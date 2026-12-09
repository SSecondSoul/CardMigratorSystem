"""The pinned browser driver's console.warn must not disappear from evidence."""
import unittest

from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile


class BrowserConsoleCaptureTests(unittest.TestCase):
    def test_warn_and_console_error_are_recorded_in_order_without_becoming_page_errors(self):
        source = '''<template><p>ready</p></template><script>
module.exports={mounted(){console.warn('CAPTURE_WARN_ONE');console.warn('CAPTURE_WARN_ONE');console.error('CAPTURE_ERROR_TWO')}}
</script>'''
        target = '''<template><p>ready</p></template><script>
const san=require('san');module.exports=san.defineComponent({attached(){console.warn('CAPTURE_WARN_ONE');console.warn('CAPTURE_WARN_ONE');console.error('CAPTURE_ERROR_TWO')}})
</script>'''
        settings = load_settings(project_root=PROJECT, environ={})
        raw = BrowserEvaluator(settings, profile(settings)).evaluate(source, target, {}, [])
        for side in ('vue', 'san'):
            with self.subTest(side=side):
                self.assertEqual(raw[side]['errors'], [])
                messages = [message for message in raw[side]['warnings'] if message.startswith('CAPTURE_')]
                self.assertEqual(messages, ['CAPTURE_WARN_ONE', 'CAPTURE_WARN_ONE', 'CAPTURE_ERROR_TWO'])


if __name__ == '__main__':
    unittest.main()
