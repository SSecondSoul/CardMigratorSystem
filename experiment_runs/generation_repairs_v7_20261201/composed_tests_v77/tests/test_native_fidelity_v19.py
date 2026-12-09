"""Source-bound native fidelity: live DOM, ownership and negative contracts."""
import unittest
from hashlib import sha256

from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.structure import tree_distance,ssm_template_tree,target_template_tree
from card_migration_system.stages.dom_comparison import compare_control_state


def pair(vue, san, state="{rows:[{id:'a',active:false,enabled:true},{id:'b',active:true,enabled:false}],selected:'none',draft:{start:'09:00',value:'first',mode:'all'},flag:false}"):
    source = '<template><section>' + vue + '</section></template><script>export default {data(){return ' + state + '},methods:{toggle(){this.selected="a";this.draft={start:"10:30",value:"second",mode:"one"};this.flag=!this.flag}}}</script>'
    target = '<template><section>' + san + '</section></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return ' + state + '},toggle(){this.data.set("selected","a");this.data.set("draft",{start:"10:30",value:"second",mode:"one"});this.data.set("flag",!this.data.get("flag"))}})</script>'
    return source, target


class NativeFidelityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = load_settings(project_root=PROJECT, environ={})

    def norm(self, source, target):
        return target_syntax(self.settings, source, target, normalize=True)

    def assert_rule(self, result, rule):
        self.assertIn(rule, [c['rule'] for c in result['changes']])
        self.assertEqual(result['after']['status'], 'pass', result['after'])

    def browser_equal(self, source, code, actions):
        observed = BrowserEvaluator(self.settings, profile(self.settings)).evaluate(source, code, {}, actions)
        self.assertEqual(observed['vue']['errors'], [])
        self.assertEqual(observed['san']['errors'], [])
        # Production compares the extracted SSM projection, not raw compiler
        # trees (Vue :key and San trackby have different representations).
        ssm = SSMExtractor(self.settings.repository_root).extract(source.encode(), 'NativeCase.vue', sha256(source.encode()).hexdigest())['ssm']
        expected = ssm_template_tree(ssm, observed['source_ast'].get('class_bindings'))
        self.assertEqual(tree_distance(expected, target_template_tree(observed['target_ast']['tree']))['distance'], 0)
        static = legacy_stage(self.settings.repository_root, 'validate', source=source, code=code, ssm=ssm)
        self.assertFalse([d for d in static['validation_errors'] if 'class_binding' in d['code']], static['validation_errors'])
        for a, b in zip(observed['vue']['snapshots'], observed['san']['snapshots']):
            self.assertEqual(tree_distance(a['dom'], b['dom'])['distance'], 0, a['name'])
            self.assertTrue(compare_control_state(a['styles'], b['styles'])['equal'], a['name'])
        return observed

    def test_multiple_finite_class_terms_in_loop_trim_all_leaves_and_reflect_empty(self):
        exp = "(selected === row.id ? 'selected ' : '') + (row.enabled ? '' : 'disabled')"
        source, target = pair('<article v-for="row in rows" :key="row.id" :class="' + exp + '">x</article>',
                              '<article s-for="row in rows trackby row.id" class="{{' + exp + '}}">x</article>')
        result = self.norm(source, target)
        self.assert_rule(result, 'source_finite_class_serialization_v19')
        self.assertIn('className=', result['code'])
        self.assertEqual(self.norm(source, result['code'])['code'], result['code'])

    def test_object_map_split_target_class_has_exact_branch_proof(self):
        source, target = pair('<div v-for="row, index in rows" :key="row.id" :class="{active: index === 1, done: row.active}">x</div>',
            '<div s-for="row, index in rows trackby row.id" class="{{index === 1 ? \'active\' : \'\'}}{{row.active ? \' done\' : \'\'}}">x</div>')
        result = self.norm(source, target)
        self.assert_rule(result, 'source_finite_class_serialization_v19')
        self.assertIn('className=', result['code'])

    def test_static_prefix_plus_conditional_in_loop_removes_only_outer_whitespace(self):
        source, target = pair('<article v-for="row in rows" :key="row.id" class="entry" :class="{active:row.active}">x</article>',
            '<article s-for="row in rows trackby row.id" class="entry {{row.active ? \'active\' : \'\'}}">x</article>')
        self.assert_rule(self.norm(source, target), 'source_finite_class_serialization_v19')

    def test_classes_with_wrong_tokens_conditions_calls_owners_or_exponential_shape_are_refused(self):
        exp = "(selected === row.id ? 'selected ' : '') + (row.enabled ? '' : 'disabled')"
        source, target = pair('<article v-for="row in rows" :key="row.id" :class="' + exp + '">x</article>',
                              '<article s-for="row in rows trackby row.id" class="{{' + exp + '}}">x</article>')
        cases = [(source, target.replace("'disabled'", "'lost'")),
                 (source, target.replace('selected === row.id', 'selected !== row.id')),
                 (source.replace('row.enabled', 'test(row)'), target.replace('row.enabled', 'test(row)')),
                 (source, target.replace('row in rows', 'row in other')),
                 (source.replace('<article ', '<custom-box ').replace('</article>', '</custom-box>'),
                  target.replace('<article ', '<custom-box ').replace('</article>', '</custom-box>')),
                 (source, target.replace('<article ', '<article className="business" '))]
        for left, right in cases:
            with self.subTest(target=right):
                self.assertNotIn('source_finite_class_serialization_v19', str(self.norm(left, right)['changes']))
        big = ' + '.join("(flag ? 'x ' : '')" for _ in range(6))
        left, right = pair('<div :class="' + big + '">x</div>', '<div class="{{' + big + '}}">x</div>')
        self.assertNotIn('source_finite_class_serialization_v19', str(self.norm(left, right)['changes']))

    def test_class_serialization_changes_actual_dom_with_css_observers_and_click(self):
        exp = "(selected === row.id ? 'selected ' : '') + (row.enabled ? '' : 'disabled')"
        source, target = pair('<article v-for="row in rows" :key="row.id" :class="' + exp + '">x</article><button @click="toggle">go</button>',
                              '<article s-for="row in rows trackby row.id" class="{{' + exp + '}}">x</article><button on-click="toggle">go</button>')
        css = '<style>article[class=""]{color:blue}article[class$=" "]{color:red}</style>'
        source += css
        target += css
        result = self.norm(source, target)
        self.assert_rule(result, 'source_finite_class_serialization_v19')
        observed = self.browser_equal(source, result['code'], [{'name':'change', 'type':'click', 'selector':'button'}])
        self.assertFalse(observed['comparison_policy']['approved'])

    def test_source_one_way_binding_restores_mode_without_touching_handlers(self):
        source, target = pair('<input :value="draft.value"/><div :style="flag ? \'color:red\' : \'color:blue\'">x</div>',
            '<input value="{= draft.value =}"/><div style="{= flag ? \'color:red\' : \'color:blue\' =}">x</div>')
        result = self.norm(source, target)
        self.assert_rule(result, 'source_native_one_way_binding_mode_v19')
        self.assertNotIn('{=', result['code'])
        self.assertEqual(result['code'].split('<script>')[1], target.split('<script>')[1])

    def test_vmodel_wrong_expressions_dynamic_types_custom_controls_and_opaque_scopes_are_not_guessed(self):
        source, target = pair('<input :value="draft.value"/>', '<input value="{= draft.value =}"/>')
        cases = [(source.replace(':value="draft.value"', 'v-model="draft.value"'), target),
                 (source, target.replace('draft.value', 'draft.other')),
                 (source.replace('<input ', '<input :type="kind" '), target.replace('<input ', '<input type="{{kind}}" ')),
                 (source.replace('<input ', '<x-input '), target.replace('<input ', '<x-input ')),
                 (source.replace('<section>', '<section v-for="row in rows">'), target)]
        for left, right in cases:
            with self.subTest(source=left):
                self.assertNotIn('source_native_one_way_binding_mode_v19', str(self.norm(left, right)['changes']))

    def test_member_time_and_single_select_value_attributes_are_reflected_idempotently(self):
        source, target = pair('<input type="time" :value="draft.start"/><select :value="draft.mode"><option value="all">all</option><option value="one">one</option></select>',
            '<input type="time" value="{{draft.start}}"/><select value="{{draft.mode}}"><option value="all">all</option><option value="one">one</option></select>')
        result = self.norm(source, target)
        self.assert_rule(result, 'source_native_member_value_reflection_v19')
        self.assertEqual(result['code'].count(' VALUE='), 2)
        self.assertEqual(self.norm(source, result['code'])['code'], result['code'])

    def test_native_member_values_dom_and_live_states_update_not_comparator_waiver(self):
        source, target = pair('<input type="time" :value="draft.start"/><input :value="draft.value"/><select :value="draft.mode"><option value="all">all</option><option value="one">one</option></select><button @click="toggle">go</button>',
            '<input type="time" value="{{draft.start}}"/><input value="{{draft.value}}"/><select value="{{draft.mode}}"><option value="all">all</option><option value="one">one</option></select><button on-click="toggle">go</button>')
        result = self.norm(source, target)
        self.assert_rule(result, 'source_native_member_value_reflection_v19')
        self.browser_equal(source, result['code'], [{'name':'change', 'type':'click', 'selector':'button'}])

    def test_effectful_member_dynamic_keys_and_unsupported_input_semantics_are_refused(self):
        source, target = pair('<input :value="draft.value"/>', '<input value="{{draft.value}}"/>')
        cases = [(source.replace('draft.value', 'read()'), target.replace('draft.value', 'read()')),
                 (source.replace('draft.value', 'draft[key]'), target.replace('draft.value', 'draft[key]')),
                 (source.replace('draft.value', 'missing.value'), target.replace('draft.value', 'missing.value')),
                 (source.replace('draft.value', 'draft.__proto__'), target.replace('draft.value', 'draft.__proto__')),
                 (source.replace('<input ', '<input type="file" '), target.replace('<input ', '<input type="file" ')),
                 (source.replace('<input ', '<input type="checkbox" '), target.replace('<input ', '<input type="checkbox" ')),
                 (source, target.replace('<input ', '<input VALUE="business" '))]
        for left, right in cases:
            with self.subTest(source=left):
                self.assertNotIn('source_native_member_value_reflection_v19', str(self.norm(left, right)['changes']))

    def test_loop_attached_to_static_parent_is_moved_to_only_source_child(self):
        source, target = pair('<div class="strip"><label v-for="row in rows" :key="row.id"><input :value="row.id"/>{{row.id}}</label></div>',
            '<div class="strip" s-for="row in rows trackby row.id"><label><input value="{{row.id}}"/>{{row.id}}</label></div>')
        result = self.norm(source, target)
        self.assert_rule(result, 'source_owned_loop_child_placement_v19')
        self.assertIn('<label s-for="row in rows trackby row.id">', result['code'])
        self.assertEqual(result['code'].count('s-for='), 1)
        self.assertEqual(self.norm(source, result['code'])['code'], result['code'])

    def test_loop_wrong_key_collection_wrapper_event_mixed_text_extra_child_and_conditional_refuse(self):
        source, target = pair('<div class="strip"><label v-for="row in rows" :key="row.id">{{row.id}}</label></div>',
            '<div class="strip" s-for="row in rows trackby row.id"><label>{{row.id}}</label></div>')
        cases = [(source, target.replace('trackby row.id', 'trackby row.other')),
                 (source, target.replace('in rows', 'in other')),
                 (source.replace('<div ', '<div @click="toggle" '), target.replace('<div ', '<div on-click="toggle" ')),
                 (source.replace('<label ', 'prefix<label '), target.replace('<label>', 'prefix<label>')),
                 (source.replace('</label>', '</label><span>extra</span>'), target.replace('</label>', '</label><span>extra</span>')),
                 (source.replace('<label ', '<label v-if="flag" '), target.replace('<label>', '<label s-if="flag">'))]
        for left, right in cases:
            with self.subTest(source=left):
                self.assertNotIn('source_owned_loop_child_placement_v19', str(self.norm(left, right)['changes']))

    def test_moved_loop_retains_controls_and_actual_dom_order(self):
        source, target = pair('<div class="strip"><label v-for="row in rows" :key="row.id"><input :value="row.id"/>{{row.id}}</label></div>',
            '<div class="strip" s-for="row in rows trackby row.id"><label><input value="{{row.id}}"/>{{row.id}}</label></div>')
        result = self.norm(source, target)
        self.assert_rule(result, 'source_owned_loop_child_placement_v19')
        self.browser_equal(source, result['code'], [])


if __name__ == '__main__':
    unittest.main()
