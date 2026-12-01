"""The source registered JS alias is not the San runtime template tag."""
from copy import deepcopy
from hashlib import sha256
import unittest

from test_modular_system import PROJECT
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor

SOURCE = '''<template><section><any-widget label="hello"/></section></template><script>
const AnyWidget={name:'AnyWidget',props:['label'],template:`<div>{{label}}</div>`};
export default {components:{AnyWidget}}</script><style></style>'''
TARGET = '''<template><section><any-widget label="hello"/></section></template><script>
const san=require('san');const DataTypes=san.DataTypes;
const AnyWidget=san.defineComponent({dataTypes:{label:DataTypes.string},template:`<div>{{label}}</div>`});
module.exports=san.defineComponent({components:{'any-widget':AnyWidget},dataTypes:{},initData(){return {}}})</script><style></style>'''


class ComponentRegistryTagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ssm = cls.extract(SOURCE)

    @staticmethod
    def extract(source):
        return SSMExtractor(PROJECT / 'engine').extract(source.encode(), 'Unrelated.vue',
            sha256(source.encode()).hexdigest())['ssm']

    def codes(self, source=SOURCE, target=TARGET, ssm=None):
        result = legacy_stage(PROJECT / 'engine', 'validate', source=source, code=target, ssm=ssm or self.ssm)
        return [d['code'] for d in result['validation_errors']]

    def test_source_registered_runtime_tag_not_js_alias_is_accepted_without_editing_code(self):
        item = self.ssm['script']['options']['components'][0]
        self.assertEqual(item['registered_name'], 'AnyWidget')
        self.assertEqual(item['registered_tag'], 'any-widget')
        self.assertNotIn('missing_component_registration', self.codes())
        source, target = SOURCE.replace('AnyWidget', 'OtherChip').replace('any-widget', 'other-chip'), TARGET.replace('AnyWidget', 'OtherChip').replace('any-widget', 'other-chip')
        self.assertNotIn('missing_component_registration', self.codes(source, target, self.extract(source)))

    def test_pascal_alias_alone_does_not_satisfy_a_required_san_kebab_tag(self):
        target = TARGET.replace("'any-widget':AnyWidget", "'AnyWidget':AnyWidget")
        self.assertIn('missing_component_registration', self.codes(target=target))

    def test_undefined_identifier_and_child_only_registry_still_fail(self):
        target = TARGET.replace("'any-widget':AnyWidget", "'any-widget':UndeclaredWidget")
        self.assertIn('unresolved_component_registration', self.codes(target=target))
        child_only = TARGET.replace('dataTypes:{label:', "components:{'any-widget':AnyWidget},dataTypes:{label:").replace("components:{'any-widget':AnyWidget},dataTypes:{}", 'dataTypes:{}')
        self.assertIn('missing_component_registration', self.codes(target=child_only))

    def test_legacy_metadata_without_registered_tag_keeps_explicit_alias_fallback(self):
        ssm = deepcopy(self.ssm)
        ssm['script']['options']['components'][0].pop('registered_tag')
        self.assertNotIn('missing_component_registration', self.codes(
            target=TARGET.replace("'any-widget':AnyWidget", "'AnyWidget':AnyWidget"), ssm=ssm))

    def test_missing_registration_rule_uses_the_same_runtime_tag_as_the_validator(self):
        code = TARGET.replace('const AnyWidget=san.defineComponent', 'const anyWidget=san.defineComponent').replace(
            "components:{'any-widget':AnyWidget},dataTypes:{}", "\n  components:{},\n  dataTypes:{}")
        before = self.codes(target=code)
        self.assertIn('missing_component_registration', before)
        fixed = legacy_stage(PROJECT / 'engine', 'rules', source=SOURCE, code=code, ssm=self.ssm,
            errors=[{'code': 'missing_component_registration', 'message': 'missing owned child'}], visual_errors=[])
        self.assertNotEqual(fixed['code'], code)
        self.assertNotIn('missing_component_registration', self.codes(target=fixed['code']))
        self.assertIn("'any-widget': anyWidget", fixed['code'])


if __name__ == '__main__':
    unittest.main()
