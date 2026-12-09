"""Capability probe only: one keyed stateful child, not list reconciliation.

No production compiler admission, Source mutation, private San API or metric
normalization. Source and Target render real local state/lifecycle counters.
"""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

KEYS="const objectA={},objectB={},symbolA=Symbol('A'),symbolB=Symbol('B');const keys=[1,'1',null,undefined,objectA,objectB,objectA,symbolA,symbolB,symbolA];"
CODEC="""const objectIds=new WeakMap(),symbolIds=new Map();let nextId=0;
function keyToken(value){if(value==null)return 'null';const type=typeof value;
if(type==='object'||type==='function'){if(!objectIds.has(value))objectIds.set(value,++nextId);return 'object:'+objectIds.get(value)}
if(type==='symbol'){if(!symbolIds.has(value))symbolIds.set(value,++nextId);return 'symbol:'+symbolIds.get(value)}
if(type==='number'&&Number.isNaN(value))throw Error('NaN key requires separate render-epoch semantics');
return type+':'+String(value)}"""
SOURCE='''<template><main><button class="next" @click="advance">next</button><button class="same" @click="same">same</button><button class="bounce" @click="bounce">bounce</button><child-card :key="keyValue" :label="label"/></main></template><script>window.__created=0;'''+KEYS+'''const Child={props:['label'],data(){return {serial:++window.__created,draft:this.label}},template:`<article><b class="serial">{{serial}}</b><span class="label">{{label}}</span><em class="draft">{{draft}}</em><button class="edit" @click="edit">edit</button></article>`,methods:{edit(){this.draft='edited'}}};module.exports={components:{'child-card':Child},data(){return {keyValue:keys[0],index:0,label:'L0'}},methods:{advance(){this.index++;this.keyValue=keys[this.index%keys.length];this.label='L'+this.index},same(){this.label+='!'},bounce(){this.keyValue='temporary';this.keyValue=keys[this.index%keys.length]}}}</script>'''
TARGET='''<template><main><button class="next" on-click="advance">next</button><button class="same" on-click="same">same</button><button class="bounce" on-click="bounce">bounce</button><child-card s-for="slot in keyedSlot trackby slot.key" label="{{label}}"/></main></template><script>const san=require('san');window.__created=0;'''+KEYS+CODEC+'''const Child=san.defineComponent({dataTypes:{label:san.DataTypes.any},initData(){return {serial:++window.__created,draft:''}},inited(){this.data.set('draft',this.data.get('label'))},template:`<article><b class="serial">{{serial}}</b><span class="label">{{label}}</span><em class="draft">{{draft}}</em><button class="edit" on-click="edit">edit</button></article>`,edit(){this.data.set('draft','edited')}});module.exports=san.defineComponent({components:{'child-card':Child},initData(){return {keyValue:keys[0],index:0,label:'L0'}},computed:{keyedSlot(){return [{key:keyToken(this.data.get('keyValue'))}]}},advance(){const index=this.data.get('index')+1;this.data.set('index',index);this.data.set('keyValue',keys[index%keys.length]);this.data.set('label','L'+index)},same(){this.data.set('label',this.data.get('label')+'!')},bounce(){this.data.set('keyValue','temporary');this.data.set('keyValue',keys[this.data.get('index')%keys.length])}})</script>'''


class SingleKeyedChildProbeTests(unittest.TestCase):
    def render(self,code,actions):
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,code,{},actions)

    def assert_same(self,raw):
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),len(raw['san']['snapshots']))
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_typed_primitive_object_symbol_and_nullish_keys_preserve_source_local_lifetime(self):
        actions=[{'name':'edit-local-state','type':'click','selector':'.edit'}]
        actions.extend({'name':'key-step-'+str(i),'type':'click','selector':'.next'} for i in range(1,10))
        self.assert_same(self.render(TARGET,actions))

    def test_same_key_prop_updates_and_same_turn_bounce_do_not_reset_child(self):
        raw=self.render(TARGET,[{'name':'edit-local-state','type':'click','selector':'.edit'},
            {'name':'same-key-new-prop','type':'click','selector':'.same'},
            {'name':'bounce-back-before-render','type':'click','selector':'.bounce'}])
        self.assert_same(raw)
        self.assertIn('#text:edited',str(raw['san']['snapshots'][-1]['dom']))

    def test_plain_key_prop_is_a_real_negative_not_an_identity_implementation(self):
        code=TARGET.replace('s-for="slot in keyedSlot trackby slot.key"','key="{{keyValue}}"')
        raw=self.render(code,[{'name':'edit-local-state','type':'click','selector':'.edit'},
            {'name':'different-typed-key','type':'click','selector':'.next'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        a,b=raw['vue']['snapshots'][-1],raw['san']['snapshots'][-1]
        self.assertGreater(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
