"""Fresh visible writes can anchor normal render invalidation, not thrown exits."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT

STAGE=PROJECT.parent/'experiment_runs/v83_source_render_anchors_stage.cjs'


def analyze(source,code):
    return json.loads(subprocess.run(['node',str(STAGE)],input=json.dumps(dict(source=source,code=code)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=40).stdout)


def fixture(body='this.summary=[];',template='<main><p v-for="row in summary">{{row}}</p></main>'):
    source='<template>'+template+'</template><script>module.exports={data(){return {rows:[],summary:[],flag:false}},watch:{rows:{deep:true,handler(){this.update()}}},methods:{update(){'+body+'}}}</script>'
    target='<template><main/></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {rows:[],summary:[],flag:false}},update(){'+body.replace('this.summary=[]','this.data.set("summary",[])').replace('this.flag','this.data.get("flag")')+'}})</script>'
    return source,target


class SourceRenderAnchorTests(unittest.TestCase):
    def test_fresh_array_write_and_transitive_complete_method_body_match(self):
        source,target=fixture();result=analyze(source,target)
        self.assertNotIn('error',result,result.get('error'))
        self.assertEqual(result['unconditional_root_reads'],['summary'])
        self.assertTrue(result['watchers'][0]['eligible'],result['watchers'])
        self.assertEqual(result['watchers'][0]['render_anchors'],['summary'])
        self.assertTrue(result['watchers'][0]['normal_flow_only'])
        self.assertFalse(result['exception_publication_proven'])
        self.assertFalse(result['production_admission'])

    def test_conditional_fresh_write_early_return_and_hidden_render_do_not_supply_an_anchor(self):
        for body,template in [
            ('if(this.flag){this.summary=[];}','<p>{{summary.length}}</p>'),
            ('if(this.flag)return;this.summary=[];','<p>{{summary.length}}</p>'),
            ('this.summary=[];','<p v-if="flag">{{summary.length}}</p>'),
            ('this.summary=[];','<p>{{flag&&summary.length}}</p>'),
        ]:
            with self.subTest(body=body,template=template):
                result=analyze(*fixture(body,template));self.assertFalse(result['watchers'][0]['eligible'],result)

    def test_both_completed_branches_can_write_fresh_values_but_changed_target_cannot_borrow_source(self):
        source,target=fixture('if(this.flag){this.summary=[];}else{this.summary=[];}')
        self.assertTrue(analyze(source,target)['watchers'][0]['eligible'])
        self.assertFalse(analyze(source,target.replace('this.data.set("summary",[])','this.data.set("summary",[1])',1))['watchers'][0]['eligible'])

    def test_actual_source_watch_anchor_is_detected_without_claiming_all_watchers_supported(self):
        base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201';rows=json.loads((base/'before/corpus.json').read_bytes())
        row=next(r for r in rows if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(base/'frontend_v77_remaining_three/TaskManager/candidate.san').read_text(encoding='utf8')
        result=analyze(source,code)
        self.assertNotIn('error',result,result.get('error'))
        tasks=next(r for r in result['watchers'] if r['field']=='tasks')
        self.assertTrue(tasks['eligible'],tasks)
        self.assertIn('statistics',tasks['render_anchors'])
        self.assertFalse(next(r for r in result['watchers'] if r['field']=='settings')['eligible'])

    def test_readonly_props_and_state_method_collisions_do_not_supply_writable_anchors(self):
        source,target=fixture()
        prop=source.replace('data(){return {rows:[],summary:[],flag:false}}',
            "props:['summary'],data(){return {rows:[],flag:false}}")
        self.assertFalse(analyze(prop,target)['watchers'][0]['eligible'])
        collision=source.replace('rows:[],summary:[],flag:false','rows:[],summary:[],flag:false,update:1')
        self.assertEqual(analyze(collision,target)['error'],'source_state_callable_namespace_collision')


if __name__=='__main__':unittest.main()
