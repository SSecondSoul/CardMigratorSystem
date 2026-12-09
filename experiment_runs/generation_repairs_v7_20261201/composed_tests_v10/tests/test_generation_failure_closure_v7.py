"""Generic defects found in the frozen v6 corpus, not name-specific repairs."""
import json
import subprocess
import unittest
from unittest.mock import patch
from test_modular_system import PROJECT, ModularFixture, FakeBrowser, SAN
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax


def sfc(template, options, source=False):
    script = 'module.exports={' + options + '}' if source else (
        'const san=require("san");module.exports=san.defineComponent({' + options + '})')
    return '<template>' + template + '</template><script>' + script + '</script><style></style>'


class TemplateClosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_settings(project_root=PROJECT, environ={})

    def test_raw_directive_datastore_read_becomes_source_field(self):
        source = sfc('<div><p v-if="!locked">A</p></div>', 'data(){return {locked:false}}', True)
        code = sfc('<div><p s-if="!this.data.get(\'locked\')">A</p></div>', 'initData(){return {locked:false}}')
        result = target_syntax(self.settings, source, code, normalize=True)
        self.assertIn('s-if="!locked"', result['code'])
        self.assertEqual(result['after']['status'], 'pass')

    def test_raw_directive_different_source_condition_is_not_guessed(self):
        source = sfc('<div><p v-if="!locked">A</p></div>', 'data(){return {locked:false}}', True)
        code = sfc('<div><p s-if="this.data.get(\'locked\')">A</p></div>', 'initData(){return {locked:false}}')
        result = target_syntax(self.settings, source, code, normalize=True)
        self.assertIn('this.data.get', result['code'])

    def test_matching_redundant_loop_key_removed_without_dropping_trackby(self):
        source = sfc('<ul><li v-for="row in rows" :key="row.id">{{row.id}}</li></ul>', 'data(){return {rows:[]}}', True)
        code = sfc('<ul><li s-for="row in rows trackby row.id" key="{{row.id}}">{{row.id}}</li></ul>', 'initData(){return {rows:[]}}')
        result = target_syntax(self.settings, source, code, normalize=True)
        self.assertNotIn(' key=', result['code'])
        self.assertIn('trackby row.id', result['code'])

    def test_nonmatching_loop_key_is_retained_for_review(self):
        source = sfc('<ul><li v-for="row in rows" :key="row.id">{{row.id}}</li></ul>', 'data(){return {rows:[]}}', True)
        code = sfc('<ul><li s-for="row in rows trackby row.id" key="{{row.other}}">{{row.id}}</li></ul>', 'initData(){return {rows:[]}}')
        result = target_syntax(self.settings, source, code, normalize=True)
        self.assertIn('key="{{row.other}}"', result['code'])

    def test_source_key_is_moved_into_loop_when_trackby_is_missing(self):
        source = sfc('<ul><li v-for="row in rows" :key="row.id">{{row.id}}</li></ul>', 'data(){return {rows:[]}}', True)
        code = sfc('<ul><li s-for="row in rows" key="{= row.id =}">{{row.id}}</li></ul>', 'initData(){return {rows:[]}}')
        result = target_syntax(self.settings, source, code, normalize=True)
        self.assertIn('s-for="row in rows trackby row.id"', result['code'])
        self.assertNotIn(' key=', result['code'])
        self.assertEqual(target_syntax(self.settings, source, result['code'], normalize=True)['changes'], [])


class DefaultFactoryClosureTests(unittest.TestCase):
    def plan(self, source, code):
        proc = subprocess.run(['node', str(PROJECT / 'engine/migration_pipeline/utils/parent_prop_semantics.cjs')],
            input=json.dumps({'vue': source, 'code': code, 'repair': True}).encode(),
            capture_output=True, timeout=20, check=True)
        return json.loads(proc.stdout)

    def test_source_clock_default_factory_keeps_call_per_instance(self):
        source = sfc('<p>{{stamp}} {{icon}}</p>', 'props:{stamp:{type:Number,default:()=>Date.now()},icon:{type:String,default:"!"}}', True)
        code = sfc('<p>{{stamp}} {{icon}}</p>', 'initData(){return {}},dataTypes:{stamp:san.DataTypes.number,icon:san.DataTypes.string}')
        result = self.plan(source, code)
        self.assertIn('Date.now()', result['code'])
        self.assertIn('restored_source_parent_prop_defaults', result['changes'])
        self.assertIn('icon:', result['code'])

    def test_target_shadowed_clock_refuses_clock_but_keeps_missing_literal(self):
        source = sfc('<p>{{stamp}} {{icon}}</p>', 'props:{stamp:{type:Number,default:()=>Date.now()},icon:{type:String,default:"!"}}', True)
        code = sfc('<p>{{stamp}} {{icon}}</p>', 'initData(){return {}},dataTypes:{stamp:san.DataTypes.number,icon:san.DataTypes.string}').replace('const san=', 'const Date={now(){return 1}};const san=')
        result = self.plan(source, code)
        self.assertNotIn('stamp: Date.now()', result['code'])
        self.assertIn('icon', result.get('addable_default_fields', []))

    def test_unknown_default_does_not_disable_unrelated_literal_defaults(self):
        source = sfc('<p>{{icon}}</p>', 'props:{stamp:{type:Number,default:()=>fetchClock()},icon:{type:String,default:"!"}}', True)
        code = sfc('<p>{{icon}}</p>', 'initData(){return {}}')
        result = self.plan(source, code)
        self.assertNotIn('fetchClock()', result['code'])
        self.assertIn('icon', result.get('addable_default_fields', []))

    def test_ordinary_date_consumers_do_not_disable_source_clock_factory(self):
        source = sfc('<p>{{stamp}}</p>', 'props:{stamp:{type:Number,default:()=>Date.now()}},computed:{label(){return new Date(this.stamp).getTime()}}', True)
        code = sfc('<p>{{stamp}}</p>', 'initData(){return {}},computed:{label(){return new Date(this.data.get("stamp")).getTime()}}')
        result = self.plan(source, code)
        self.assertIn('stamp', result.get('addable_default_fields', []))

    def test_mutated_native_clock_refuses_factory_without_blocking_literal(self):
        source = sfc('<p>{{stamp}} {{icon}}</p>', 'props:{stamp:{type:Number,default:()=>Date.now()},icon:{type:String,default:"!"}}', True)
        code = sfc('<p>{{stamp}} {{icon}}</p>', 'initData(){return {}}').replace('const san=', 'Date.now=()=>1;const san=')
        result = self.plan(source, code)
        self.assertNotIn('stamp', result.get('addable_default_fields', []))
        self.assertIn('icon', result.get('addable_default_fields', []))


class SyntaxRoundClosureTests(ModularFixture, unittest.TestCase):
    def test_syntax_neutral_rule_changes_do_not_consume_the_only_repair_round(self):
        class Browser(FakeBrowser):
            def syntax(self, source, code, normalize=False):
                failed = 'BROKEN_SCRIPT' in code
                diagnosis = {'status': 'fail' if failed else 'pass', 'diagnostics': [
                    {'code': 'target_script_syntax_error', 'message': 'missing closing parenthesis'}] if failed else [],
                    'diagnostic_count': int(failed), 'overflow': False}
                if normalize:
                    changed = code.replace('BROKEN_ATTRIBUTE', 'FIXED_ATTRIBUTE')
                    return {'code': changed, 'changes': ['fixture_attribute_only'] if changed != code else [],
                        'before': diagnosis, 'after': diagnosis}
                return diagnosis
        self.service.browser = Browser()
        self.model.codes = [SAN.replace('Hello', 'BROKEN_SCRIPT BROKEN_ATTRIBUTE'), SAN]
        key = self.enqueue(max_repair_rounds=1)
        with patch('card_migration_system.application.migrations.generation_messages', return_value=([{'role': 'user', 'content': 'test'}], {})):
            report = self.run_graph(key)
        self.assertEqual(report['status'], 'finished')
        self.assertEqual(self.model.calls, 2)
        self.assertEqual(self.service.cached(key, 'revisions/1.json')['origin'], 'model_repair')


if __name__ == '__main__':
    unittest.main()
