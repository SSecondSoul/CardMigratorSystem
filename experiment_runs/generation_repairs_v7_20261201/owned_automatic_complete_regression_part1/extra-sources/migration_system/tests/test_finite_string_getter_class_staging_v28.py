"""Class getter proof retains ordered fallthrough, including NaN behavior."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v28_class_getter_stage.mjs'
SOURCE='''<template><main><button id="positive" @click="positive">+</button><button id="negative" @click="negative">-</button><button id="zero" @click="zero">0</button><button id="nan" @click="nan">NaN</button><gauge :delta="delta"/></main></template><script>
const Gauge={props:['delta'],computed:{tone(){if(this.delta>0)return 'positive';if(this.delta<0)return 'negative';return 'neutral'}},template:`<div class="change" :class="tone">{{delta}}</div>`};
module.exports={components:{gauge:Gauge},data(){return {delta:0}},methods:{positive(){this.delta=2},negative(){this.delta=-3},zero(){this.delta=0},nan(){this.delta=NaN}}}</script>'''
TARGET='''<template><main><button id="positive" on-click="positive">+</button><button id="negative" on-click="negative">-</button><button id="zero" on-click="zero">0</button><button id="nan" on-click="nan">NaN</button><gauge delta="{{delta}}"/></main></template><script>
const san=require('san');const Gauge=san.defineComponent({dataTypes:{delta:san.DataTypes.any},computed:{tone(){return this.data.get('delta')>0?'positive':this.data.get('delta')<0?'negative':'neutral'}},template:`<div class="change" s-class="positive: delta > 0, negative: delta < 0, neutral: delta === 0">{{delta}}</div>`});
module.exports=san.defineComponent({components:{gauge:Gauge},initData(){return {delta:0}},positive(){this.data.set('delta',2)},negative(){this.data.set('delta',-3)},zero(){this.data.set('delta',0)},nan(){this.data.set('delta',NaN)}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.sourceFiniteGetterClassEdits(p.source,p.code,require);let code=p.code;
for(const e of [...edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,edits}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(result.stdout)


class FiniteGetterClassStageTests(unittest.TestCase):
    def test_source_getter_is_reused_without_modifying_either_getter(self):
        result=propose(SOURCE,TARGET)
        self.assertEqual(len(result['edits']),2)
        self.assertIn('class="change {{tone}}"',result['code'])
        self.assertNotIn('s-class=',result['code'])
        # Both edits must be inside the exact template literal, not its getter.
        before=TARGET.split('template:`',1)[0]
        self.assertEqual(result['code'].split('template:`',1)[0],before)
        self.assertEqual(propose(SOURCE,result['code'])['edits'],[])

    def test_component_getter_and_prop_names_are_not_special_cases(self):
        source,target=SOURCE,TARGET
        for a,b in [('Gauge','Indicator'),('gauge','indicator'),('delta','difference'),('tone','appearance')]:
            source,target=source.replace(a,b),target.replace(a,b)
        self.assertEqual(len(propose(source,target)['edits']),2)

    def test_getter_effects_unknown_reads_or_different_decisions_are_refused(self):
        controls=[
            (SOURCE.replace("if(this.delta>0)","audit();if(this.delta>0)"),TARGET),
            (SOURCE,TARGET.replace("return this.data.get('delta')>0", "audit();return this.data.get('delta')>0")),
            (SOURCE,TARGET.replace("get('delta')>0","get('delta')>=0")),
            (SOURCE,TARGET.replace("?'negative':'neutral'","?'negative':'unknown'")),
            (SOURCE.replace('this.delta>0','delta>0'),TARGET),
            (SOURCE,TARGET.replace("get('delta')>0","get('other')>0")),
            (SOURCE,TARGET.replace('positive: delta > 0','extra: delta > 0')),
            (SOURCE,TARGET.replace('neutral: delta === 0','neutral: outside()')),
            (SOURCE.replace('return \'neutral\'','return outside()'),TARGET),
            (SOURCE.replace('module.exports=',"Gauge.computed.tone=()=> 'unknown';module.exports="),TARGET),
            (SOURCE,TARGET.replace('module.exports=', 'outside(san);module.exports=')),
        ]
        for s,c in controls:
            with self.subTest(source=s,target=c):self.assertEqual(propose(s,c)['edits'],[])

    def test_unknown_owner_scope_namespace_or_static_class_stays_untouched(self):
        for source,target in [(SOURCE,TARGET.replace('class="change"','class="different"')),
                              (SOURCE.replace('class="change"','v-if="delta" class="change"'),TARGET),
                              (SOURCE,TARGET.replace('class="change"','s-if="delta" class="change"')),
                              (SOURCE,TARGET.replace("const san=require('san')","const san=outside")),
                              (SOURCE,TARGET.replace('dataTypes:{','watch(){},dataTypes:{'))]:
            with self.subTest(source=source,target=target):self.assertEqual(propose(source,target)['edits'],[])

    def test_unrelated_parent_watch_override_does_not_supply_or_remove_child_proof(self):
        code=TARGET.replace('components:{gauge:Gauge},initData()', 'components:{gauge:Gauge},watch(){},initData()')
        result=propose(SOURCE,code)
        self.assertEqual(len(result['edits']),2)
        self.assertIn('watch(){}',result['code'])

    def test_browser_positive_negative_zero_and_nan_match_raw_dom(self):
        code=propose(SOURCE,TARGET)['code']
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,code,{},[
            {'name':name,'type':'click','selector':'#'+name} for name in ('positive','negative','zero','nan')])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),5)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('neutral',str(raw['san']['snapshots'][-1]['dom']))

    def test_frozen_real_statcard_lost_dynamic_class_is_repaired(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        code=(root/'frontend_v24_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf-8')
        result=propose(source,code)
        self.assertEqual(len(result['edits']),2)
        self.assertIn('class="stat-change {{changeClass}}"',result['code'])
        self.assertEqual(propose(source,result['code'])['edits'],[])


if __name__=='__main__':unittest.main()
