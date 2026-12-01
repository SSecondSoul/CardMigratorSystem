"""Source :checked restores real HTML/default state, not a DOM exemption."""
from hashlib import sha256
import json
import unittest
from test_modular_system import PROJECT
from test_native_fidelity_v19 import pair
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.structure import tree_distance,ssm_template_tree,target_template_tree
from card_migration_system.stages.dom_comparison import compare_control_state

RULE='source_native_checked_attribute_reflection_v19'


class NativeCheckedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source,code):
        return target_syntax(self.settings,source,code,normalize=True)

    def test_same_pure_path_acquires_checked_coercion_and_exact_alias_idempotently(self):
        source,target=pair('<label v-for="row in rows" :key="row.id"><input type="checkbox" :checked="row.active"/></label>',
            '<label s-for="row in rows trackby row.id"><input type="checkbox" checked="{{row.active}}"/></label>')
        result=self.norm(source,target)
        self.assertIn(RULE,[c['rule'] for c in result['changes']])
        self.assertIn('defaultChecked=',result['code'])
        self.assertEqual(result['after']['status'],'pass',result['after'])
        self.assertEqual(self.norm(source,result['code'])['code'],result['code'])
        self.assertEqual(result['code'].split('<script>')[1],target.split('<script>')[1])

    def test_wrong_value_vmodel_custom_type_existing_alias_and_missing_source_never_gain_proof(self):
        source,target=pair('<input type="checkbox" :checked="flag"/>','<input type="checkbox" checked="{{flag}}"/>')
        for left,right in [(source,target.replace('{{flag}}','{{other}}')),
                (source.replace(':checked="flag"','v-model="flag"'),target),
                (source.replace('<input ','<x-input '),target.replace('<input ','<x-input ')),
                (source.replace('type="checkbox"',':type="kind"'),target.replace('type="checkbox"','type="{{kind}}"')),
                (source.replace(':checked="flag"',''),target),
                (source,target.replace('<input ','<input defaultChecked="business" ')),
                (source.replace('<input ','<input :defaultChecked="false" '),target),
                (source.replace('<input ','<input defaultChecked="business" '),target),
                (source.replace('<input ','<input value="a" '),target.replace('<input ','<input value="a" '))]:
            with self.subTest(source=left,target=right):
                self.assertNotIn(RULE,[c['rule'] for c in self.norm(left,right)['changes']])

    def predicate(self):
        source,target=pair('<label v-for="row in rows" :key="row.id"><input type="checkbox" :checked="contains(row.id, selected)"/></label>',
            '<label s-for="row in rows trackby row.id"><input type="checkbox" checked="{{contains(row.id, selected)}}"/></label>',
            "{rows:[{id:'a'},{id:'b'}],selected:['a']}")
        return (source.replace('methods:{','methods:{contains(id,values){return values.includes(id)},'),
            target.replace('initData(){','contains(id,values){return values.includes(id)},initData(){'))

    def test_owned_readonly_predicate_is_generic_not_name_specific(self):
        source,target=self.predicate()
        for old,new in [('contains','contains'),('contains','hasEntry')]:
            result=self.norm(source.replace(old,new),target.replace(old,new))
            self.assertIn(RULE,[c['rule'] for c in result['changes']])
            self.assertEqual(self.norm(source.replace(old,new),result['code'])['code'],result['code'])

    def test_effectful_unknown_predicate_wrong_arguments_and_target_mutations_are_refused(self):
        source,target=self.predicate()
        cases=[(source.replace('return values.includes(id)','values.push(id);return true'),target),
            (source,target.replace('return values.includes(id)','return values.pop()')),
            (source,target.replace('contains(row.id, selected)','contains(other, selected)')),
            (source.replace('contains(row.id, selected)','external(row.id, selected)'),target.replace('contains(row.id, selected)','external(row.id, selected)'))]
        for left,right in cases:
            with self.subTest(source=left):
                self.assertNotIn(RULE,[c['rule'] for c in self.norm(left,right)['changes']])

    def test_actual_dom_live_checked_empty_string_and_native_reset_match_source(self):
        state='{rows:'+json.dumps([{'id':str(i),'active':v} for i,v in enumerate([True,False,None,0,1,'','false',[],[1]])])+'}'
        source,target=pair('<form><label v-for="row in rows" :key="row.id"><input type="checkbox" :checked="row.active"/>{{row.id}}</label><button type="reset">reset</button></form>',
            '<form><label s-for="row in rows trackby row.id"><input type="checkbox" checked="{{row.active}}"/>{{row.id}}</label><button type="reset">reset</button></form>',state)
        result=self.norm(source,target)
        self.assertIn(RULE,[c['rule'] for c in result['changes']])
        observed=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(source,result['code'],{},[
            {'name':'native-toggle','type':'click','selector':'input'},
            {'name':'reset','type':'click','selector':'button'}])
        self.assertEqual(observed['vue']['errors'],[]);self.assertEqual(observed['san']['errors'],[])
        ssm=SSMExtractor(self.settings.repository_root).extract(source.encode(),'CheckedCase.vue',sha256(source.encode()).hexdigest())['ssm']
        self.assertEqual(tree_distance(ssm_template_tree(ssm,observed['source_ast'].get('class_bindings')),target_template_tree(observed['target_ast']['tree']))['distance'],0)
        checked=legacy_stage(self.settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        self.assertNotIn('invalid_san_boolean_two_way_binding',[e['code'] for e in checked['validation_errors']])
        for a,b in zip(observed['vue']['snapshots'],observed['san']['snapshots']):
            self.assertEqual(tree_distance(a['dom'],b['dom'])['distance'],0,a['name'])
            self.assertTrue(compare_control_state(a['styles'],b['styles'])['equal'],a['name'])

    def test_named_radio_group_retains_native_mutual_exclusion_and_reset(self):
        source,target=pair('<form><label v-for="row in rows" :key="row.id"><input type="radio" name="group" :checked="row.active"/></label><button type="reset">reset</button></form>',
            '<form><label s-for="row in rows trackby row.id"><input type="radio" name="group" checked="{{row.active}}"/></label><button type="reset">reset</button></form>')
        result=self.norm(source,target)
        self.assertIn(RULE,[c['rule'] for c in result['changes']])
        observed=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(source,result['code'],{},[
            {'name':'select-first','type':'click','selector':'input'},{'name':'reset','type':'click','selector':'button'}])
        self.assertEqual(observed['san']['errors'],[])
        for a,b in zip(observed['vue']['snapshots'],observed['san']['snapshots']):
            self.assertEqual(tree_distance(a['dom'],b['dom'])['distance'],0,a['name'])
            self.assertTrue(compare_control_state(a['styles'],b['styles'])['equal'],a['name'])


if __name__=='__main__':
    unittest.main()
