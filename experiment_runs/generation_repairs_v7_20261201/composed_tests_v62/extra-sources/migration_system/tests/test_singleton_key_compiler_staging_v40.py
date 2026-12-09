"""AST selection and real single keyed child lifetime, not production admission."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_single_keyed_child_probe_v39 import SOURCE,TARGET,CODEC
import test_single_keyed_child_probe_v39 as runtime_probe

STAGE=PROJECT.parent/'experiment_runs/v40_singleton_key_stage.mjs'
PLAIN=TARGET.replace(CODEC,'').replace("computed:{keyedSlot(){return [{key:keyToken(this.data.get('keyValue'))}]}},",'').replace('s-for="slot in keyedSlot trackby slot.key"','key="{= keyValue =}"')


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),plan=api.singletonKeyPlan(p.source,p.code,require);let code=p.code;
for(const e of [...plan.edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({...plan,code}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    p=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(source=source,code=code,stage=str(STAGE))),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class SingletonKeyCompilerStageTests(unittest.TestCase):
    PRODUCTION_ADMISSION=False
    def test_source_key_is_compiled_without_mutating_existing_business_method_bytes(self):
        result=propose(SOURCE,PLAIN)
        self.assertEqual(len(result['proofs']),1)
        self.assertEqual(result['production_admission'],self.PRODUCTION_ADMISSION)
        self.assertIn('source_single_keyed_child_v40',{e['rule'] for e in result['edits']})
        self.assertIn("advance(){const index=this.data.get('index')+1;",result['code'])
        self.assertNotIn('key="{= keyValue =}"',result['code'])

    def test_real_ast_generated_child_retains_state_and_recreates_on_distinct_keys(self):
        probe=runtime_probe.SingleKeyedChildProbeTests()
        result=propose(SOURCE,PLAIN)
        self.assertTrue(result['edits'])
        raw=probe.render(result['code'],[{'name':'edit','type':'click','selector':'.edit'},
            {'name':'same','type':'click','selector':'.same'},
            {'name':'bounce','type':'click','selector':'.bounce'},
            *[{'name':'key-'+str(i),'type':'click','selector':'.next'} for i in range(1,10)]])
        probe.assert_same(raw)

    def test_wrong_expression_ambiguous_scope_and_unregistered_child_are_not_rewritten(self):
        for source,target in ((SOURCE,PLAIN.replace('{= keyValue =}','{= index =}')),
            (SOURCE.replace('<child-card ', '<child-card v-for="item in items" '),PLAIN),
            (SOURCE,PLAIN.replace("components:{'child-card':Child}","components:{}")),
            (SOURCE,PLAIN.replace('<child-card ', '<child-card s-ref="user-ref" '))):
            self.assertEqual(propose(source,target)['edits'],[])

    def test_frozen_task_form_key_uses_the_same_generic_ast_rule(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v36_remaining_three/TaskManager/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertEqual(len(result['proofs']),1)
        self.assertEqual(result['proofs'][0]['source_key_expression'],"editingTask?editingTask.id:'new-task'")

    def test_source_matched_key_store_read_is_lowered_without_whitelisting_unknown_expressions(self):
        result=propose(SOURCE,PLAIN.replace('{= keyValue =}',"{= this.data.get('keyValue') =}"))
        self.assertEqual(len(result['proofs']),1)
        self.assertEqual(propose(SOURCE,PLAIN.replace('{= keyValue =}',"{= this.data.get('missing') =}"))['edits'],[])


if __name__=='__main__':unittest.main()
