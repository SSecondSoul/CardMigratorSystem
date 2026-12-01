"""Keep newly visible parser-unlocked diagnostics focused without prefix guesses."""
import unittest
from test_repair_context_catalog_v18 import observation, source_evidence
from card_migration_system.prompts.repair_context import relevant_ssm


class UnlockedContextTests(unittest.TestCase):
    def test_inline_assignment_math_and_registration_use_complete_related_source(self):
        for code in ('invalid_san_inline_event_assignment', 'missing_component_registration',
                     'unsupported_san_inline_template_math_global'):
            with self.subTest(code=code):
                ssm = source_evidence()
                ssm['sub_components'] = [{'name': 'RenamedChild', 'complete_source': 'no truncation'}]
                selected, audit = relevant_ssm(ssm, observation([code]))
                self.assertEqual(audit['selection'], 'error_related_sections')
                for name in ('template', 'script', 'binding_graph', 'sub_components'):
                    self.assertEqual(selected[name], ssm[name])
                self.assertNotIn('style_model', selected)

    def test_nearby_future_detector_names_do_not_get_guessed_classification(self):
        ssm = source_evidence()
        selected, audit = relevant_ssm(ssm, observation(['unsupported_san_inline_future_runtime']))
        self.assertEqual(audit['selection'], 'full_ssm_fallback')
        self.assertEqual(selected, ssm)


if __name__ == '__main__':
    unittest.main()
