"""Quote repairs must compose with raw text and unrelated empty native events."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings


def pair(source_prefix, target_prefix):
    source = '<template><main>' + source_prefix + '''<div :title="caption === 'on' ? 'yes' : 'no'">content</div></main></template><script>export default {data(){return {caption:'on'}}}</script><style></style>'''
    target = '<template><main>' + target_prefix + '''<div title="{{caption === "on" ? "yes" : "no"}}">content</div></main></template><script>const san=require('san');module.exports=san.defineComponent({dataTypes:{},initData(){return {caption:'on'}}})</script><style></style>'''
    return source, target


class QuoteLexicalScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_settings(project_root=PROJECT, environ={})

    def test_textarea_raw_text_is_not_treated_as_html_and_other_attributes_are_fixed(self):
        raw = '<textarea>&lt;b&gt;literal&lt;/b&gt;</textarea>'
        source, target = pair(raw, raw)
        result = target_syntax(self.settings, source, target, normalize=True)
        self.assertEqual(result['after']['status'], 'pass', result)
        self.assertIn(raw, result['code'])
        self.assertIn('parsed_interpolation_quote_escape_v18', [c['rule'] for c in result['changes']])

    def test_pre_keeps_ordinary_child_markup_and_repairs_both_attributes(self):
        source, target = pair('''<pre><span :title="caption === 'on' ? 'yes' : 'no'">code</span></pre>''',
                              '''<pre><span title="{{caption === "on" ? "yes" : "no"}}">code</span></pre>''')
        result = target_syntax(self.settings, source, target, normalize=True)
        self.assertEqual(result['after']['status'], 'pass', result)
        self.assertEqual(sum(c['rule'] == 'parsed_interpolation_quote_escape_v18' for c in result['changes']), 2)

    def test_empty_source_native_modifier_does_not_deadlock_other_quote_repairs(self):
        source, target = pair('<button @click.stop>noop</button>', '<button on-click.stop="">noop</button>')
        result = target_syntax(self.settings, source, target, normalize=True)
        self.assertEqual(result['after']['status'], 'pass', result)
        rules = [c['rule'] for c in result['changes']]
        self.assertIn('parsed_interpolation_quote_escape_v18', rules)
        self.assertIn('source_proven_empty_modifier_event_v1', rules)
        self.assertEqual(target_syntax(self.settings, source, result['code'], normalize=True)['changes'], [])


if __name__ == '__main__':
    unittest.main()
