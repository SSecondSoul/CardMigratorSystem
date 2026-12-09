"""Escaped static inline templates must be checked and edited at raw JS offsets."""
import unittest

from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

SOURCE = r'''<template><section><child label="hello"/></section></template><script>
const Child={name:'Child',props:['label'],template:`<p>\n{{label}}\n</p>`};
export default {components:{Child}}</script><style></style>'''
LITERAL = r"'<p>\n{{this.data.get(\'label\')}}\n</p>'"


def target(literal=LITERAL):
    return '''<template><section><child label="hello"/></section></template><script>
const san=require('san');const Child=san.defineComponent({name:'Child',dataTypes:{label:san.DataTypes.string},template:''' + literal + r''',untouched(){return '\u0041'}});
module.exports=san.defineComponent({components:{child:Child},dataTypes:{},initData(){return {}}})</script><style></style>'''


class StaticTemplateOffsetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_settings(project_root=PROJECT, environ={})

    def test_escaped_invalid_child_is_not_silently_omitted_from_syntax_checks(self):
        for literal in (r"'<div>\n<span>broken</div>'", r'`<div>\u0061<span>broken</div>`'):
            with self.subTest(literal=literal):
                result = target_syntax(self.settings, SOURCE, target(literal))
                self.assertEqual(result['status'], 'fail', result)
                self.assertIn('target_template_syntax_error', [d['code'] for d in result['diagnostics']])

    def test_single_js_string_preserves_escapes_and_other_script_bytes(self):
        result = target_syntax(self.settings, SOURCE, target(), normalize=True)
        self.assertEqual(result['after']['status'], 'pass', result)
        self.assertIn("template:'<p>\\n{{label}}\\n</p>'", result['code'])
        self.assertIn(r"untouched(){return '\u0041'}", result['code'])
        self.assertEqual(target_syntax(self.settings, SOURCE, result['code'], normalize=True)['changes'], [])

    def test_template_hex_unicode_escape_maps_the_complete_interpolation(self):
        for literal in (r"`<p>\n{{this.data.get('\u006cabel')}}\n</p>`",
                        r"`<p>\n{{this.data.get('\x6cabel')}}\n</p>`"):
            with self.subTest(literal=literal):
                result = target_syntax(self.settings, SOURCE, target(literal), normalize=True)
                self.assertEqual(result['after']['status'], 'pass', result)
                self.assertNotIn('this.data.get(', result['code'])
                self.assertIn('{{label}}', result['code'])

    def test_repaired_escaped_template_renders_the_source_value(self):
        result = target_syntax(self.settings, SOURCE, target(), normalize=True)
        self.assertNotIn('this.data.get(', result['code'])
        observed = BrowserEvaluator(self.settings, profile(self.settings)).evaluate(SOURCE, result['code'], {}, [])
        self.assertFalse(observed['san']['errors'], observed['san']['errors'])
        self.assertEqual(observed['vue']['snapshots'][0]['dom'], observed['san']['snapshots'][0]['dom'])


if __name__ == '__main__':
    unittest.main()
