"""Ignored San directives must become real, Source-owned class bindings."""
import json
import unittest
from test_modular_system import PROJECT
from test_class_template_reads_production_v21 import production_propose as propose
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


SOURCE='''<template><main><button @click="flip">flip</button><i v-for="item in items" class="badge" :class="['kind', item.type]">{{item.label}}</i><b :class="value > 0 ? 'up' : 'down'">trend</b></main></template><script>
module.exports={data(){return {items:[{label:'s',type:'success'},{label:'a',type:['nested',{'active':true,'disabled':false}]},{label:'o',type:{pending:true,failed:false}},{label:'n',type:null}],value:0}},methods:{flip(){this.items=[{label:'s',type:'failed'},{label:'a',type:['new',{'active':false,'disabled':true}]},{label:'o',type:{pending:false,failed:true}},{label:'n',type:17}];this.value=1}}}</script>'''
TARGET='''<template><main><button on-click="flip">flip</button><i s-for="item in items" class="badge" s-class="{= item.type =}">{{item.label}}</i><b s-class="up: value > 0, down: value < 0">trend</b></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {items:[{label:'s',type:'success'},{label:'a',type:['nested',{'active':true,'disabled':false}]},{label:'o',type:{pending:true,failed:false}},{label:'n',type:null}],value:0}},flip(){this.data.set('items',[{label:'s',type:'failed'},{label:'a',type:['new',{'active':false,'disabled':true}]},{label:'o',type:{pending:false,failed:true}},{label:'n',type:17}]);this.data.set('value',1)}})</script>'''


class IgnoredClassDirectiveTests(unittest.TestCase):
    def test_detects_readonly_then_physically_repairs_and_reenters(self):
        readonly=propose(SOURCE,TARGET,repair=False)
        self.assertEqual(readonly['code'],TARGET)
        self.assertEqual(len(readonly['findings']),2)
        result=propose(SOURCE,TARGET)
        self.assertNotIn('s-class=',result['code'])
        self.assertIn('source_owned_ignored_class_directive_v62',result['changes'])
        self.assertIn('__sourceClassValue_',result['code'])
        self.assertIn('flip(){'+TARGET.split('flip(){')[1],result['code'])
        fresh=propose(SOURCE,result['code'])
        self.assertEqual(fresh['code'],result['code'])
        self.assertEqual(fresh['findings'],[])
        self.assertEqual(fresh['changes'],[])
        self.assertEqual(len(fresh['mapped_bindings']),2)

    def test_browser_preserves_strings_nested_arrays_objects_and_reactive_changes(self):
        result=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},[
            {'name':'new-values','type':'click','selector':'button'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
            self.assertEqual(len(raw[side]['snapshots']),2)
        for left,right in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(left['dom'],right['dom'])['raw_metric']['distance'],0,left['name'])
        self.assertNotEqual(raw['san']['snapshots'][0]['dom'],raw['san']['snapshots'][1]['dom'])

    def test_altered_owned_helper_or_template_operands_are_not_certified(self):
        fixed=propose(SOURCE,TARGET)['code']
        for changed in (fixed.replace('return res.trim();','return res;'),
                        fixed.replace("(['kind',item.type])","(['kind',item.label])")):
            self.assertNotEqual(changed,fixed)
            result=propose(SOURCE,changed)
            self.assertIn('source_class_binding_not_landed',{f['code'] for f in result['findings']})
            self.assertEqual(result['code'],changed)

    def test_unknown_source_calls_changed_scope_existing_tokens_and_native_shadow_are_refused(self):
        for source,target in (
            (SOURCE.replace("['kind', item.type]","makeClass(item)"),TARGET),
            (SOURCE,TARGET.replace('item in items','item in other')),
            (SOURCE,TARGET.replace('class="badge"','class="wrong"')),
            (SOURCE,TARGET.replace("const san=require('san');","const Array={isArray(){return false}};const san=require('san');")),
        ):
            result=propose(source,target)
            self.assertNotIn('__sourceClassValue_',result['code'])
            self.assertIn('s-class="{= item.type =}"',result['code'])

    def test_existing_source_business_s_class_is_not_reinterpreted(self):
        source=SOURCE.replace('class="badge"','s-class="business" class="badge"')
        result=propose(source,TARGET)
        self.assertIn('s-class="{= item.type =}"',result['code'])

    def test_duplicate_unused_s_class_is_removed_without_duplicate_class_tokens(self):
        source='''<template><i class="badge" :class="{active:flag}">x</i></template><script>module.exports={data(){return {flag:true}}}</script>'''
        target='''<template><i class="{{flag?'badge active':'badge'}}" s-class="active: flag">x</i></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {flag:true}}})</script>'''
        result=propose(source,target)
        self.assertNotIn('s-class=',result['code'])
        self.assertEqual(result['code'].count('class='),1)
        self.assertNotIn('__sourceClassValue_',result['code'])
        self.assertEqual(propose(source,result['code'])['findings'],[])

    def test_frozen_registered_inline_owners_use_the_same_generic_rule(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v60_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertEqual(result['code'].count('s-class='),0)
        self.assertEqual(len([p for p in result['proofs'] if p.get('registered_owner_and_scope_proven')]),5)
        self.assertEqual(propose(source,result['code'])['findings'],[])
        # The queue/watch/array business problems are not repaired or waived by
        # this class-only rule. No generated business method is rewritten.
        self.assertIn('watch(){',result['code'])


if __name__=='__main__':unittest.main()
