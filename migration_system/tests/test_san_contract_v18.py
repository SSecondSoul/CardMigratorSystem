"""Generation and repair share the proven tag and cooked-template requirements."""
from hashlib import sha256
import unittest
from test_modular_system import PROJECT
from test_refactor_reuse import SOURCE
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.prompts.migration import generation_messages
from card_migration_system.prompts.san_contract import CONSTRAINTS, POLICY, SHA256, repair_targets
from card_migration_system.stages.syntax import syntax_repair_messages


class SharedSanContractTests(unittest.TestCase):
    def test_ssm_generation_and_syntax_repair_keep_the_same_new_source_contract(self):
        self.assertEqual(POLICY, 'san-shared-generation-repair-v16')
        self.assertIn('same-reference data.set', CONSTRAINTS)
        for phrase in ('array-form props','redundant native input/change','target.checked','parent unpacking'):
            self.assertIn(phrase,CONSTRAINTS)
        settings = load_settings(project_root=PROJECT, environ={})
        ssm = SSMExtractor(PROJECT / 'engine').extract(SOURCE.encode(), 'Counter.vue',
            sha256(SOURCE.encode()).hexdigest())['ssm']
        messages, audit = generation_messages(settings, ssm, [])
        self.assertIn(CONSTRAINTS, messages[0]['content'])
        self.assertEqual(audit['generation_context']['shared_san_contract'], {'policy': POLICY, 'sha256': SHA256})
        for phrase in ('registered_tag', 'registered_name', 'cooked inline template', 'static JS literal',
                       'HTML entities', 'literal values'):
            self.assertIn(phrase, CONSTRAINTS)
        repaired = syntax_repair_messages(SOURCE, '<template/>', {'diagnostics': [], 'diagnostic_count': 0})
        self.assertIn(CONSTRAINTS, repaired[0]['content'])

    def test_direct_source_ablation_is_not_silently_changed_to_the_ssm_strategy(self):
        settings = load_settings(project_root=PROJECT, environ={})
        messages, audit = generation_messages(settings, {}, [], strategy='direct', source=SOURCE)
        self.assertEqual(messages[-1]['content'], SOURCE)
        self.assertNotIn(CONSTRAINTS, messages[0]['content'])
        self.assertEqual(audit['strategy'], 'direct')

    def test_syntax_checklist_points_to_cooked_literal_boundaries(self):
        hints = repair_targets([{'code': 'target_template_syntax_error'}])
        self.assertEqual(hints[0]['family'], 'syntax')
        self.assertIn('cooked', hints[0]['instruction'])
        self.assertIn('JS literal', hints[0]['instruction'])

    def test_ignored_class_has_shared_generation_repair_and_causal_guidance(self):
        self.assertIn('San does not implement s-class',CONSTRAINTS)
        self.assertIn('nested arrays',CONSTRAINTS)
        self.assertIn('explicitly',CONSTRAINTS)
        hints=repair_targets([{'code':'source_class_binding_not_landed'}])
        self.assertEqual(hints[0]['family'],'class_binding')
        self.assertIn('ignored s-class',hints[0]['instruction'])


if __name__ == '__main__':
    unittest.main()
