"""Finite source classes preserve independent conditions, including NaN."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE = '''<template><div><span class="value" :class="{positive:balance>=0,negative:balance<0}">amount</span></div></template><script>
module.exports={data(){return {balance:0}}}</script>'''
TARGET = '''<template><div><span class="value{{balance>=0 ? ' positive' : ' negative'}}">amount</span></div></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {balance:0}}})</script>'''


def classes(source, code, repair=True):
    proc = subprocess.run(['node', str(PROJECT / 'engine/migration_pipeline/utils/class_binding_semantics.cjs')],
        input=json.dumps({'vue': source, 'code': code, 'repair': repair}).encode(), capture_output=True, timeout=20, check=True)
    value = json.loads(proc.stdout)
    if value.get('error'): raise AssertionError(value)
    return value


class FiniteClassRecoveryTests(unittest.TestCase):
    def test_collapsed_complement_is_repaired_not_declared_equivalent(self):
        before = classes(SOURCE, TARGET, False)
        self.assertIn('source_class_binding_not_landed', [x['code'] for x in before['findings']])
        result = classes(SOURCE, TARGET)
        self.assertIn('restored_source_finite_conditional_class_map_v7', result['changes'])
        self.assertIn('balance<0', result['code'])
        self.assertNotIn('source_class_binding_not_landed', [x['code'] for x in classes(SOURCE, result['code'], False)['findings']])

    def test_unknown_target_tokens_are_not_deleted_by_finite_recovery(self):
        result = classes(SOURCE, TARGET.replace(' negative', ' unexpected'))
        self.assertNotIn('restored_source_finite_conditional_class_map_v7', result['changes'])
        self.assertIn('unexpected', result['code'])

    def test_effectful_target_conditions_are_not_duplicated_or_erased(self):
        code = TARGET.replace('balance>=0 ?', 'sideEffect() ?')
        result = classes(SOURCE, code)
        self.assertEqual(result['code'], code)

    def test_condition_not_present_in_the_source_is_not_guessed(self):
        code = TARGET.replace('balance>=0 ?', 'balance<42 ?')
        self.assertEqual(classes(SOURCE, code)['code'], code)

    def test_literal_array_class_can_lower_only_matching_datastore_reads(self):
        source = SOURCE.replace('class="value" :class="{positive:balance>=0,negative:balance<0}"', ':class="[\'value\',{positive:balance>=0}]"')
        code = TARGET.replace("class=\"value{{balance>=0 ? ' positive' : ' negative'}}\"", "class=\"{{'value'+(this.data.get('balance')>=0 ? ' positive' : '')}}\"")
        settings = load_settings(project_root=PROJECT, environ={})
        result = target_syntax(settings, source, code, normalize=True)
        self.assertNotIn('this.data.get', result['code'].split('</template>')[0])
        self.assertEqual(target_syntax(settings, source, result['code'], normalize=True)['code'], result['code'])

    def test_real_browser_preserves_negative_nan_and_zero_conditions(self):
        buttons='<button @click="negative">negative</button><button @click="invalid">NaN</button><button @click="zero">zero</button>'
        source=SOURCE.replace('<div>', '<div>'+buttons).replace('return {balance:0}}}',
            'return {balance:0}},methods:{negative(){this.balance=-1},invalid(){this.balance=NaN},zero(){this.balance=0}}}')
        code=TARGET.replace('<div>', '<div>'+buttons.replace('@click=', 'on-click=')).replace('return {balance:0}}}',
            'return {balance:0}},negative(){this.data.set("balance",-1)},invalid(){this.data.set("balance",NaN)},zero(){this.data.set("balance",0)}}')
        style='<style>.positive{color:green}.negative{color:red}</style>'
        source+=style;code+=style
        settings=load_settings(project_root=PROJECT,environ={})
        repaired=classes(source,code)['code']
        repaired=target_syntax(settings,source,repaired,normalize=True)['code']
        result=BrowserEvaluator(settings,profile(settings)).evaluate(source,repaired,{},[
            {'name':name,'type':'click','selector':'button:nth-of-type('+str(i)+')'}
            for i,name in enumerate(['negative','nan','zero'],1)])
        self.assertEqual(result['status'],'completed')
        self.assertEqual(result['san']['errors'],[])
        self.assertEqual(len(result['san']['snapshots']),4)
        for a,b in zip(result['vue']['snapshots'],result['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],result.get('comparison_policy'))['metric']['distance'],0,a['name'])


if __name__ == '__main__':
    unittest.main()
