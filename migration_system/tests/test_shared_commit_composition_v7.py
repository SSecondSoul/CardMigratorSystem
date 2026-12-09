"""Whole-source shared-record transaction proof, not a mutation blanket waiver."""
import unittest
from test_semantic_comparison_v1 import inspect
from test_modular_system import PROJECT
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

DATA="{items:[{id:1,day:'a',start:'09'},{id:2,day:'a',start:'10'},{id:3,day:'b',start:'11'}],active:'a',saved:true}"
GETTER="return this.items.filter(row=>row.day===this.active).slice().sort((a,b)=>a.start.localeCompare(b.start));"
MOVE="""const rows=this.visible.slice();const target=index+delta;if(target<0||target>=rows.length)return;
const temp=rows[index].start;rows[index].start=rows[target].start;rows[target].start=temp;
const mapped={};rows.forEach(item=>mapped[item.id]=item);
const next=this.items.map(item=>mapped[item.id]?Object.assign({},mapped[item.id]):item);
this.assign('items',next);this.assign('saved',false);this.notify(next);"""
TEMPLATE='<main><span v-for="row in visible" :key="row.id">{{row.id}}:{{row.start}}</span><button @click="move(0,1)">move</button></main>'
SOURCE='<template>'+TEMPLATE+'</template><script>module.exports={data(){return '+DATA+'},computed:{visible(){'+GETTER+'}},methods:{assign(key,value){this[key]=value},send(name,payload){this.$emit(name,payload)},notify(items){this.send("changed",items)},move(index,delta){'+MOVE+'}}}</script>'
TARGET='<template>'+TEMPLATE.replace('v-for="row in visible" :key="row.id"','s-for="row in visible trackby row.id"').replace('@click','on-click')+'</template><script>const san=require("san");const DataTypes=san.DataTypes;module.exports=san.defineComponent({initData(){return '+DATA+'},dataTypes:{},computed:{visible(){'+GETTER.replace('this.items','this.data.get("items")').replace('this.active','this.data.get("active")')+'}},assign(key,value){this.data.set(key,value)},send(name,payload){this.fire(name,payload)},notify(items){this.fire("changed",items)},move(index,delta){'+MOVE.replace('this.visible','this.data.get("visible")').replace('this.items','this.data.get("items")').replace('this.assign(','this.data.set(')+'}})</script>'


def codes(source,code):
    result=legacy_stage(PROJECT/'engine','validate',source=source,code=code,ssm={})
    return {x['code'] for x in result['validation_errors']}


class SharedCommitCompositionTests(unittest.TestCase):
    def test_inlined_notification_and_exact_native_projection_complete_the_commit_proof(self):
        r=inspect(SOURCE,TARGET)
        self.assertEqual(r['code'],TARGET)
        contract=r['shared_record_contracts'][0]
        self.assertTrue(contract['landed'])
        self.assertTrue(contract['reactive_commit_proven'])
        self.assertNotIn('nested_state_mutation',codes(SOURCE,TARGET))

    def test_wrong_commit_notification_projection_or_observer_remains_unproven(self):
        for source,code in [(SOURCE,TARGET.replace("set('items',next)","set('other',next)")),
            (SOURCE,TARGET.replace('this.fire("changed",items)','this.fire("changed",items);this.fire("audit",items)')),
            (SOURCE,TARGET.replace('row.day===','row.day!==')),
            (SOURCE,TARGET.replace('dataTypes:{},','dataTypes:{},inited(){this.watch("items",()=>{})},')),
            (SOURCE.replace('methods:{','methods:{replace(){this.notify=outside},'),TARGET),
            (SOURCE.replace('methods:{','watch:{items(){}},methods:{'),TARGET)]:
            self.assertIn('nested_state_mutation',codes(source,code))

    def test_proof_for_one_method_does_not_hide_another_method_mutation(self):
        code=TARGET.replace('move(index,delta){','unrelated(){this.data.get("items").push({id:99})},move(index,delta){')
        self.assertIn('nested_state_mutation',codes(SOURCE,code))

    def test_identical_child_method_bytes_do_not_borrow_the_parent_owner_proof(self):
        body=MOVE.replace('this.visible','this.data.get("visible")').replace('this.items','this.data.get("items")').replace('this.assign(','this.data.set(')
        child='const Other=san.defineComponent({initData(){return '+DATA+'},move(index,delta){'+body+'}});'
        code=TARGET.replace('const DataTypes=san.DataTypes;','const DataTypes=san.DataTypes;'+child)
        self.assertIn('nested_state_mutation',codes(SOURCE,code))

    def test_real_browser_moves_keep_source_dom_and_shallow_record_projection(self):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,TARGET,{},[{'name':'move','type':'click','selector':'button'}])
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
