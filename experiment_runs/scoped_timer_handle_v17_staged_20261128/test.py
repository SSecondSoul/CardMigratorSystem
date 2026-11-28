"""An owned native timer handle is not a Vue data read or arbitrary public key."""
import unittest
from test_semantic_comparison_v1 import inspect

SOURCE='''<template><b>{{ticks}}</b></template><script>export default {data(){return {ticks:0}},mounted(){this._clockHandle=setInterval(()=>this.assignField('ticks',this.ticks+1),60000)},beforeDestroy(){clearInterval(this._clockHandle)},methods:{assignField(field,next){this[field]=next}}}</script><style></style>'''
TARGET='''<template><b>{{ticks}}</b></template><script>const san=require('san');const DataTypes=san.DataTypes;module.exports=san.defineComponent({dataTypes:{},initData(){return {ticks:0}},attached(){this._clockHandle=setInterval(()=>{this.data.set('ticks',this.data.get('ticks')+1)},60000)},disposed(){clearInterval(this._clockHandle)},assignField(field,next){this.data.set(field,next)}})</script><style></style>'''


def proof(source=SOURCE,code=TARGET):
    r=inspect(source,code)
    entry=next(c for c in r['method_contracts'] if c.get('dynamic_assignment'))
    return entry['dynamic_assignment']['scoped_proof']


class ScopedTimerHandleTests(unittest.TestCase):
    def test_closed_private_native_handle_and_ignored_callback_return_are_proven(self):
        p=proof()
        self.assertEqual(p['status'],'proven_for_source_internal_calls',p)
        self.assertFalse(p['arbitrary_key_semantics_proven'])
        self.assertIn('ticks',p['source_keys'])

    def test_names_are_not_tied_to_one_component_or_handle(self):
        source=SOURCE.replace('_clockHandle','_pulseToken').replace('assignField','store').replace('ticks','elapsed')
        code=TARGET.replace('_clockHandle','_pulseToken').replace('assignField','store').replace('ticks','elapsed')
        self.assertEqual(proof(source,code)['status'],'proven_for_source_internal_calls')

    def test_changed_delay_body_cleanup_escape_native_shadow_and_runtime_name_refuse(self):
        for source,code in (
            (SOURCE,TARGET.replace('60000','30000')),
            (SOURCE,TARGET.replace("get('ticks')+1","get('ticks')+2")),
            (SOURCE,TARGET.replace('clearInterval(this._clockHandle)','clearTimeout(this._clockHandle)')),
            (SOURCE,TARGET.replace('clearInterval(this._clockHandle)','')),
            (SOURCE,TARGET.replace('disposed(){','escaped(){return this._clockHandle},disposed(){')),
            (SOURCE,TARGET.replace("const san=",'const setInterval=outside;const san=')),
            (SOURCE.replace('_clockHandle','_data'),TARGET.replace('_clockHandle','_data')),
            (SOURCE.replace('ticks:0','ticks:0,_clockHandle:null'),TARGET.replace('ticks:0','ticks:0,_clockHandle:null')),
        ):
            with self.subTest(source=source,code=code):self.assertEqual(proof(source,code)['status'],'unproven')


if __name__=='__main__':unittest.main()
