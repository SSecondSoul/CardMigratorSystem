"""Known detector families select evidence; future errors still fail closed."""
from copy import deepcopy
import json
import unittest

from test_modular_system import PROJECT
from card_migration_system.prompts.repair_context import POLICY, relevant_ssm, project_prompt


def source_evidence():
    return {'schema_version': 3, 'schema_name': 'generic', 'metadata': {'component': 'RenamedSample'},
        'san_generation_contract': {'must_preserve': True},
        'script': {'options': {'methods': [{'name': 'applyChange', 'body_full': 'this.field = value;'}],
                              'props': [{'name': 'seed', 'default': {'nested': [1, 2]}}]}},
        'template': {'dom_tree': {'source_tag': 'section'}},
        'binding_graph': {'nodes': [{'state': 'field', 'writer': 'applyChange'}]},
        'styles': {'style_blocks': [{'content': '.mark { color: red; }'}],
                   'css_rules': [{'duplicated_css_observation': 'not canonical source'}]},
        'style_model': {'duplicated_css_observation': 'not canonical source'},
        'event_model': {'not_needed_for_these_detectors': True}}


def observation(codes, visual='pass'):
    return {'dimensions': {'visual': visual, 'static': 'fail'},
            'diagnostics': [{'code': code, 'location': 'template.root'} for code in codes],
            'required': ['static', 'compile_runtime', 'structure', 'visual', 'source_baseline']}


class ContextCatalogTests(unittest.TestCase):
    def test_every_current_v5_code_has_explicit_section_selection_not_name_rules(self):
        # Detector vocabulary, deliberately not a list of component names.
        codes = ('invalid_component_prop_two_way_binding', 'invalid_dynamic_attribute_binding',
                 'invalid_san_computed_direct_access', 'invalid_san_event_handler_syntax',
                 'missing_self_click_guard', 'missing_watch_migration',
                 'unsupported_san_inline_template_member_call', 'vue_methods_wrapper', 'vue_this_state',
                 'missing_prop_dependent_initialization', 'san_style_scoped',
                 'source_filter_method_not_landed', 'source_record_update_not_landed',
                 'source_shared_record_projection_not_landed', 'target_browser_error',
                 'target_sfc_syntax_error', 'target_template_syntax_error')
        for code in codes:
            with self.subTest(code=code):
                ssm = source_evidence()
                selected, manifest = relevant_ssm(ssm, observation([code]))
                self.assertEqual(manifest['selection'], 'error_related_sections')
                self.assertEqual(manifest['unknown_codes'], [])
                self.assertNotIn('event_model', selected)

    def test_compound_runtime_errors_keep_full_methods_defaults_graph_and_children(self):
        ssm = source_evidence()
        ssm['sub_components'] = [{'name': 'AnyNestedWidget', 'definition': {'methods': ['full body']}}]
        saved = deepcopy(ssm)
        selected, manifest = relevant_ssm(ssm, observation([
            'vue_this_state', 'invalid_component_prop_two_way_binding', 'missing_watch_migration']))
        self.assertEqual(manifest['selection'], 'error_related_sections')
        for key in ('script', 'template', 'binding_graph', 'sub_components'):
            self.assertEqual(selected[key], ssm[key])
        self.assertNotIn('styles', selected)
        self.assertEqual(ssm, saved)

    def test_style_errors_preserve_canonical_css_not_duplicate_rule_tables(self):
        ssm = source_evidence()
        selected, manifest = relevant_ssm(ssm, observation(['san_style_scoped'], visual='fail'))
        self.assertEqual(manifest['selection'], 'error_related_sections')
        self.assertEqual(selected['styles']['style_blocks'], ssm['styles']['style_blocks'])
        self.assertNotIn('css_rules', selected['styles'])
        self.assertNotIn('style_model', selected)

    def test_future_mixed_or_empty_codes_never_silently_drop_source_information(self):
        ssm = source_evidence()
        for codes in ([], ['future_detector'], ['vue_this_state', 'future_detector']):
            with self.subTest(codes=codes):
                selected, manifest = relevant_ssm(ssm, observation(codes))
                self.assertEqual(selected, ssm)
                self.assertEqual(manifest['selection'], 'full_ssm_fallback')
                self.assertEqual(manifest['omitted_sections'], [])

    def test_projection_changes_only_evidence_boundary_and_records_new_policy(self):
        ssm = source_evidence()
        code = '<template><div>KEEP_CURRENT_CODE</div></template>'
        prompt = 'KEEP_CONTRACT\n--- SSM ---\n' + json.dumps(ssm, ensure_ascii=False, indent=2) + '\n\n' + code
        actual, manifest = project_prompt(prompt, ssm, observation(['vue_this_state']))
        self.assertEqual(POLICY, 'repair-evidence-projection-v3')
        self.assertEqual(manifest['ssm_selection']['selection'], 'error_related_sections')
        self.assertTrue(actual.endswith(code))
        self.assertIn('KEEP_CONTRACT', actual)
        self.assertFalse(manifest['full_evaluation_appended'])
        self.assertNotIn('duplicated_css_observation', actual)


if __name__ == '__main__':
    unittest.main()
