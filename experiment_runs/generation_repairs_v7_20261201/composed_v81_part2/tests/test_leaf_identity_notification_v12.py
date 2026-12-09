"""Public Data.fire SET notification after mutation, without immutableSet copies.

The installed San typings expose Data.fire(DataChangeInfo), DataChangeType.SET=1
and parseExpr. This is a runtime capability probe, not a mutation-check waiver.
"""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><ul><li v-for="row in rows" :key="row.id"><span>{{row.status}}</span><button class="row" @click="rename(row)">rename</button></li></ul><b>{{same}}</b><button class="cycle" @click="cycle">cycle</button></main></template>
<script>module.exports={data(){return {rows:[{id:1,status:'pending'}],same:true}},methods:{
cycle(){const before=this.rows;const row=before[0];row.status='done';this.same=this.rows===before&&this.rows[0]===row},
rename(row){row.status='checked';this.same=this.rows[0]===row}}}</script>'''
TARGET='''<template><main><ul><li s-for="row in rows trackby row.id"><span>{{row.status}}</span><button class="row" on-click="rename(row)">rename</button></li></ul><b>{{same}}</b><button class="cycle" on-click="cycle">cycle</button></main></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,status:'pending'}],same:true}},
cycle(){const before=this.data.get('rows');const row=before[0];row.status='done';
this.data.fire({type:1,expr:san.parseExpr('rows[0].status'),value:row.status,option:{force:true}});
this.data.set('same',this.data.get('rows')===before&&this.data.get('rows')[0]===row)},
rename(row){row.status='checked';this.data.fire({type:1,expr:san.parseExpr('rows[0].status'),value:row.status,option:{force:true}});this.data.set('same',this.data.get('rows')[0]===row)}})</script>'''


class LeafIdentityNotificationTests(unittest.TestCase):
    def evaluate(self,code):
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,code,{},[
            {'name':'mutate-and-notify-leaf','type':'click','selector':'button.cycle'},
            {'name':'receive-original-record-from-loop','type':'click','selector':'button.row'}])

    def test_public_notification_updates_loop_without_replacing_root_record_or_loop_alias(self):
        raw=self.evaluate(TARGET)
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_documented_accessor_shape_needs_no_free_san_reference_in_the_method(self):
        code=TARGET.replace("san.parseExpr('rows[0].status')",
            "{type:4,paths:[{type:1,value:'rows'},{type:2,value:0},{type:1,value:'status'}]}")
        raw=self.evaluate(code)
        self.assertEqual(raw['san']['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_deep_set_force_really_replaces_references_even_when_values_render_correctly(self):
        code=TARGET.replace("this.data.fire({type:1,expr:san.parseExpr('rows[0].status'),value:row.status,option:{force:true}})",
            "this.data.set('rows[0].status',row.status,{force:true})")
        raw=self.evaluate(code)
        self.assertEqual(raw['san']['errors'],[])
        a,b=raw['vue']['snapshots'][1],raw['san']['snapshots'][1]
        self.assertGreater(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
