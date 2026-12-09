"""Align capture start, not wall-clock functions or business timestamps."""
from copy import deepcopy
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.evaluation import candidate_decision
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><button @click="touch($event)">go</button><p>{{second}}|{{ready}}|{{trusted}}|{{nativeIdentity}}</p></main></template><script>
module.exports={data(){return {second:Math.floor(Date.now()/1000),ready:false,trusted:false,nativeIdentity:new Date().constructor===Date&&Date.prototype.constructor===Date}},mounted(){setTimeout(()=>{this.ready=true},100)},methods:{touch(event){this.trusted=event.isTrusted}}}</script>'''
TARGET='''<template><main><button on-click="touch($event)">go</button><p>{{second}}|{{ready}}|{{trusted}}|{{nativeIdentity}}</p></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {second:Math.floor(Date.now()/1000),ready:false,trusted:false,nativeIdentity:new Date().constructor===Date&&Date.prototype.constructor===Date}},attached(){setTimeout(()=>{this.data.set('ready',true)},100)},touch(event){this.data.set('trusted',event.isTrusted)}})</script>'''


class ConcurrentNativeCaptureTests(unittest.TestCase):
    def evaluate(self,target=TARGET):
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,target,{},[
            {'name':'native-click','type':'click','selector':'button'}])

    def test_shared_start_preserves_native_clock_progress_constructor_identity_and_trusted_actions(self):
        raw=self.evaluate()
        clocks=[raw[side]['runtime_inputs'] for side in ('vue','san')]
        self.assertEqual(clocks[0]['scheduled_native_start_ms'],clocks[1]['scheduled_native_start_ms'])
        for side,clock in zip(('vue','san'),clocks):
            self.assertEqual(raw[side]['errors'],[])
            self.assertTrue(clock['native_date_untouched'])
            self.assertTrue(clock['native_timers_untouched'])
            self.assertEqual(clock['capture_schedule'],'concurrent_ready_barrier_v1')
            self.assertGreaterEqual(clock['native_clock_end_ms']-clock['native_clock_start_ms'],100)
            self.assertIn('|true|true|true',str(raw[side]['snapshots'][-1]['dom']))
        for source,target in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(source['dom'],target['dom'])['raw_metric']['distance'],0)

    def test_wrong_business_time_is_retained_as_raw_difference(self):
        raw=self.evaluate(TARGET.replace('Math.floor(Date.now()/1000)','0'))
        self.assertGreater(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)

    def test_candidate_cannot_change_capture_scheduler_to_gain_acceptance(self):
        before={'dimensions':{'static':'fail'},'diagnostics':[{'code':'old'}],
                'evaluation_input_binding':{'policy':'paired_rng_native_time_v1','mode':'native','seed':None,
                    'source_sha256':'a'*64,'effective_initial_settle_ms':1500,'capture_schedule':'concurrent_ready_barrier_v1'}}
        after=deepcopy(before)
        after['evaluation_input_binding']['capture_schedule']='sequential'
        self.assertEqual(candidate_decision(before,after)['reason'],'evaluation_input_policy_changed')


if __name__=='__main__':
    unittest.main()
