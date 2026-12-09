"""Recover an omitted readonly map, never arbitrary mismatched getter bodies."""
import json
import subprocess
import unittest
from unittest.mock import patch
import test_computed_helper_calls_staging_v16 as old_controls
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v76_readonly_map_omission_stage.cjs'
SOURCE='''<template><main><button @click="grow">grow</button><svg width="100" height="100"><polygon :points="areaPoints"/></svg></main></template><script>module.exports={data(){return {rows:[2,4]}},computed:{areaPoints(){const points=this.rows.map((v,i)=>`${this.getX(i)},${this.getY(v)}`);return `0,100 ${points.join(' ')} 100,100`}},methods:{getX(i){return i*10},getY(v){return 100-v},grow(){this.rows=[5,1,7]}}}</script>'''
TARGET='''<template><main><button on-click="grow">grow</button><svg width="100" height="100"><polygon points="{{areaPoints}}"/></svg></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[2,4]}},computed:{areaPoints(){const points=this.data.get('rows');return `0,100 ${points.join(' ')} 100,100`}},getX(i){return i*10},getY(v){return 100-v},grow(){this.data.set('rows',[5,1,7])}})</script>'''


def propose(source,code,repair=True):
    driver="const p=JSON.parse(require('fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(require(process.argv[1]).run(p.source,p.code,p.repair)))"
    proc=subprocess.run(['node','-e',driver,str(STAGE)],input=json.dumps({'source':source,'code':code,'repair':repair}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=35)
    return json.loads(proc.stdout)


class ReadonlyMapOmissionTests(unittest.TestCase):
    def test_readonly_detection_and_exact_map_repair_are_reentrant(self):
        before=propose(SOURCE,TARGET,False)
        self.assertEqual(before['code'],TARGET)
        self.assertIn('source_existing_readonly_map_projection_not_landed',{p['code'] for p in before['findings']})
        result=propose(SOURCE,TARGET)
        self.assertNotIn('error',result,result.get('error'))
        self.assertTrue(result['edits'],result['reviews'])
        self.assertTrue(all(p['rule']=='source_existing_readonly_map_projection_v76' for p in result['edits']))
        self.assertIn('getX(i){return i*10}',result['code'])
        self.assertIn('getY(v){return 100-v}',result['code'])
        checked=propose(SOURCE,result['code'])
        self.assertEqual(checked['edits'],[])
        self.assertEqual(checked['findings'],[])
        self.assertEqual(checked['code'],result['code'])
        self.assertTrue(any(p['landed'] for p in checked['proofs']))

    def test_svg_coordinates_match_source_before_and_after_data_changes(self):
        result=propose(SOURCE,TARGET);settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},[{'name':'grow','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_mismatched_helper_or_other_body_changes_are_not_source_overwrites(self):
        changed=TARGET.replace('getY(v){return 100-v}','getY(v){return 100+v}')
        result=propose(SOURCE,changed)
        self.assertEqual(result['edits'],[])
        self.assertIn('source_existing_readonly_map_projection_not_landed',{p['code'] for p in result['findings']})
        for code in (TARGET.replace('0,100','0,99'),TARGET.replace("points.join(' ')","points.join(',')")):
            with self.subTest(code=code):self.assertEqual(propose(SOURCE,code)['edits'],[])

    def test_map_without_instance_helpers_is_not_silently_ignored(self):
        source='<template><main>{{doubles}}</main></template><script>module.exports={data(){return {rows:[1,2]}},computed:{doubles(){return this.rows.map(v=>v*2)}},methods:{}}</script>'
        target='<template><main>{{doubles}}</main></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {rows:[1,2]}},computed:{doubles(){return this.data.get("rows")}}})</script>'
        result=propose(source,target)
        self.assertTrue(result['edits'],result['reviews'])
        self.assertEqual(propose(source,result['code'])['findings'],[])

    def test_actual_frozen_chart_area_getter_is_a_generic_map_omission(self):
        base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((base/'before/corpus.json').read_bytes()) if r['sample']['id']=='MonitoringDashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(base/'frontend_v68_remaining_three/MonitoringDashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        geometry=[e for e in result['edits'] if e['source_method']=='areaPoints']
        self.assertEqual(len(geometry),1,result['reviews'])
        self.assertEqual(geometry[0]['rule'],'source_existing_readonly_map_projection_v76')
        self.assertIn('map(',geometry[0]['replacement'])
        self.assertEqual(propose(source,result['code'])['edits'],[])

    def test_native_allocations_outside_the_getter_do_not_admit_getter_side_effects(self):
        source=SOURCE.replace('grow(){',"exportFile(){return new Blob(['x'])},grow(){")
        target=TARGET.replace('grow(){',"exportFile(){return new Blob(['x'])},grow(){")
        self.assertTrue(propose(source,target)['edits'])
        self.assertEqual(propose(source.replace('<script>','<script>const Blob=function(){};'),target)['edits'],[])
        unsafe=source.replace('const points=this.rows.map',"const allocated=new Blob(['x']);const points=this.rows.map")
        self.assertEqual(propose(unsafe,target)['edits'],[])
        # A marked helperless getter must still be checked for drift.
        simple_source='<template><p>{{values}}</p></template><script>module.exports={data(){return {rows:[1,2]}},computed:{values(){return this.rows.map(v=>v*2)}},methods:{}}</script>'
        simple_target='<template><p>{{values}}</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {rows:[1,2]}},computed:{values(){return this.data.get("rows")}}})</script>'
        repaired=propose(simple_source,simple_target)['code']
        drifted=repaired.replace('v * 2','v * 3')
        self.assertNotEqual(repaired,drifted)
        check=propose(simple_source,drifted)
        self.assertEqual(check['edits'],[])
        self.assertIn('source_existing_readonly_computed_repair_drift',{r['code'] for r in check['findings']})

    def test_existing_explicit_dependency_helpers_require_a_complete_body_match(self):
        source=SOURCE.replace('rows:[2,4]','rows:[2,4],scale:10').replace('return i*10','return i*this.scale')
        target=TARGET.replace('rows:[2,4]','rows:[2,4],scale:10').replace('getX(i){return i*10}',
            'getX(i,arbitraryName){return i*arbitraryName}')
        result=propose(source,target)
        self.assertTrue(result['edits'],result['reviews'])
        self.assertIn('getX(i,arbitraryName){return i*arbitraryName}',result['code'])
        self.assertEqual(propose(source,result['code'])['edits'],[])
        for changed in (target.replace('i*arbitraryName','i+arbitraryName'),
                        target.replace('getX(i,arbitraryName)','getX(i,arbitraryName,extra)')):
            self.assertEqual(propose(source,changed)['edits'],[])


class ExistingGetterControls(old_controls.ComputedHelperStagingTests):
    @classmethod
    def setUpClass(cls):
        cls.stage_patch=patch.object(old_controls,'STAGE',STAGE)
        cls.stage_patch.start()

    @classmethod
    def tearDownClass(cls):cls.stage_patch.stop()


if __name__=='__main__':unittest.main()
