"""Rendered structure defects can originate in source state, not only markup."""
import json
import unittest
from test_modular_system import PROJECT
from card_migration_system.prompts.repair_context import relevant_ssm,project_prompt

SSM={'template':{'source':'<p>{{items.length}}</p>'},
     'script':{'options':{'lifecycle_hooks':[{'name':'mounted','body':'this.loadItems()'}],
         'methods':[{'name':'loadItems','body':"this.items=this.sampleItems()"},
                    {'name':'sampleItems','body':"return [{title:'source fallback'}]"}]}},
     'binding_graph':{'nodes':[{'name':'items','from':'sampleItems'}]},
     'styles':{'css_rules':[{'not_needed_for_dom_text':True}]},'unrelated':'OMIT_ME'}


def evaluation(code):
    return {'diagnostics':[{'code':code,'differences':[{'path':'root.0','expected':'#text:1','actual':'#text:0'}]}],
            'dimensions':{'visual':'pass','structure':'fail','static':'pass'}}


class DOMStateContextTests(unittest.TestCase):
    def test_dom_only_failure_retains_source_initialization_and_binding_dependencies(self):
        selected,audit=relevant_ssm(SSM,evaluation('rendered_dom_mismatch'))
        self.assertEqual(selected.get('script'),SSM['script'])
        self.assertEqual(selected.get('binding_graph'),SSM['binding_graph'])
        self.assertNotIn('unrelated',selected)
        self.assertNotIn('styles',selected)
        self.assertEqual(audit['selection'],'error_related_sections')

    def test_runtime_control_position_failure_also_keeps_state_cause_evidence(self):
        selected,_=relevant_ssm(SSM,evaluation('rendered_control_position_mismatch'))
        self.assertEqual(selected.get('script'),SSM['script'])
        self.assertEqual(selected.get('binding_graph'),SSM['binding_graph'])

    def test_pure_template_syntax_does_not_mechanically_resend_script_or_styles(self):
        selected,_=relevant_ssm(SSM,evaluation('invalid_s_for_key_binding'))
        self.assertNotIn('script',selected)
        self.assertNotIn('binding_graph',selected)
        self.assertIn('template',selected)

    def test_actual_model_prompt_receives_source_fallback_not_just_target_and_template(self):
        current='CURRENT_SAN_UNCHANGED'
        prompt='--- SSM ---\n'+json.dumps(SSM,ensure_ascii=False,indent=2)+'\n\n--- Current San Code ---\n'+current
        projected,audit=project_prompt(prompt,SSM,evaluation('rendered_dom_mismatch'))
        self.assertIn('source fallback',projected)
        self.assertIn('loadItems',projected)
        self.assertNotIn('OMIT_ME',projected)
        self.assertTrue(projected.endswith(current))
        self.assertFalse(audit['full_evaluation_appended'])


if __name__=='__main__':unittest.main()
