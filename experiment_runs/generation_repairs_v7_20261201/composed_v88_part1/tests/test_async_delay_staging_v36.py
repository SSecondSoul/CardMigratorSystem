"""Full delayed caller matching: delay, continuation, return and rejection."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v36_async_delay_stage.cjs'
SOURCE='''<template><main><button @click="load">load</button><p>{{value}}|{{state}}</p></main></template><script>module.exports={data(){return {value:0,state:'idle'}},methods:{async load(){try{this.value=await this.fetch();this.state='done'}catch(error){this.state=error.message}},async fetch(){if(this.value===9)return 9;await new Promise(resolve=>setTimeout(resolve,0));this.value=this.value+1;return 7}}}</script>'''
TARGET='''<template><main><button on-click="load">load</button><p>{{value}}|{{state}}</p></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {value:0,state:'idle'}},async load(){try{this.data.set('value',await this.fetch());this.data.set('state','done')}catch(error){this.data.set('state',error.message)}},fetch(){if(this.data.get('value')===9)return 9;return new Promise(resolve=>{setTimeout(()=>{this.data.set('value',this.data.get('value')+1);return 7;resolve()},0)})}})</script>'''


def propose(source,code,repair=True):
    p=subprocess.run(['node',str(STAGE)],input=json.dumps(dict(vue=source,code=code,repair=repair)),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class AsyncDelayStageTests(unittest.TestCase):
    def test_source_wait_and_result_return_are_restored_without_copying_other_methods(self):
        before=propose(SOURCE,TARGET,False)
        self.assertEqual(before['code'],TARGET)
        self.assertIn('source_async_delay_continuation_not_landed',{e['code'] for e in before['findings']})
        after=propose(SOURCE,TARGET)
        self.assertIn('source_matched_async_delay_continuation_v36',after['changes'])
        self.assertIn('async fetch()',after['code'])
        self.assertIn('return 7;',after['code'])
        self.assertEqual(propose(SOURCE,after['code'])['code'],after['code'])

    def test_rejection_and_success_are_visible_after_native_click(self):
        settings=load_settings(project_root=PROJECT,environ={})
        for source,target in ((SOURCE,TARGET),
            (SOURCE.replace('this.value=this.value+1;return 7',"throw new Error('failed')"),TARGET.replace("this.data.set('value',this.data.get('value')+1);return 7","throw new Error('failed')"))):
            result=propose(source,target)
            self.assertTrue(result['edits'])
            raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,result['code'],{},[
                {'name':'load-complete','type':'click','selector':'button'}])
            for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
            for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
                self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_wrong_continuation_or_escaped_resolver_is_not_accepted(self):
        for code in (TARGET.replace('return 7;resolve()', 'return 8;resolve()'),
            TARGET.replace('return 7;resolve()', 'return 7;resolve();resolve()'),
            TARGET.replace('},0)})','},unknownDelay)})')):
            self.assertEqual(propose(SOURCE,code)['edits'],[])

    def test_delay_is_repaired_only_with_complete_source_caller_equality(self):
        source=SOURCE.replace('setTimeout(resolve,0)','setTimeout(resolve,800)')
        result=propose(source,TARGET)
        self.assertIn('setTimeout(resolve, 800)',result['code'])
        self.assertEqual(propose(source,TARGET.replace('return 7;resolve()','return 8;resolve()'))['edits'],[])

    def test_actual_frozen_loaders_are_classified_without_component_name_rules(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v34_composed_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        names={e['method'] for e in result['edits'] if e['rule']=='source_matched_async_delay_continuation_v36'}
        self.assertTrue(names,names)
        self.assertIn('loadChartData',names)


if __name__=='__main__':unittest.main()
