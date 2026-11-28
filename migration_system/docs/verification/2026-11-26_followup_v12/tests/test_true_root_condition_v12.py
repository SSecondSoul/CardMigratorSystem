"""Remove an invented tautological root branch, not arbitrary conditional scope."""
import unittest
from test_array_declared_literal_props_v12 import ARRAY_SOURCE,TARGET
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax

RULE='source_proven_redundant_true_root_condition_v1'


class TrueRootConditionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,s,c):return target_syntax(self.settings,s,c,normalize=True)

    def test_invented_true_root_is_removed_and_then_typed_props_are_repaired(self):
        code=TARGET.replace('<section>','<section s-if="true">')
        result=self.norm(ARRAY_SOURCE,code)
        self.assertTrue(any(c['rule']==RULE for c in result['changes']))
        self.assertNotIn('s-if="true"',result['code'])
        self.assertIn('size="{{250}}" active="{{false}}"',result['code'])
        self.assertEqual(self.norm(ARRAY_SOURCE,result['code'])['changes'],[])

    def test_false_variable_source_owned_or_loop_condition_is_not_removed(self):
        for source,code in (
            (ARRAY_SOURCE,TARGET.replace('<section>','<section s-if="false">')),
            (ARRAY_SOURCE,TARGET.replace('<section>','<section s-if="shown">')),
            (ARRAY_SOURCE.replace('<section>','<section v-if="true">'),TARGET.replace('<section>','<section s-if="true">')),
            (ARRAY_SOURCE,TARGET.replace('<section>','<section s-if="true" s-for="x in rows">')),
        ):
            self.assertFalse(any(c['rule']==RULE for c in self.norm(source,code)['changes']))

    def test_root_sibling_else_custom_root_or_unknown_owner_does_not_get_proof(self):
        code=TARGET.replace('<section>','<section s-if="true">')
        for source,target in (
            (ARRAY_SOURCE,code.replace('</section>','</section><aside s-else>other</aside>')),
            (ARRAY_SOURCE.replace('section','unknown-root'),code.replace('section','unknown-root')),
            (ARRAY_SOURCE.replace('module.exports={','module.exports={mixins:[unknown],'),code),
        ):
            self.assertFalse(any(c['rule']==RULE for c in self.norm(source,target)['changes']))


if __name__=='__main__':unittest.main()
