"""Capability evidence only: public refs + Data.fire, never an acceptance waiver.

A production repair still needs complete source alias/consumer, key/lifetime,
deep-watch and exception-policy proofs. These fixtures have no deep watchers.
"""
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><button class="select" @click="select">select</button><button class="comment" @click="comment">comment</button><strong>{{identity}}</strong><row-card v-for="row in rows" :key="row.id" :record="row" @toggle="toggle"/><detail-card v-if="selected" :record="selected"/></main></template><script>
const Row={props:['record'],emits:['toggle'],template:`<button class="toggle" @click="$emit('toggle',record)">{{record.completed}}|{{record.notes.length}}</button>`};
const Detail={props:['record'],template:`<p class="detail">{{record.completed}}|{{record.notes.length}}</p>`};
module.exports={components:{'row-card':Row,'detail-card':Detail},data(){return {rows:[{id:1,completed:false,notes:[]}],selected:null,identity:true}},methods:{
select(){this.selected=this.rows[0]},toggle(record){this.identity=record===this.rows[0]&&record===this.selected;record.completed=!record.completed},
comment(){const row=this.rows[0],notes=row.notes;row.notes.push('one');this.identity=row===this.selected&&row===this.rows[0]&&notes===row.notes}}}</script>'''
TARGET='''<template><main><button class="select" on-click="select">select</button><button class="comment" on-click="comment">comment</button><strong>{{identity}}</strong><row-card s-for="row,i in rows trackby row.id" s-ref="__private-row-{{i}}" record="{{row}}" on-toggle="toggle"/><detail-card s-if="selected" s-ref="__private-detail" record="{{selected}}"/></main></template><script>
const san=require('san');const Row=san.defineComponent({dataTypes:{record:san.DataTypes.any},template:`<button class="toggle" on-click="fire('toggle',record)">{{record.completed}}|{{record.notes.length}}</button>`});
const Detail=san.defineComponent({dataTypes:{record:san.DataTypes.any},template:`<p class="detail">{{record.completed}}|{{record.notes.length}}</p>`});
module.exports=san.defineComponent({components:{'row-card':Row,'detail-card':Detail},initData(){return {rows:[{id:1,completed:false,notes:[]}],selected:null,identity:true}},
__notify(record,parts){const fire=(data,path)=>{let value=record;for(const key of parts)value=value[key];data.fire({type:1,expr:{type:4,paths:path.map(value=>({type:typeof value==='number'?2:1,value}))},value,option:{force:true}})};
const rows=this.data.get('rows');for(let i=0;i<rows.length;i++)if(rows[i]===record){fire(this.data,['rows',i,...parts]);
const child=this.ref('__private-row-'+i);if(child&&child.data.get('record')===record)fire(child.data,['record',...parts]);}
if(this.data.get('selected')===record){fire(this.data,['selected',...parts]);const detail=this.ref('__private-detail');if(detail&&detail.data.get('record')===record)fire(detail.data,['record',...parts]);}},
select(){this.data.set('selected',this.data.get('rows')[0])},
toggle(record){this.data.set('identity',record===this.data.get('rows')[0]&&record===this.data.get('selected'));record.completed=!record.completed;this.__notify(record,['completed'])},
comment(){const row=this.data.get('rows')[0],notes=row.notes;row.notes.push('one');this.__notify(row,['notes']);this.data.set('identity',row===this.data.get('selected')&&row===this.data.get('rows')[0]&&notes===row.notes)}})</script>'''


class PublicRefRecordNotificationProbe(unittest.TestCase):
    def evaluate(self,code):
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,code,{},[
            {'name':'select-record','type':'click','selector':'.select'},
            {'name':'child-emits-original-record','type':'click','selector':'.toggle'},
            {'name':'append-comment','type':'click','selector':'.comment'},
            {'name':'toggle-back','type':'click','selector':'.toggle'}])

    def test_public_component_refs_notify_all_known_child_consumers_without_cloning(self):
        raw=self.evaluate(TARGET)
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),5)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('#text:true',str(raw['san']['snapshots'][-1]['dom']))

    def test_parent_only_notification_is_a_real_counterexample_not_a_pass(self):
        code=TARGET.replace("if(child&&child.data.get('record')===record)fire(child.data,['record',...parts]);",'')
        code=code.replace("if(detail&&detail.data.get('record')===record)fire(detail.data,['record',...parts]);",'')
        raw=self.evaluate(code)
        self.assertEqual(raw['san']['errors'],[])
        a,b=raw['vue']['snapshots'][2],raw['san']['snapshots'][2]
        self.assertGreater(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_deep_force_set_clones_the_child_record_and_breaks_the_next_event_identity(self):
        code=TARGET.replace("data.fire({type:1,expr:{type:4,paths:path.map(value=>({type:typeof value==='number'?2:1,value}))},value,option:{force:true}})",
                            "data.set({type:4,paths:path.map(value=>({type:typeof value==='number'?2:1,value}))},value,{force:true})")
        raw=self.evaluate(code)
        self.assertEqual(raw['san']['errors'],[])
        a,b=raw['vue']['snapshots'][-1],raw['san']['snapshots'][-1]
        self.assertGreater(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
