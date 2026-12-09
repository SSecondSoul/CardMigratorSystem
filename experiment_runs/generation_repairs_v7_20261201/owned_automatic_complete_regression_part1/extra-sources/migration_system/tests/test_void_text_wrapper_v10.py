"""Source-owned removal of an added inert text wrapper beside a native void."""
import unittest
from test_void_sibling_order_staging_v9 import SOURCE,TARGET
from test_modular_system import PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings


class VoidTextWrapperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def repair(self,source,target):return target_syntax(self.settings,source,target,normalize=True)

    def test_exact_text_wrapper_and_order_restore_without_touching_script(self):
        target=TARGET.replace('{{name}}%','<span>{{name}}%</span>')
        r=self.repair(SOURCE,target)
        self.assertIn('source_owned_void_text_unwrap_and_order_v10',str(r['changes']))
        self.assertIn('<label>{{name}}<input',r['code'])
        self.assertNotIn('<span>',r['code'])
        self.assertEqual(target.split('<script>',1)[1],r['code'].split('<script>',1)[1])
        self.assertEqual(self.repair(SOURCE,r['code'])['code'],r['code'])

    def test_unknown_wrapper_attributes_payloads_scopes_or_additional_elements_refuse(self):
        target=TARGET.replace('{{name}}%','<span>{{name}}%</span>')
        for wrong in [target.replace('<span>','<span class="caption">'),
            target.replace('<span>','<span on-click="change">'),
            target.replace('{{name}}%','{{other}}%'),
            target.replace('<span>','<span><b>bad</b>'),
            target.replace('change($event)','change(other)'),
            target.replace('<main>','<main s-if="other">'),
            target.replace('value="{{count}}"','value="{{count}}" VALUE="{{other}}"')]:
            r=self.repair(SOURCE,wrong)
            self.assertNotIn('source_owned_void_text_unwrap_and_order_v10',str(r['changes']),wrong)

    def test_previously_added_equal_native_alias_is_preserved(self):
        target=TARGET.replace('value="{{count}}"','value="{{count}}" VALUE="{{count}}"').replace(
            '{{name}}%','<span>{{name}}%</span>')
        r=self.repair(SOURCE,target)
        self.assertIn('source_owned_void_text_unwrap_and_order_v10',str(r['changes']))
        self.assertEqual(r['code'].count('VALUE='),1)
        self.assertNotIn('<span>',r['code'])


if __name__=='__main__':unittest.main()
