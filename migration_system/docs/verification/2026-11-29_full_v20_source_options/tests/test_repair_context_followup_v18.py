"""Diagnostics exposed after syntax recovery must not become unknown context."""
import unittest
from test_repair_context_catalog_v18 import observation, source_evidence
from card_migration_system.prompts.repair_context import relevant_ssm


class FollowupContextTests(unittest.TestCase):
    def test_known_initialization_payload_and_computed_contract_keep_source_evidence(self):
        for code in ('reserved_init_data_method_collision', 'invalid_san_inline_event_payload',
                     'source_computed_option_not_landed'):
            with self.subTest(code=code):
                ssm = source_evidence()
                selected, audit = relevant_ssm(ssm, observation([code]))
                self.assertEqual(audit['selection'], 'error_related_sections')
                for key in ('script', 'template', 'binding_graph'):
                    self.assertEqual(selected[key], ssm[key])
                self.assertNotIn('event_model', selected)
                self.assertNotIn('styles', selected)

    def test_similar_but_unknown_code_still_preserves_full_ssm(self):
        ssm = source_evidence()
        for code in ('source_computed_future_contract', 'invalid_san_inline_unknown',
                     'reserved_unproven_namespace'):
            selected, audit = relevant_ssm(ssm, observation([code]))
            self.assertEqual(audit['selection'], 'full_ssm_fallback')
            self.assertEqual(selected, ssm)


if __name__ == '__main__':
    unittest.main()
