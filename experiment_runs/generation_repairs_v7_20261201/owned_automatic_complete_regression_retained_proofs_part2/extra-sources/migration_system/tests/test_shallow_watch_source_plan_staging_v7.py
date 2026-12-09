"""Source-owned planning only; no production gate or equivalence waiver."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT

STAGE=PROJECT.parent/'experiment_runs'
SOURCE='''<template><b>{{flag}}</b></template><script>module.exports={data(){return {value:0,flag:true}},watch:{value(){this.assign('flag',false)}},created(){this.assign('value',1)},methods:{assign(key,value){this[key]=value}}}</script>'''
TARGET='''<template><b>{{flag}}</b></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {value:0,flag:true}},inited(){this.data.set('value',1);this.watch('value',()=>{this.data.set('flag',false)})},assign(key,value){this.data.set(key,value)}})</script>'''


def plan(source,code,repair=False):
    program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8'));
const queue=require(p.queue)(require),api=require(p.api)(require,queue);
process.stdout.write(JSON.stringify(api.plan(p.source,p.code,p.repair)));'''
    result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps({
        'api':str(STAGE/'shallow_watch_source_plan_v7.cjs'),'queue':str(STAGE/'shallow_watch_group_v7.cjs'),
        'source':source,'code':code,'repair':repair}),text=True,encoding='utf-8',capture_output=True,check=True,timeout=45)
    return json.loads(result.stdout)


class ShallowWatchSourcePlanStagingTests(unittest.TestCase):
    def test_source_keys_and_entire_existing_callback_and_created_body_are_required(self):
        for old,new in [('value','value'),('value','warehouse')]:
            r=plan(SOURCE.replace(old,new),TARGET.replace(old,new))
            self.assertTrue(r['eligible'],r)
            self.assertFalse(r['production_admission'])
            self.assertEqual(r['source_watch_fields'],[new])
        for source,code in [
            (SOURCE,TARGET.replace("set('flag',false)","set('flag',true)")),
            (SOURCE,TARGET.replace("set('value',1)","set('value',9)")),
            (SOURCE,TARGET.replace('inited(){','inited(){outside();')),
            (SOURCE.replace('data(){','mixins:[],data(){'),TARGET),
            (SOURCE.replace('value:0','value:[]'),TARGET),
            (SOURCE,TARGET.replace('const san=','const Promise=outside;const san=')),
            (SOURCE,TARGET.replace("this.watch('value'","this.watch('other'")),
            (SOURCE.replace("this.assign('value',1)","outside()"),TARGET.replace("this.data.set('value',1)","outside()"))]:
            self.assertFalse(plan(source,code)['eligible'],(source,code))

    def test_duplicate_inert_ignored_watchers_require_every_definition_to_match(self):
        code=TARGET.replace("this.watch('value',()=>{this.data.set('flag',false)})",'').replace(
            'assign(key,value){',"watchers:{value(){this.data.set('flag',false)},value:{handler(){this.data.set('flag',false)},immediate:false,deep:false}},assign(key,value){")
        r=plan(SOURCE,code)
        self.assertTrue(r['eligible'],r)
        self.assertTrue(r['ignored_watchers_present'])
        self.assertEqual(r['existing_registrations'],0)
        for wrong in [code.replace("set('flag',false)","set('flag',true)",1),code.replace('immediate:false','immediate:true'),
            code.replace('watchers:{','watchers:{...outside,')]:
            self.assertFalse(plan(SOURCE,wrong)['eligible'])

    def test_frozen_real_failures_are_classified_without_component_name_rules(self):
        root=STAGE/'generation_repairs_v7_20261201'
        rows=json.loads((root/'before/corpus.json').read_text(encoding='utf-8'))
        for name,expected in [('gradebook_matrix',True),('inventory_batch_manager',True),('image_crop_controls',False)]:
            row=next(r for r in rows if r['sample']['id']==name)
            source=(STAGE/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
            code=(root/'composed_failure_replay_v6'/name/'candidate.san').read_text(encoding='utf-8')
            result=plan(source,code)
            self.assertEqual(result['eligible'],expected,(name,result))
            self.assertFalse(result['production_admission'])

    def test_staged_repair_physically_registers_before_created_and_is_idempotent(self):
        from card_migration_system.adapters.browser import BrowserEvaluator
        from card_migration_system.config import load_settings
        from card_migration_system.runtime import profile
        from card_migration_system.stages.dom_comparison import compare_dom
        target=TARGET.replace("this.watch('value',()=>{this.data.set('flag',false)})",'').replace(
            'assign(key,value){',"watchers:{value(){this.data.set('flag',false)}},assign(key,value){")
        settings=load_settings(project_root=PROJECT,environ={})
        for code in [TARGET,target]:
            proposed=plan(SOURCE,code,True)
            self.assertTrue(proposed['eligible'],proposed)
            self.assertTrue(proposed['changes'])
            self.assertNotIn('watchers:{',proposed['code'])
            repeated=plan(SOURCE,proposed['code'],True)
            self.assertTrue(repeated['eligible'],repeated)
            self.assertTrue(repeated['existing_generated_group'])
            self.assertEqual(repeated['changes'],[])
            self.assertEqual(repeated['code'],proposed['code'])
            raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,proposed['code'],{},[])
            self.assertEqual(raw['san']['errors'],[])
            self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'],raw.get('comparison_policy'))['metric']['distance'],0)


if __name__=='__main__':unittest.main()
