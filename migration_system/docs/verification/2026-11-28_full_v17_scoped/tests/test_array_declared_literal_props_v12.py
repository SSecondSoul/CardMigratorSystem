"""Vue array-form prop declarations still preserve the types of bound literals."""
import unittest
from test_component_literal_props_v11 import SOURCE,TARGET,RULE
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile

ARRAY_SOURCE=SOURCE.replace('props:{size:Number,active:Boolean}',"props:['size','active']")


class ArrayDeclaredPropsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings=load_settings(project_root=PROJECT,environ={})

    def test_array_declaration_is_not_mistaken_for_unknown_component_contract(self):
        result=target_syntax(self.settings,ARRAY_SOURCE,TARGET,normalize=True)
        self.assertEqual(sum(c['rule']==RULE for c in result['changes']),2)
        self.assertIn('size="{{250}}" active="{{false}}"',result['code'])

    def test_array_spread_duplicates_nonstring_members_and_undeclared_prop_are_not_proofs(self):
        for declared in ("['size',...unknown,'active']","['size','size','active']","[unknown,'active']","['other','active']"):
            source=ARRAY_SOURCE.replace("['size','active']",declared)
            code=TARGET.replace('active="false"','active="{{false}}"')
            result=target_syntax(self.settings,source,code,normalize=True)
            self.assertFalse(any(c['rule']==RULE for c in result['changes']))

    def test_real_browser_literal_types_match_array_declared_vue_props(self):
        browser=BrowserEvaluator(self.settings,profile(self.settings))
        result=target_syntax(self.settings,ARRAY_SOURCE,TARGET,normalize=True)
        raw=browser.evaluate(ARRAY_SOURCE,result['code'],{},[])
        self.assertFalse(raw['san']['errors'],raw['san']['errors'])
        self.assertEqual(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])


if __name__=='__main__':unittest.main()
