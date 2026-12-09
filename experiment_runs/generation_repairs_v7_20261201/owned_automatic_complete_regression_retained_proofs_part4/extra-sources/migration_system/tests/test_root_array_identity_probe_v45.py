"""In-place array publication needs splice deltas, including owned aliases.

Capability evidence only. No mutation validator waiver or production compiler.
These fixtures deliberately use native, stateless repeated elements, no child
prop consumers or source watchers.
"""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><button class="add" @click="add">add</button><ul><li v-for="row in rows" :key="row.id">{{row.id}}</li></ul><p>{{savedIds}}|{{identity}}</p></main></template><script>
module.exports={data(){return {rows:[{id:1},{id:2}],saved:null,identity:true,nextId:3}},created(){this.saved=this.rows},computed:{savedIds(){return (this.saved||[]).map(row=>row.id).join(',')}},methods:{
add(){const rows=this.rows;rows.unshift({id:this.nextId++});rows.pop();this.identity=rows===this.saved&&rows===this.rows}}}</script>'''
TARGET='''<template><main><button class="add" on-click="add">add</button><ul><li s-for="row in rows trackby row.id">{{row.id}}</li></ul><p>{{savedIds}}|{{identity}}</p></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1},{id:2}],saved:null,identity:true,nextId:3}},inited(){this.data.set('saved',this.data.get('rows'))},computed:{savedIds(){return (this.data.get('saved')||[]).map(row=>row.id).join(',')}},
__publish(){const rows=this.data.get('rows');for(const field of ['rows','saved'])if(this.data.get(field)===rows)this.data.set(field,rows,{force:true})},
add(){const rows=this.data.get('rows'),id=this.data.get('nextId');this.data.set('nextId',id+1);rows.unshift({id});this.__publish();rows.pop();this.__publish();this.data.set('identity',rows===this.data.get('saved')&&rows===this.data.get('rows'))}})</script>'''
SPLICE_TARGET=TARGET.replace(
    "__publish(){const rows=this.data.get('rows');for(const field of ['rows','saved'])if(this.data.get(field)===rows)this.data.set(field,rows,{force:true})}",
    "__publish(delta){const rows=this.data.get('rows');for(const field of ['rows','saved'])if(this.data.get(field)===rows)this.data.fire({...delta,type:2,expr:{type:4,paths:[{type:1,value:field}]},option:{force:true}})}"
).replace('rows.unshift({id});this.__publish();rows.pop();this.__publish();',
    "const item={id};rows.unshift(item);this.__publish({index:0,deleteCount:0,value:[],insertions:[item]});const index=rows.length-1,removed=rows.pop();this.__publish({index,deleteCount:1,value:[removed],insertions:[]});")


class RootArrayIdentityProbeTests(unittest.TestCase):
    def evaluate(self,code):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,code,{},[
            {'name':'first-inplace-update','type':'click','selector':'.add'},
            {'name':'second-inplace-update','type':'click','selector':'.add'},
        ])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        return raw

    def test_public_splice_notices_keep_array_identity_and_all_owned_root_aliases_react(self):
        raw=self.evaluate(SPLICE_TARGET)
        self.assertEqual(len(raw['vue']['snapshots']),3)
        self.assertEqual(len(raw['san']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('#text:4,3|true',str(raw['san']['snapshots'][-1]['dom']))

    def test_publishing_only_main_root_leaves_the_other_root_computed_cache_stale(self):
        raw=self.evaluate(SPLICE_TARGET.replace("['rows','saved']","['rows']"))
        self.assertGreater(compare_dom(raw['vue']['snapshots'][1]['dom'],raw['san']['snapshots'][1]['dom'])['raw_metric']['distance'],0)

    def test_repeated_same_reference_root_set_does_not_encode_array_insertion_and_removal(self):
        raw=self.evaluate(TARGET)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][1]['dom'],raw['san']['snapshots'][1]['dom'])['raw_metric']['distance'],0)

    def test_copying_the_array_during_notification_breaks_existing_alias_and_next_mutation(self):
        code=TARGET.replace('this.data.set(field,rows,{force:true})',"this.data.set(field,[...rows],{force:true})")
        raw=self.evaluate(code)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][-1]['dom'],raw['san']['snapshots'][-1]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
