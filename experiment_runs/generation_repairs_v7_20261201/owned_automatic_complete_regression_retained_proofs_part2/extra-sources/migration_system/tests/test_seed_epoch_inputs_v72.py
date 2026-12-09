"""Control epoch/seed, not timer progression, trusted clicks or raw differences."""
import json
import subprocess
import unittest
from hashlib import sha256
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v72_seed_epoch_inputs_stage.mjs'
SOURCE='''<template><main><button @click="draw($event)">draw</button><p>{{value}}|{{state}}|{{elapsedPositive}}|{{trusted}}</p></main></template><script>module.exports={data(){return {value:Math.random(),state:'waiting',started:Date.now(),elapsedPositive:false,trusted:false}},mounted(){setTimeout(()=>{this.state='ready';this.elapsedPositive=Date.now()-this.started>=50},100)},methods:{draw(event){this.value=Math.random();this.trusted=event.isTrusted}}}</script>'''
TARGET='''<template><main><button on-click="draw($event)">draw</button><p>{{value}}|{{state}}|{{elapsedPositive}}|{{trusted}}</p></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {value:Math.random(),state:'waiting',started:Date.now(),elapsedPositive:false,trusted:false}},attached(){setTimeout(()=>{this.data.set('state','ready');this.data.set('elapsedPositive',Date.now()-this.data.get('started')>=50)},100)},draw(event){this.data.set('value',Math.random());this.data.set('trusted',event.isTrusted)}})</script>'''


def evaluate(source,code,actions=None):
    settings=load_settings(project_root=PROJECT,environ={});browser=profile(settings)['browser']
    request={'repository':str(settings.repository_root),'project':str(PROJECT),'source':source,'code':code,
        'props':{},'actions':actions or [],'browser':browser,'executable':browser_executable(browser),'action':'evaluate',
        'paired_runtime_inputs':{'seed':123456789,'epoch_seconds':1700000000}}
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(request).encode(),capture_output=True,timeout=90,cwd=PROJECT,env=_environment())
    result=json.loads(proc.stdout)
    if result.get('status')!='completed':raise AssertionError(result)
    return result


class SeedEpochInputsTests(unittest.TestCase):
    def test_clock_advances_and_source_bytes_are_not_changed(self):
        raw=evaluate(SOURCE,TARGET)
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            clock=raw[side]['runtime_inputs']
            self.assertGreater(clock['clock_end_ms']-clock['clock_start_ms'],100)
            self.assertFalse(clock['clock_frozen'])
            self.assertTrue(clock['native_timers_and_message_channel_unchanged'])
        self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)
        self.assertIn('ready|true',str(raw['san']['snapshots'][0]['dom']))
        self.assertEqual(raw['comparison_runtime_inputs']['source_sha256'],sha256(SOURCE.encode()).hexdigest())
        self.assertEqual(raw['comparison_runtime_inputs']['target_sha256'],sha256(TARGET.encode()).hexdigest())
        self.assertFalse(raw['comparison_runtime_inputs']['production_admission'])

    def test_real_puppeteer_click_remains_trusted_and_uses_the_same_rng_stream(self):
        raw=evaluate(SOURCE,TARGET,[{'name':'draw','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('|true|true',str(raw['san']['snapshots'][-1]['dom']))

    def test_extra_rng_call_and_missed_timer_state_update_are_not_hidden(self):
        for bad in (TARGET.replace('value:Math.random()','value:(Math.random(),Math.random())'),
                    TARGET.replace("this.data.set('state','ready')","this.data.set('state','wrong')")):
            with self.subTest(bad=bad):
                raw=evaluate(SOURCE,bad)
                self.assertGreater(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)

    def test_busy_wait_clock_is_not_frozen_by_the_input_policy(self):
        source=SOURCE.replace("this.state='ready';","const began=Date.now();while(Date.now()-began<5){};this.state='ready';")
        target=TARGET.replace("this.data.set('state','ready');","const began=Date.now();while(Date.now()-began<5){};this.data.set('state','ready');")
        raw=evaluate(source,target)
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
