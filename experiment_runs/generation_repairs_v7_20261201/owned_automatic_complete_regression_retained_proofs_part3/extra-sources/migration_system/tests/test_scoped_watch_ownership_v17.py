"""Source watcher calls need their own receiver/owner, never the inited label."""
import unittest
from test_semantic_comparison_v1 import inspect
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

SOURCE='''<template><button @click="change">{{value}}|{{other}}</button></template><script>export default {data(){return {value:false,other:0}},watch:{value(){this.assignField('other',7)}},created(){this.assignField('value',false)},methods:{assignField(field,next){this[field]=next},change(){this.assignField('value',true)}}}</script><style></style>'''
TARGET='''<template><button on-click="change">{{value}}|{{other}}</button></template><script>const san=require('san');const DataTypes=san.DataTypes;module.exports=san.defineComponent({dataTypes:{},initData(){return {value:false,other:0}},inited(){this.watch('value',()=>{this.assignField('other',7)});this.assignField('value',false)},assignField(field,next){this.data.set(field,next)},change(){this.assignField('value',true)}})</script><style></style>'''


def proof(source=SOURCE,code=TARGET):
    r=inspect(source,code)
    entry=next(c for c in r['method_contracts'] if c.get('dynamic_assignment'))
    return entry['dynamic_assignment']['scoped_proof']


class ScopedWatchOwnershipTests(unittest.TestCase):
    def test_source_watch_owner_is_not_an_unconditionally_unknown_receiver(self):
        p=proof()
        self.assertNotIn('source:unknown_this_owner',p['refusals'])
        self.assertEqual(p['status'],'proven_for_source_internal_calls',p)
        self.assertFalse(p['arbitrary_key_semantics_proven'])

    def test_identical_ownership_proof_is_not_tied_to_field_or_helper_names(self):
        source=SOURCE.replace('value','enabled').replace('other','result').replace('assignField','writeField')
        code=TARGET.replace('value','enabled').replace('other','result').replace('assignField','writeField')
        p=proof(source,code)
        self.assertEqual(p['status'],'proven_for_source_internal_calls',p)

    def test_unknown_field_changed_value_unregistered_and_escaped_callbacks_stay_unproven(self):
        for code in (
            TARGET.replace("watch('value'","watch('other'"),
            TARGET.replace("assignField('other',7)","assignField('other',8)"),
            TARGET.replace('inited(){','installLater(){'),
            TARGET.replace("this.watch('value',()=>{this.assignField('other',7)})", "this.watch('value',outsideCallback)"),
            TARGET.replace("this.watch('value',()=>{this.assignField('other',7)});", "this.watch('value',()=>{this.assignField('other',7)});this.watch('value',()=>{this.assignField('other',7)});"),
            TARGET.replace('module.exports=',"Object.defineProperty(san.Component.prototype,'watch',{value:outsideCallback});module.exports="),
            TARGET.replace('</script>',";module.exports.prototype.watch=outsideCallback;</script>"),
        ):
            with self.subTest(code=code):self.assertEqual(proof(code=code)['status'],'unproven')

    def test_inlined_callback_writes_keep_the_watch_owner_not_the_outer_hook(self):
        code=TARGET.replace("this.assignField('other',7)","this.data.set('other',7)")
        p=proof(code=code)
        self.assertEqual(p['status'],'proven_for_source_internal_calls',p)
        self.assertIn('watch:value',[c['caller'] for c in p['calls']['target']])
        self.assertTrue(all(not c['arbitrary_key_semantics_proven'] for c in [p]))

    def test_late_registration_captured_values_and_source_dynamic_keys_do_not_get_a_waiver(self):
        late=TARGET.replace("this.watch('value',()=>{this.assignField('other',7)});this.assignField('value',false)",
            "this.assignField('value',false);this.watch('value',()=>{this.assignField('other',7)})")
        captured=TARGET.replace("const san=",'const captured=7;const san=').replace("assignField('other',7)","assignField('other',captured)")
        for source,code in ((SOURCE,late),(SOURCE,captured),
            (SOURCE.replace("assignField('other',7)","assignField(key,7)"),TARGET),
            (SOURCE,TARGET.replace('inited(){','watch(){},inited(){'))):
            with self.subTest(source=source,code=code):self.assertEqual(proof(source,code)['status'],'unproven')

    def test_composed_body_repair_keeps_one_registration_and_restores_the_complete_source_callback(self):
        code=TARGET.replace("assignField('other',7)","assignField('other',8)").replace("assignField('value',false)","assignField('value',true)")
        r=inspect(SOURCE,code,True)
        self.assertIn('restored_source_internal_setter_caller_bodies',r['changes'])
        self.assertEqual(r['code'].count('this.watch('),1)
        p=proof(code=r['code'])
        self.assertEqual(p['status'],'proven_for_source_internal_calls',p)
        self.assertEqual(inspect(SOURCE,r['code'],True)['code'],r['code'])

    def test_actual_registered_callback_updates_after_the_source_event(self):
        settings=load_settings(project_root=PROJECT,environ={})
        self.assertEqual(proof()['status'],'proven_for_source_internal_calls')
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,TARGET,{},[
            {'name':'change','type':'click','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['san']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])
        self.assertIn('#text:true|7',str(raw['san']['snapshots'][-1]['dom']))

    def test_indirect_watch_callback_is_compared_before_projecting_the_hook_prefix(self):
        source=SOURCE.replace("value(){this.assignField('other',7)}",'value(){this.touch()}').replace(
            'methods:{','methods:{touch(){this.assignField(\'other\',7)},')
        code=TARGET.replace("()=>{this.assignField('other',7)}",'()=>{this.touch()}').replace(
            'assignField(field,next){',"touch(){this.assignField('other',7)},assignField(field,next){")
        self.assertEqual(proof(source,code)['status'],'proven_for_source_internal_calls')
        wrong=code.replace('()=>{this.touch()}','()=>{this.change()}').replace(
            "assignField('value',false)","assignField('value',true)")
        self.assertEqual(proof(source,wrong)['status'],'unproven')
        restored=inspect(source,wrong,True)['code']
        self.assertEqual(restored.count('this.watch('),1)
        self.assertIn('this.touch()',restored)
        self.assertEqual(proof(source,restored)['status'],'proven_for_source_internal_calls')
        self.assertEqual(inspect(source,restored,True)['code'],restored)

    def test_unknown_or_late_indirect_registration_is_never_erased_by_hook_restore(self):
        source=SOURCE.replace("value(){this.assignField('other',7)}",'value(){this.touch()}').replace(
            'methods:{','methods:{touch(){this.assignField(\'other\',7)},')
        code=TARGET.replace("()=>{this.assignField('other',7)}",'()=>{this.touch()}').replace(
            'assignField(field,next){',"touch(){this.assignField('other',7)},assignField(field,next){")
        for invalid in (
            code.replace("this.watch('value',()=>{this.touch()});this.assignField('value',false)",
                "this.assignField('value',true);this.watch('value',()=>{this.touch()})"),
            code.replace("this.assignField('value',false)",
                "this.watch('other',()=>{this.touch()});this.assignField('value',true)"),
        ):
            with self.subTest(code=invalid):
                self.assertEqual(proof(source,invalid)['status'],'unproven')
                result=inspect(source,invalid,True)
                self.assertEqual(result['code'],invalid)
                self.assertNotIn('restored_source_internal_setter_caller_bodies',result['changes'])


if __name__=='__main__':unittest.main()
