"""Native SVG events preserve source loop-value assignments and literal resets."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/source_dom_scoped_values_v18.cjs'
SOURCE='''<template><main><svg width="100" height="80"><circle v-for="(dot,index) in dots" :key="dot.id" :cx="20+index*30" cy="20" r="8" @mouseenter="hovered=index" @mouseleave="hovered=null"/><text x="10" y="65">{{hovered}}</text></svg><button @click="noop">outside</button></main></template><script>
module.exports={data(){return {dots:[{id:1},{id:2}],hovered:null}},methods:{noop(){}}}</script>'''
TARGET='''<template><main><svg width="100" height="80"><circle s-for="dot,index in dots trackby dot.id" cx="{{20+index*30}}" cy="20" r="8" on-mouseenter="hovered=index" on-mouseleave="hovered=null"/><text x="10" y="65">{{hovered}}</text></svg><button on-click="noop">outside</button></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {dots:[{id:1},{id:2}],hovered:null}},noop(){}})</script>'''


def propose(source,code,ssm=None):
    program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8')),api=require(p.stage)(require);
const result=api.run({vue:p.source,code:p.code,ssm:p.ssm,repair:true});
process.stdout.write(JSON.stringify({...result,production_admission:false}));'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
        input=json.dumps(dict(stage=str(STAGE),source=source,code=code,ssm=ssm or {})),text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(r.stdout)


class ScopedNativeValueStagingTests(unittest.TestCase):
    def test_scoped_loop_value_and_null_reset_become_callable_svg_handlers(self):
        r=propose(SOURCE,TARGET)
        self.assertNotIn('error',r)
        self.assertNotIn('on-mouseenter="hovered=index"',r['code'])
        self.assertNotIn('on-mouseleave="hovered=null"',r['code'])
        self.assertIn('this.data.set("hovered",__sourceValue)',r['code'])
        self.assertEqual(propose(SOURCE,r['code'])['changes'],[])

    def test_browser_pointer_entry_and_exit_update_source_state(self):
        r=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'enter_second','type':'click','selector':'circle:nth-of-type(2)'},
            {'name':'leave','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        self.assertIn('#text:1',str(raw['san']['snapshots'][1]['dom']))
        self.assertNotIn('#text:1',str(raw['san']['snapshots'][2]['dom']))

    def test_wrong_scope_unknown_calls_and_effectful_existing_handlers_are_not_replaced(self):
        for source,target in [
            (SOURCE,TARGET.replace('hovered=index','hovered=outside()')),
            (SOURCE.replace('hovered=index','hovered=unknown'),TARGET),
            (SOURCE,TARGET.replace('dot,index in dots','dot,other in dots')),
            (SOURCE,TARGET.replace('hovered=index','hovered=index;audit()'))]:
            r=propose(source,target)
            self.assertIn('on-mouseenter="'+target.split('on-mouseenter="')[1].split('"')[0]+'"',r['code'])

    def test_frozen_svg_handlers_compose_with_missing_literal_state_recovery(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v16_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf-8')
        ssm=json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        from test_inline_initial_state_staging_v17 import propose as literal
        target=literal(source,target)['code']
        r=propose(source,target,ssm)
        self.assertNotIn('on-mouseenter="hoveredIndex = idx"',r['code'])
        self.assertNotIn('on-mouseleave="hoveredIndex = null"',r['code'])
        self.assertTrue(r['changes'])
        self.assertEqual(propose(source,r['code'],ssm)['changes'],[])


if __name__=='__main__':unittest.main()
