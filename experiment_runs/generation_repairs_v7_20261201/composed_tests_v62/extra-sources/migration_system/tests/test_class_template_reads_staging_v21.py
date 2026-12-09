"""Full source class proof is required before lowering script-only data-store reads."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/class_template_reads_v21.cjs'
SOURCE='''<template><main class="board" :class="{night:dark,compact:compact}"><button @click="flip">flip</button><aside class="note" :class="notice.type">notice</aside></main></template><script>
module.exports={data(){return {dark:false,compact:false,notice:{type:'info'}}},methods:{flip(){this.dark=!this.dark;this.compact=!this.compact;this.notice.type='success'}}}</script>'''
TARGET='''<template><main class="board {{this.data.get('dark')?'night':''}} {{this.data.get('compact')?'compact':''}}"><button on-click="flip">flip</button><aside class="note {{ this.data.get('notice').type }}">notice</aside></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {dark:false,compact:false,notice:{type:'info'}}},flip(){this.data.set('dark',!this.data.get('dark'));this.data.set('compact',!this.data.get('compact'));this.data.set('notice.type','success')}})</script>'''


def propose(source,code,repair=True):
    program=r'''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8')),api=require(p.stage)(require);
process.stdout.write(JSON.stringify(api.analyze({vue:p.source,code:p.code,repair:p.repair})));'''
    result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
        input=json.dumps(dict(stage=str(STAGE),source=source,code=code,repair=repair)),text=True,encoding='utf-8',
        capture_output=True,check=True,timeout=40)
    return json.loads(result.stdout)


class ClassTemplateReadStagingTests(unittest.TestCase):
    def test_complete_class_tokens_conditions_and_paths_are_lowered_without_changing_methods(self):
        result=propose(SOURCE,TARGET)
        self.assertIn('source_matched_class_data_store_reads_v21',result['changes'])
        self.assertNotIn('this.data',result['code'].split('</template>')[0])
        self.assertEqual(TARGET.split('<script>')[1],result['code'].split('<script>')[1])
        second=propose(SOURCE,result['code'])
        self.assertEqual(second['changes'],[])
        self.assertEqual(second['findings'],[])

    def test_browser_theme_compact_and_notification_classes_follow_state_changes(self):
        result=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},[
            {'name':'flip','type':'click','selector':'button'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        self.assertNotEqual(raw['san']['snapshots'][0]['dom'],raw['san']['snapshots'][1]['dom'])

    def test_browser_independent_false_true_conditions_are_not_collapsed(self):
        source=SOURCE.replace('dark:false','dark:true')
        target=TARGET.replace('dark:false','dark:true')
        result=propose(source,target)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,result['code'],{},[
            {'name':'flip_independent_flags','type':'click','selector':'button'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_unknown_reads_changed_conditions_tokens_or_calls_are_not_stripped(self):
        for target in [TARGET.replace("get('dark')", "get('unknown')"),
            TARGET.replace("get('dark')?", "get('dark')===true?"),
            TARGET.replace("?'night'", "?'wrong'"),
            TARGET.replace("get('dark')?", "get(key)?"),
            TARGET.replace("this.data.get('dark')?", "outside(this.data.get('dark'))?")]:
            result=propose(SOURCE,target)
            self.assertIn('class="'+target.split('class="')[1].split('"')[0]+'"',result['code'])

    def test_loop_alias_shadowing_does_not_turn_instance_reads_into_alias_reads(self):
        source='''<template><main><i v-for="item in items" :class="{active:item}">x</i></main></template><script>module.exports={data(){return {items:[true,false],item:false}}}</script>'''
        target='''<template><main><i s-for="item in items" class="{{this.data.get('item')?'active':''}}">x</i></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {items:[true,false],item:false}}})</script>'''
        result=propose(source,target)
        self.assertEqual(result['code'],target)

    def test_frozen_actual_root_and_notification_classes_are_repaired(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v18_remaining_three/TaskManager/candidate.san').read_text(encoding='utf-8')
        result=propose(source,target)
        self.assertIn('source_matched_class_data_store_reads_v21',result['changes'])
        self.assertNotIn("this.data.get('isDarkMode')",result['code'].split('</template>')[0])
        self.assertNotIn("this.data.get('isCompactMode')",result['code'].split('</template>')[0])
        self.assertNotIn("this.data.get('notification')",result['code'].split('</template>')[0])
        self.assertEqual(propose(source,result['code'])['changes'],[])


if __name__=='__main__':unittest.main()
