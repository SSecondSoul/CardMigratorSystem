"""Native Source model paths do not authorize arbitrary nested object writes."""
import json
import subprocess
import unittest

from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual

MODULE = PROJECT.parent / 'experiment_runs/v104_source_model_paths_stage.cjs'


def compile_models(source, target):
    proc = subprocess.run(['node', str(MODULE)], input=json.dumps({'source': source, 'code': target}).encode(),
                          capture_output=True, cwd=PROJECT, timeout=45)
    if proc.returncode:
        raise AssertionError(proc.stderr.decode('utf8', 'replace')[:600])
    return json.loads(proc.stdout)


def pair(expression='form.description', target_expression=None):
    target_expression = expression if target_expression is None else target_expression
    source = '<template><textarea v-model="' + expression + '"></textarea></template><script>module.exports={data(){return {form:{description:"",hidden:"no"}}}}</script>'
    target = '<template><textarea value="{=' + target_expression + '=}"></textarea></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {form:{description:"",hidden:"no"}}}})</script>'
    return source, target


class SourceModelPathsTests(unittest.TestCase):
    def test_only_exact_owned_paths_are_exposed_not_the_entire_form_root(self):
        result = compile_models(*pair())
        self.assertTrue(result['eligible'], result.get('error'))
        self.assertEqual(result['owners'][0]['nested_paths'], [['form', 'description']])
        self.assertFalse(result['arbitrary_nested_writes_authorized'])
        self.assertFalse(result['value_semantics_proven'])

    def test_changed_extra_dynamic_and_reflective_bindings_are_not_authorized(self):
        source, target = pair()
        for first, second in [pair(target_expression='form.hidden'),
                              pair('form[key]'), pair('form.__proto__'),
                              (source, target.replace('</textarea>', '</textarea><input value="{=form.hidden=}">'))]:
            with self.subTest(source=first[:55]):
                self.assertFalse(compile_models(first, second)['eligible'])

    def test_actual_forms_produce_five_paths_each_without_component_name_configuration(self):
        for sample, route, root in [('TaskManager', 'parent.components.task-form', 'formData'),
                                    ('MonitoringDashboard', 'parent.components.settings-form', 'localSettings')]:
            with self.subTest(sample=sample):
                result = compile_models(*actual(sample))
                self.assertTrue(result['eligible'], result.get('error'))
                owner = next(row for row in result['owners'] if row['path'] == route)
                self.assertEqual(len(owner['nested_paths']), 5)
                self.assertTrue(all(path[0] == root for path in owner['nested_paths']))
                self.assertFalse(owner['value_semantics_proven'])
                if sample == 'MonitoringDashboard':
                    self.assertEqual(len(owner['template_repairs']), 2)
                    self.assertTrue(all(edit['replacement'] == 'checked' for edit in owner['template_repairs']))

    def test_checkbox_attribute_repair_requires_boolean_default_not_an_array_or_unknown_external_value(self):
        source = '<template><input type="checkbox" v-model="enabled"/></template><script>module.exports={data(){return {enabled:false}}}</script>'
        target = '<template><input type="checkbox" value="{=enabled=}"/></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {enabled:false}}})</script>'
        result = compile_models(source, target)
        self.assertTrue(result['eligible'], result.get('error'))
        self.assertIn('checked=', result['owners'][0]['repaired_template'])
        self.assertFalse(compile_models(source.replace('enabled:false', 'enabled:[]'), target)['eligible'])
        self.assertFalse(compile_models(source.replace('data(){return {enabled:false}}', 'props:{enabled:Boolean}'), target)['eligible'])


if __name__ == '__main__':
    unittest.main()
