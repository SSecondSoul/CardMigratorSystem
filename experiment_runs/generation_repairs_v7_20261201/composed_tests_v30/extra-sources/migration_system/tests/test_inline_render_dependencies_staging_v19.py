"""Source-owned readonly render graphs inside actually registered inline children."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/inline_render_dependencies_v19.cjs'
SOURCE='''<template><main><button @click="replace">change</button><plot-card :data="points"/></main></template><script>
const Plot={props:{data:Array},computed:{maxValue(){return Math.max(...this.data.map(p=>p.value),100)},minValue(){return 0}},
methods:{getX(index){if(this.data.length<=1)return 400;return index/(this.data.length-1)*800},
getY(value){const range=this.maxValue-this.minValue;if(range===0)return 150;return 300-(value-this.minValue)/range*280}},
template:`<svg width="800" height="300"><circle v-for="(point,idx) in data" :key="idx" :cx="getX(idx)" :cy="getY(point.value)" r="4"/></svg>`};
module.exports={components:{'plot-card':Plot},data(){return {points:[{value:20},{value:40}]}},methods:{replace(){this.points=[{value:15},{value:200},{value:80}]}}}</script>'''
TARGET='''<template><main><button on-click="replace">change</button><plot-card data="{{points}}"/></main></template><script>
const san=require('san');const Plot=san.defineComponent({dataTypes:{data:san.DataTypes.array},initData(){return {data:[]}},
computed:{maxValue(){return Math.max(...this.data.get('data').map(p=>p.value),100)},minValue(){return 0}},
getX(index){const data=this.data.get('data');if(data.length<=1)return 400;return index/(data.length-1)*800},
getY(value){const maxValue=this.data.get('maxValue'),minValue=this.data.get('minValue');const range=maxValue-minValue;if(range===0)return 150;return 300-(value-minValue)/range*280},
template:`<svg width="800" height="300"><circle s-for="point,idx in data trackby idx" cx="{= getX(idx) =}" cy="{= getY(point.value) =}" r="4"/></svg>`});
module.exports=san.defineComponent({components:{'plot-card':Plot},initData(){return {points:[{value:20},{value:40}]}},replace(){this.data.set('points',[{value:15},{value:200},{value:80}])}})</script>'''


def propose(source,code,repair=True):
    program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8')),api=require(p.stage)(require);
process.stdout.write(JSON.stringify(api.run({vue:p.source,code:p.code,repair:p.repair})));'''
    result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
        input=json.dumps(dict(stage=str(STAGE),source=source,code=code,repair=repair)),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(result.stdout)


class InlineRenderDependencyStagingTests(unittest.TestCase):
    def test_closed_registered_child_graph_passes_all_transitive_dependencies(self):
        result=propose(SOURCE,TARGET)
        self.assertNotIn('error',result)
        self.assertTrue(result['changes'],result)
        self.assertIn('__sourceDependency_getX(idx,data)',result['code'])
        self.assertIn('__sourceDependency_getY(point.value,maxValue,minValue)',result['code'])
        self.assertNotIn('cx="{=',result['code'])
        self.assertNotIn('cy="{=',result['code'])
        self.assertIn(TARGET.split('getX(index)')[1].split('template:')[0],result['code'])
        second=propose(SOURCE,result['code'])
        self.assertEqual(second['changes'],[])
        self.assertEqual(second['findings'],[])
        self.assertTrue(all(p['explicit'] for p in second['proofs']))
        self.assertTrue(all(p['component_path']=='@parent.plot-card' for p in second['proofs']))

    def test_browser_points_move_together_after_prop_array_size_and_scale_change(self):
        result=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},[
            {'name':'resize_and_scale','type':'click','selector':'button'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        self.assertNotEqual(raw['san']['snapshots'][0]['dom'],raw['san']['snapshots'][1]['dom'])

    def test_unknown_graph_wrong_owner_and_effects_remain_unmodified(self):
        for source,target in [
            (SOURCE,TARGET.replace('index/(data.length-1)*800','index/(data.length-1)*801')),
            (SOURCE,TARGET.replace("'plot-card':Plot","'other-card':Plot")),
            (SOURCE.replace('return index/(this.data.length-1)*800','return external(index)'),TARGET),
            (SOURCE.replace('getX(index){','getX(index){this.data.push({value:1});'),TARGET)]:
            result=propose(source,target)
            self.assertIn('cx="{= getX(idx) =}"',result['code'])

    def test_private_graph_drift_is_detected_without_overwriting_unknown_code(self):
        first=propose(SOURCE,TARGET)
        bad=first['code'].replace('*800;', '*801;')
        self.assertNotEqual(bad,first['code'])
        result=propose(SOURCE,bad)
        self.assertTrue(result['findings'])
        self.assertEqual(result['code'],bad)

    def test_native_boundary_shadowing_or_replacement_is_not_certified(self):
        for target in [TARGET.replace("const san=require('san');", "const san=require('san');san.defineComponent=outside;"),
            TARGET.replace('dataTypes:{data:', 'data:{get(){return []}},dataTypes:{data:'),
            TARGET.replace("const san=require('san');", "const san=require('san');delete san.defineComponent;")]:
            result=propose(SOURCE,target)
            self.assertEqual(result['code'],target)
            self.assertEqual(result['proofs'],[])

    def test_frozen_actual_registered_chart_coordinate_graphs_are_repaired(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v16_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf-8')
        result=propose(source,target)
        self.assertTrue(result['changes'],result['reviews'])
        self.assertNotIn('cx="{= getX(idx) =}"',result['code'])
        self.assertNotIn('cy="{= getY(point.value) =}"',result['code'])
        second=propose(source,result['code'])
        self.assertEqual(second['changes'],[])
        proof=[p for p in second['proofs'] if p.get('component_path')=='@parent.trend-chart']
        self.assertTrue(proof)
        self.assertTrue(all(p['explicit'] for p in proof))


if __name__=='__main__':unittest.main()
