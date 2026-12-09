"""Paired native clocks advance; seeds do not erase real output differences."""
import json
import subprocess
import unittest
from hashlib import sha256
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v69_paired_runtime_inputs_stage.mjs'


def evaluate(source,code,actions=None):
    settings=load_settings(project_root=PROJECT,environ={});browser=profile(settings)['browser']
    request={'repository':str(settings.repository_root),'project':str(PROJECT),'source':source,'code':code,
        'props':{},'actions':actions or [],'browser':browser,'executable':browser_executable(browser),'action':'evaluate',
        'paired_runtime_inputs':{'seed':123456789,'epoch_seconds':1700000000}}
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(request).encode(),capture_output=True,timeout=75,
        cwd=PROJECT,env=_environment())
    result=json.loads(proc.stdout)
    if result.get('status')!='completed':raise AssertionError(result)
    return result


SOURCE='''<template><main><button @click="draw">draw</button><p>{{value}}|{{steps}}|{{elapsedPositive}}</p></main></template><script>module.exports={data(){return {value:Math.random(),steps:0,started:Date.now(),elapsedPositive:false}},mounted(){this.timer=setInterval(()=>{this.steps++;this.elapsedPositive=Date.now()-this.started>=100},100)},beforeUnmount(){clearInterval(this.timer)},methods:{draw(){this.value=Math.random()}}}</script>'''
TARGET='''<template><main><button on-click="draw">draw</button><p>{{value}}|{{steps}}|{{elapsedPositive}}</p></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {value:Math.random(),steps:0,started:Date.now(),elapsedPositive:false}},attached(){this.timer=setInterval(()=>{this.data.set('steps',this.data.get('steps')+1);this.data.set('elapsedPositive',Date.now()-this.data.get('started')>=100)},100)},disposed(){clearInterval(this.timer)},draw(){this.data.set('value',Math.random())}})</script>'''


class PairedRuntimeInputsTests(unittest.TestCase):
    def assert_matching(self,raw):
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_native_date_timers_and_seeded_random_are_paired_without_source_rewrite(self):
        raw=evaluate(SOURCE,TARGET)
        self.assert_matching(raw)
        left,right=raw['vue']['runtime_inputs'],raw['san']['runtime_inputs']
        self.assertEqual(left['clock_start_ms'],1700000000000)
        self.assertEqual(left,right)
        self.assertGreater(left['clock_end_ms']-left['clock_start_ms'],0)
        self.assertIn('true',str(raw['vue']['snapshots'][0]['dom']))
        self.assertEqual(raw['comparison_runtime_inputs']['source_sha256'],sha256(SOURCE.encode()).hexdigest())
        self.assertEqual(raw['comparison_runtime_inputs']['target_sha256'],sha256(TARGET.encode()).hexdigest())
        self.assertFalse(raw['comparison_runtime_inputs']['production_admission'])

    def test_click_uses_the_same_next_random_value_and_clock_keeps_advancing(self):
        raw=evaluate(SOURCE,TARGET,[{'name':'next-value','type':'click','selector':'button'}])
        self.assert_matching(raw)
        self.assertEqual(len(raw['vue']['snapshots']),2)
        self.assertNotEqual(raw['vue']['snapshots'][0]['dom'],raw['vue']['snapshots'][1]['dom'])

    def test_wrong_counter_increment_remains_a_real_difference(self):
        bad=TARGET.replace("this.data.get('steps')+1","this.data.get('steps')+2")
        raw=evaluate(SOURCE,bad)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)

    def test_extra_random_consumption_is_detected_instead_of_normalized_away(self):
        bad=TARGET.replace('value:Math.random()','value:(Math.random(),Math.random())')
        raw=evaluate(SOURCE,bad)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
