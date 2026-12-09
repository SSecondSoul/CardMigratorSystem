"""A Vue numeric range is not a San numeric iterable, including inline SVG."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v60_literal_numeric_range_stage.mjs'

SOURCE='''<template><main><button class="grow" @click="grow">grow</button><svg :height="height"><g v-for="(line,index) in 5" :key="line"><line :data-index="index" :y1="line*height/5" x1="0" x2="100"/></g></svg></main></template><script>module.exports={data(){return {height:100}},methods:{grow(){this.height=this.height+100}}}</script>'''
TARGET='''<template><main><button class="grow" on-click="grow">grow</button><svg height="{{height}}"><g s-for="line,index in 5 trackby line"><line data-index="{{index}}" y1="{{line*height/5}}" x1="0" x2="100"/></g></svg></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {height:100}},grow(){this.data.set('height',this.data.get('height')+100)}})</script>'''


def propose(source,code):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(api.literalRangePlan(p.source,p.code,require)));})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,
        'stage':str(STAGE)}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


class LiteralNumericRangeTests(unittest.TestCase):
    PRODUCTION_ADMISSION=False
    def evaluate(self,code):
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,code,{},[
            {'name':'resize-lines','type':'click','selector':'.grow'}])

    def test_source_literal_range_uses_one_based_values_and_zero_based_index(self):
        result=propose(SOURCE,TARGET)
        self.assertEqual(result['production_admission'],self.PRODUCTION_ADMISSION)
        self.assertEqual(len(result['edits']),1,result)
        self.assertIn('line, index in [1,2,3,4,5] trackby line',result['code'])
        raw=self.evaluate(result['code'])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertEqual(len([r for r in raw['san']['snapshots'][0]['styles'] if r['tag']=='line']),5)

    def test_original_numeric_rhs_really_drops_the_svg_grid(self):
        raw=self.evaluate(TARGET)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)
        self.assertEqual(len([r for r in raw['san']['snapshots'][0]['styles'] if r['tag']=='line']),0)

    def test_source_key_is_not_rendered_as_a_standalone_trackby_attribute(self):
        code=TARGET.replace('s-for="line,index in 5 trackby line"','s-for="line,index in 5" trackby="line"')
        result=propose(SOURCE,code)
        self.assertNotIn('trackby="line"',result['code'])
        self.assertIn('trackby line"',result['code'])
        raw=self.evaluate(result['code'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_explicit_source_business_attribute_is_not_removed(self):
        source=SOURCE.replace(':key="line"',':key="line" trackby="line"')
        code=TARGET.replace('s-for="line,index in 5 trackby line"','s-for="line,index in 5" trackby="line"')
        result=propose(source,code)
        self.assertIn('trackby="line"',result['code'])

    def test_different_owner_scope_alias_and_nonliteral_source_are_not_guessed(self):
        for source,code in [(SOURCE.replace('in 5','in rows'),TARGET),
                            (SOURCE,TARGET.replace('line,index','row,index')),
                            (SOURCE.replace('<svg ', '<svg v-if="flag" '),TARGET),
                            (SOURCE.replace('in 5','in 1001'),TARGET),
                            (SOURCE,TARGET.replace('in 5','in getRows()'))]:
            with self.subTest(source=source,code=code):self.assertEqual(propose(source,code)['edits'],[])

    def test_two_unparsed_ancestor_scopes_are_not_treated_as_the_same_scope(self):
        source=SOURCE.replace('<svg ', '<svg v-for="(a,b,c) in rows" ')
        code=TARGET.replace('<svg ', '<svg s-for="(x,y,z) in otherRows" ')
        self.assertEqual(propose(source,code)['edits'],[])

    def test_actual_frozen_registered_chart_is_repaired_and_reentry_is_stable(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v54_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertTrue(any(r['count']==5 and r['owner']=='parent.components.trend-chart' for r in result['proofs']),result)
        self.assertTrue(result['edits'],result)
        self.assertTrue(all(e['replacement'].startswith('`') for e in result['edits']))
        checked=propose(source,result['code'])
        self.assertEqual(checked['edits'],[],checked)
        self.assertEqual(checked['code'],result['code'])
        self.assertTrue(all(r['landed'] for r in checked['proofs']))


if __name__=='__main__':unittest.main()
