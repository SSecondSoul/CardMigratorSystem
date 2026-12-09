"""Keyed registered-component loop placement preserves one wrapper and child identity."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/component_loop_placement_v22.mjs'
SOURCE='''<template><main><button class="swap" @click="swap">swap</button><div class="grid"><row-card v-for="row in rows" :key="row.id" :item="row"/></div></main></template><script>
const Row={props:{item:Object},data(){return {count:0}},methods:{add(){this.count++}},template:`<button class="row" @click="add">{{item.id}}:{{count}}</button>`};
module.exports={components:{'row-card':Row},data(){return {rows:[{id:1},{id:2}]}},methods:{swap(){this.rows.reverse()}}}</script>'''
TARGET='''<template><main><button class="swap" on-click="swap">swap</button><div class="grid" s-for="row in rows trackby row.id"><row-card key="{=row.id=}" item="{{row}}"/></div></main></template><script>
const san=require('san');const Row=san.defineComponent({dataTypes:{item:san.DataTypes.object},initData(){return {count:0}},add(){this.data.set('count',this.data.get('count')+1)},template:`<button class="row" on-click="add">{{item.id}}:{{count}}</button>`});
module.exports=san.defineComponent({components:{'row-card':Row},initData(){return {rows:[{id:1},{id:2}]}},swap(){this.data.set('rows',[...this.data.get('rows')].reverse())}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8')),api=await import(require('url').pathToFileURL(p.stage).href);
const edits=api.componentLoopPlacementEdits(p.source,p.code,require).sort((a,b)=>b.start-a.start);let code=p.code;
if(edits.some((e,i)=>i&&e.end>edits[i-1].start))throw Error('overlap');
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,changes:edits.map(e=>e.rule),production_admission:false}));'''
    result=subprocess.run(['node','--input-type=commonjs','-e','(async()=>{'+program+'})().catch(e=>{console.error(e);process.exitCode=1})'],
        cwd=PROJECT/'engine',input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(result.stdout)


class ComponentLoopPlacementStagingTests(unittest.TestCase):
    def test_only_loop_is_relocated_and_source_key_is_carried_by_trackby(self):
        result=propose(SOURCE,TARGET)
        self.assertIn('source_registered_component_loop_child_v22',result['changes'])
        self.assertIn('<row-card s-for="row in rows trackby row.id"',result['code'])
        self.assertNotIn('key="{=',result['code'])
        self.assertEqual(result['code'].split('<script>')[1],TARGET.split('<script>')[1])
        self.assertEqual(propose(SOURCE,result['code'])['changes'],[])

    def test_browser_reorder_preserves_child_state_and_single_wrapper(self):
        result=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},[
            {'name':'increment_first','type':'click','selector':'.row'},
            {'name':'reorder','type':'click','selector':'.swap'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        last=str(raw['san']['snapshots'][-1]['dom'])
        self.assertIn('#text:1:1',last)
        self.assertIn('#text:2:0',last)

    def test_unknown_keys_owners_wrapper_effects_mixed_children_and_conditions_are_unchanged(self):
        for source,target in [
            (SOURCE,TARGET.replace('trackby row.id','trackby row.other')),
            (SOURCE,TARGET.replace('{=row.id=}','{=row.other=}')),
            (SOURCE,TARGET.replace("'row-card':Row","'other-card':Row")),
            (SOURCE,TARGET.replace('class="grid" s-for','class="grid" on-click="audit" s-for')),
            (SOURCE.replace('<div class="grid">','<div class="grid" @click="audit">'),TARGET),
            (SOURCE,TARGET.replace('</row-card>','<i>extra</i></row-card>').replace('item="{{row}}"/>','item="{{row}}"><i>extra</i></row-card>')),
            (SOURCE.replace(':key="row.id"',':key="outside(row)"'),TARGET),
            (SOURCE.replace('<div class="grid">','<div class="grid" v-if="ready">'),TARGET)]:
            result=propose(source,target)
            self.assertEqual(result['changes'],[])
            self.assertEqual(result['code'],target)

    def test_frozen_generated_stats_loop_moves_from_grid_to_registered_card(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v18_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf-8')
        result=propose(source,target)
        self.assertTrue(result['changes'])
        self.assertIn('<stat-card s-for="stat in statistics trackby stat.id"',result['code'])
        self.assertNotIn('key="{= stat.id =}"',result['code'])
        self.assertEqual(propose(source,result['code'])['changes'],[])


if __name__=='__main__':unittest.main()
