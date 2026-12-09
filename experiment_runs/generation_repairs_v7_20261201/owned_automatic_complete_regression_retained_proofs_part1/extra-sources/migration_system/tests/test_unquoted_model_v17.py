"""Quote only the exact source-owned native v-model operand, not a new binding."""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.stages.dom_comparison import compare_control_state

SOURCE='''<template><section><select v-model="period"><option value="week">Week</option><option value="month">Month</option></select><input v-model="query"><textarea v-model="notes"></textarea><output>{{period}}|{{query}}|{{notes}}</output></section></template>
<script>export default {data(){return {period:'week',query:'hello',notes:'memo'}}}</script><style></style>'''
TARGET='''<template><section><select value={= period =}><option value="week">Week</option><option value="month">Month</option></select><input value={= query =}><textarea value={= notes =}></textarea><output>{{period}}|{{query}}|{{notes}}</output></section></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {period:'week',query:'hello',notes:'memo'}}})</script><style></style>'''
RULE='source_owned_native_two_way_binding_quotes_v17'


class UnquotedModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.settings=load_settings(project_root=PROJECT,environ={})

    def norm(self,source=SOURCE,code=TARGET):
        return target_syntax(self.settings,source,code,normalize=True)

    def test_quotes_whole_existing_operand_without_replacing_fields_or_script(self):
        r=self.norm()
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertEqual(sum(c['rule']==RULE for c in r['changes']),3,r)
        for field in ('period','query','notes'):self.assertIn('value="{= '+field+' =}"',r['code'])
        self.assertEqual(r['code'].split('<script>')[1],TARGET.split('<script>')[1])
        self.assertEqual(self.norm(code=r['code'])['changes'],[])

    def test_arbitrary_fields_spacing_and_native_number_keep_existing_binding(self):
        source=SOURCE.replace('period','window').replace('query','amount').replace('<input ','<input type="number" ')
        code=TARGET.replace('period','window').replace('query','amount').replace('<input ','<input type="number" ').replace('{= amount =}','{=\tamount\t=}')
        r=self.norm(source,code)
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertIn('value="{=\tamount\t=}"',r['code'])

    def test_redundant_true_root_guard_does_not_deadlock_the_two_syntax_repairs(self):
        r=self.norm(code=TARGET.replace('<section>','<section s-if="true">'))
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertNotIn('s-if="true"',r['code'])
        for field in ('period','query','notes'):self.assertIn('value="{= '+field+' =}"',r['code'])

    def test_unquoted_select_lost_option_and_true_root_compose_without_scope_guess(self):
        source='''<template><main :class="{active:active}"><div><select v-model="chosen"><option v-for="entry in entries" :key="entry" :value="entry">{{entry}}</option></select></div></main></template><script>export default {data(){return {active:true,chosen:'a',entries:['a','b']}}}</script>'''
        code='''<template><main s-if="true" class="{{active?'active':''}}"><div><select value={= chosen =}><s-for="entry in entries trackby entry">{{entry}}</s-for></select></div></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {active:true,chosen:'a',entries:['a','b']}}})</script>'''
        r=self.norm(source,code)
        self.assertEqual(r['after']['status'],'pass',r)
        self.assertIn('<option s-for="entry in entries trackby entry" value="{{entry}}">',r['code'])
        self.assertEqual(self.norm(source,r['code'])['changes'],[])
        for rejected in (code.replace('s-if="true"','s-if="active"'),code.replace('<div>','<div s-if="true">')):
            self.assertIn('<s-for=',self.norm(source,rejected)['code'])

    def test_unknown_fields_modifiers_scopes_custom_controls_and_incomplete_binding_refuse(self):
        for source,code in (
            (SOURCE,TARGET.replace('{= period =}','{= other =}')),
            (SOURCE.replace('v-model="period"','v-model.number="period"'),TARGET),
            (SOURCE.replace('v-model="period"','v-model.trim="period"'),TARGET),
            (SOURCE.replace('v-model="period"','v-model="record.period"'),TARGET),
            (SOURCE.replace('<section>','<section v-for="period in periods">'),TARGET.replace('<section>','<section s-for="period in periods">')),
            (SOURCE.replace('<select ','<picker ').replace('</select>','</picker>'),TARGET.replace('<select ','<picker ').replace('</select>','</picker>')),
            (SOURCE,TARGET.replace('{= period =}','{= period')),
            (SOURCE,TARGET.replace('{= period =}','{= period || fallback =}')),
            (SOURCE.replace('data(){','components:{select:{}},data(){'),TARGET),
            (SOURCE,TARGET.replace('initData(){','components:{select:{}},initData(){')),
        ):
            with self.subTest(source=source,code=code):
                r=self.norm(source,code)
                self.assertNotIn('value="{= period =}"',r['code'])
        # Correctly quoted expressions are not rewritten, and a source :value
        # alone never authorizes two-way model syntax.
        r=self.norm(SOURCE.replace('v-model="period"',':value="period"'),TARGET)
        self.assertNotIn('value="{= period =}"',r['code'])

    def test_live_select_text_and_textarea_updates_match_source(self):
        r=self.norm();self.assertEqual(r['after']['status'],'pass',r)
        actions=[{'name':'period','type':'select','selector':'select','value':'month'},
                 {'name':'query','type':'input','selector':'input','value':'changed'},
                 {'name':'notes','type':'input','selector':'textarea','value':'details'}]
        observed=BrowserEvaluator(self.settings,profile(self.settings)).evaluate(SOURCE,r['code'],{},actions)
        self.assertFalse(observed['san']['errors'],observed['san']['errors'])
        for left,right in zip(observed['vue']['snapshots'],observed['san']['snapshots']):
            # DOM input attributes differ by native reflection policy; the live
            # control values and rendered output must really update.
            self.assertTrue(compare_control_state(left['styles'],right['styles'])['equal'],left['name'])
            def output(n):
                if n.get('tag')=='output':return n
                return next((v for child in n.get('children',[]) if (v:=output(child)) is not None),None)
            self.assertEqual(output(left['dom']),output(right['dom']))


if __name__=='__main__':unittest.main()
