"""Shared prompts preserve root/branch ownership and native binding modes."""
import json
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.prompts.migration import generation_messages
from card_migration_system.prompts.san_contract import CONSTRAINTS,POLICY,SHA256
from card_migration_system.stages.syntax import syntax_repair_messages
import card_migration_system.stages.repair as repair

ROOT_RULE='Do not split one source root into copied conditional roots'
MODE_RULE='only source v-model maps to two-way binding'


class NativeSharedContractTests(unittest.TestCase):
    def test_all_three_paths_use_the_same_root_and_native_binding_contract(self):
        self.assertEqual(POLICY,'san-shared-generation-repair-v11')
        self.assertIn(ROOT_RULE,CONSTRAINTS)
        self.assertIn(MODE_RULE,CONSTRAINTS)
        self.assertIn('checked/defaultChecked and reset semantics',CONSTRAINTS)
        settings=load_settings(project_root=PROJECT,environ={})
        messages,audit=generation_messages(settings,{'template':{},'script':{}},[])
        self.assertIn(CONSTRAINTS,messages[0]['content'])
        self.assertEqual(audit['generation_context']['shared_san_contract'],{'policy':POLICY,'sha256':SHA256})
        self.assertEqual(repair.CONSTRAINTS,CONSTRAINTS)
        self.assertIn(CONSTRAINTS,syntax_repair_messages('','',{'diagnostics':[],'diagnostic_count':0})[0]['content'])

    def test_syntax_repair_keeps_source_and_rejected_root_evidence_without_full_evaluation_append(self):
        source='<template><section><div v-if="ready">yes</div><div v-else>no</div></section></template>'
        target='<template><section s-if="ready">yes</section><section s-else>no</section></template>'
        diagnostics=[{'code':'target_template_syntax_error','message':'independent malformed loop'}]
        messages=syntax_repair_messages(source,target,{'diagnostics':diagnostics,'diagnostic_count':1},[{'reason':'wrong root ownership'}])
        self.assertIn(ROOT_RULE,messages[0]['content'])
        data=json.loads(messages[1]['content'])
        self.assertEqual(data['source_vue'],source)
        self.assertEqual(data['current_san'],target)
        self.assertEqual(data['diagnostics'],diagnostics)
        self.assertEqual(data['rejected_attempts'],[{'reason':'wrong root ownership'}])
        self.assertNotIn('ssm',data);self.assertNotIn('evaluation',data)


if __name__=='__main__':
    unittest.main()
