"""Runtime capability probe, not automatic permission to waive mutation checks.

Any production repair still needs whole-source-method and observer proofs.
The installed San types explicitly expose DataChangeOption.force.
"""
import unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><b>{{count}}</b><i>{{label}}</i><small>{{same}}</small><button @click="add">add</button><button @click="rename">rename</button></main></template><script>module.exports={data(){return {rows:[{id:1,label:'a'}],same:true}},computed:{count(){return this.rows.length},label(){return this.rows[0].label}},methods:{add(){const before=this.rows;const row=before[0];before.push({id:2,label:'b'});this.same=this.rows===before&&this.rows[0]===row},rename(){const row=this.rows[0];row.label='changed';this.same=this.rows[0]===row}}}</script>'''
TARGET='''<template><main><b>{{count}}</b><i>{{label}}</i><small>{{same}}</small><button on-click="add">add</button><button on-click="rename">rename</button></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,label:'a'}],same:true}},computed:{count(){return this.data.get('rows').length},label(){return this.data.get('rows')[0].label}},add(){const before=this.data.get('rows');const row=before[0];before.push({id:2,label:'b'});this.data.set('rows',before,{force:true});this.data.set('same',this.data.get('rows')===before&&this.data.get('rows')[0]===row)},rename(){const row=this.data.get('rows')[0];row.label='changed';this.data.set('rows',this.data.get('rows'),{force:true});this.data.set('same',this.data.get('rows')[0]===row)}})</script>'''


class ForcedRootRuntimeTests(unittest.TestCase):
    def evaluate(self,code):
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,code,{},[
            {'type':'click','name':'add','selector':'button:first-of-type'},
            {'type':'click','name':'rename','selector':'button:last-of-type'}])

    def test_public_force_commit_preserves_array_and_record_identity_and_updates_computed(self):
        raw=self.evaluate(TARGET)
        self.assertEqual(raw['san']['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0,a['name'])

    def test_same_pointer_nonforced_set_is_a_real_reactivity_bug(self):
        raw=self.evaluate(TARGET.replace(',{force:true}',''))
        a,b=raw['vue']['snapshots'][-1],raw['san']['snapshots'][-1]
        self.assertGreater(compare_dom(a['dom'],b['dom'],raw.get('comparison_policy'))['metric']['distance'],0)


if __name__=='__main__':unittest.main()
