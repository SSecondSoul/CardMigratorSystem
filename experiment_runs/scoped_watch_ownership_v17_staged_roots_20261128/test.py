"""Source watcher calls need their own receiver/owner, never the inited label."""
import unittest
from test_semantic_comparison_v1 import inspect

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
        ):
            with self.subTest(code=code):self.assertEqual(proof(code=code)['status'],'unproven')


if __name__=='__main__':unittest.main()
