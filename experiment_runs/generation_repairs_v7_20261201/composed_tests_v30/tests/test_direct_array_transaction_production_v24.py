"""Zero-alias generated array transactions require complete Source projection."""
import json
import subprocess
import unittest
from hashlib import sha256

from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.stages.normalization import normalize_proposal


DATA="{rows:[{id:1},{id:2},{id:3},{id:4}],drag:0,notice:''}"
BODY='''if(from===null||from===to)return;
const moving=this.visible[from];const destination=this.visible[to];if(!moving||!destination)return;
let originalIndex=this.rows.findIndex(row=>row.id===moving.id);
let targetIndex=this.rows.findIndex(row=>row.id===destination.id);
if(originalIndex!==-1&&targetIndex!==-1){const [removed]=this.rows.splice(originalIndex,1);
if(after)targetIndex+=1;if(originalIndex<targetIndex)targetIndex-=1;
this.rows.splice(targetIndex,0,removed);this.drag=null;this.notify();}'''
SOURCE='''<template><main><span v-for="row in rows" :key="row.id">{{row.id}}</span><button @click="transfer(0,3)">move</button></main></template><script>
module.exports={data(){return DATA},computed:{visible(){return this.rows}},methods:{notify(){this.notice='moved'},transfer(from,to,after=false){BODY}}};</script>'''.replace('DATA',DATA).replace('BODY',BODY)
TARGET=SOURCE.replace('v-for="row in rows" :key="row.id"','s-for="row in rows trackby row.id"').replace('@click','on-click').replace(
    'module.exports={data(){','const san=require("san");module.exports=san.defineComponent({initData(){').replace(
    "return this.rows",'return this.data.get("rows")').replace(
    "methods:{notify(){this.notice='moved'}",'notify(){this.data.set("notice","moved")}').replace(
    'this.visible','this.data.get("visible")').replace('this.rows','this.data.get("rows")').replace(
    'this.drag=null','this.data.set("drag",null)').replace('}}};</script>','}});</script>')


def inspect(source,code,repair=False):
    process=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/source_array_transaction_semantics.cjs')],
        input=json.dumps(dict(vue=source,code=code,repair=repair)),capture_output=True,
        text=True,encoding='utf-8',check=True,timeout=30)
    result=json.loads(process.stdout)
    if 'error' in result:raise AssertionError(result['error'])
    return result


class DirectArrayTransactionProductionTests(unittest.TestCase):
    def test_readonly_reports_missing_alias_without_altering_generated_code(self):
        result=inspect(SOURCE,TARGET)
        self.assertEqual(result['code'],TARGET)
        self.assertIn('source_array_transaction_not_landed',{f['code'] for f in result['findings']})
        self.assertEqual(result['changes'],[])

    def test_complete_projection_then_existing_transaction_proof_are_both_required(self):
        result=inspect(SOURCE,TARGET,True)
        self.assertIn('synthesized_exact_source_transaction_alias',result['changes'])
        self.assertTrue(result['preparation_proofs'][0]['full_source_projection_equal'])
        checked=inspect(SOURCE,result['code'])
        self.assertEqual(checked['findings'],[])
        self.assertTrue(checked['proofs'][0]['copied_before_mutation'])
        self.assertTrue(checked['proofs'][0]['commit_immediately_after_last_splice'])
        self.assertEqual(checked['proofs'][0]['target_scope'],'script.exported_parent')
        self.assertTrue(checked['proofs'][0]['array_elements_not_mutated'])
        self.assertEqual(len(checked['proofs'][0]['target_body_sha256']),64)
        self.assertEqual(inspect(SOURCE,result['code'],True)['code'],result['code'])

    def test_method_root_and_bound_variable_names_are_not_special_cases(self):
        source=SOURCE.replace('transfer','relocate').replace('rows','records')
        target=TARGET.replace('transfer','relocate').replace('rows','records').replace('originalIndex','oldPosition').replace('removed','entry')
        result=inspect(source,target,True)
        self.assertEqual(result['preparation_proofs'][0]['method'],'relocate')
        self.assertEqual(result['preparation_proofs'][0]['field'],'records')
        self.assertEqual(inspect(source,result['code'])['findings'],[])

    def test_changed_guard_or_intervening_effect_cannot_borrow_a_source_proof(self):
        for target in (TARGET.replace('originalIndex!==-1','originalIndex!==-2'),
                       TARGET.replace('targetIndex-=1','this.notify();targetIndex-=1'),
                       TARGET.replace('this.data.get("rows").splice(targetIndex,0,removed)',
                                      'this.data.get("rows").splice(targetIndex,1,removed)')):
            with self.subTest(target=target):self.assertEqual(inspect(SOURCE,target,True)['code'],target)

    def test_shadowed_native_runtime_is_not_repaired(self):
        for target in (TARGET.replace('const san=', 'const require=outside;const san='),
                       TARGET.replace('const san=', 'const Array=outside;const san='),
                       TARGET.replace('initData(){','data:{},initData(){'),
                       TARGET.replace('module.exports=', 'san.DataTypes=outside;module.exports=')):
            with self.subTest(target=target):self.assertEqual(inspect(SOURCE,target,True)['code'],target)

    def test_browser_initial_and_reordered_dom_match_without_replacing_records(self):
        repaired=inspect(SOURCE,TARGET,True)['code']
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,repaired,{},[
            {'name':'move','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['san']['snapshots']),2)
        for left,right in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(left['dom'],right['dom'])['raw_metric']['distance'],0)

    def test_real_san_move_matrix_keeps_record_and_selected_alias_identity(self):
        repaired=inspect(SOURCE,TARGET,True)['code']
        program=r'''const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const p=JSON.parse(fs.readFileSync(0,'utf8')),{parse}=require('@vue/compiler-sfc'),san=require('san');
function load(code){const module={exports:{}};vm.runInNewContext(parse(code).descriptor.script.content,
 {module,require:n=>{assert.equal(n,'san');return san;}},{timeout:1000});return module.exports;}
const source=load(p.source),C=load(p.code),cases=[[0,3,false],[3,0,false],[0,2,true],[2,0,true],[null,2,false],[0,0,false],[99,0,false],[0,99,false]];
for(const args of cases){
 const left=source.data(),right=new C();Object.defineProperty(left,'visible',{get:()=>left.rows});
 Object.assign(left,source.methods);const before=right.data.get('rows'),records=before.slice();
 right.data.set('selected',records[0]);left.transfer(...args);right.transfer(...args);
 assert.deepEqual(Array.from(right.data.get('rows'),r=>r.id),Array.from(left.rows,r=>r.id));
 assert.equal(right.data.get('drag'),left.drag);assert.equal(right.data.get('notice'),left.notice);
 assert.ok(records.every(r=>right.data.get('rows').includes(r)));assert.equal(right.data.get('selected'),records[0]);
 right.dispose();}
process.stdout.write(JSON.stringify({cases:cases.length,passed:true}));'''
        result=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
            input=json.dumps(dict(source=SOURCE,code=repaired)),text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
        self.assertEqual(json.loads(result.stdout),{'cases':8,'passed':True})

    def test_actual_normalizer_reaches_the_production_rule(self):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(SOURCE.encode(),'Move.vue',sha256(SOURCE.encode()).hexdigest())['ssm']
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),
            SOURCE,TARGET,ssm,{'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        self.assertIn('synthesized_exact_source_transaction_alias',str(result['changes']))
        self.assertEqual(inspect(SOURCE,result['code'])['findings'],[])
        self.assertEqual(result['model_calls'],0)

    def test_detached_splices_do_not_retain_a_false_live_array_mutation_warning(self):
        repaired=inspect(SOURCE,TARGET,True)['code']
        result=legacy_stage(PROJECT/'engine','validate',source=SOURCE,code=repaired,ssm={})
        self.assertNotIn('nested_state_mutation',{e['code'] for e in result['validation_errors']})
        proof=next(p for p in result['source_method_contracts'] if p.get('family')=='source_closed_array_transaction')
        self.assertTrue(proof['landed'])

    def test_identical_unregistered_child_body_does_not_borrow_parent_proof(self):
        repaired=inspect(SOURCE,TARGET,True)['code']
        script=repaired.split('<script>',1)[1].split('</script>',1)[0]
        method=script[script.index('transfer('):script.rfind('});')]
        self.assertTrue(method.endswith('}'))
        clone=repaired.replace('module.exports=',
            'const Other=san.defineComponent({'+method+'});module.exports=',1)
        result=legacy_stage(PROJECT/'engine','validate',source=SOURCE,code=clone,ssm={})
        warnings=[e for e in result['validation_errors'] if e['code']=='nested_state_mutation']
        self.assertEqual(len(warnings),1)
        # The legacy text scanner may label the outer defineComponent call;
        # the invariant is that the identical child bytes retain their own
        # uncovered rows mutation instead of borrowing the parent hash proof.
        self.assertIn('rows',warnings[0]['message'])

    def test_real_generated_move_method_reaches_a_fresh_transaction_proof(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        code=(root/'frontend_v21_remaining_three/TaskManager/candidate.san').read_text(encoding='utf-8')
        result=inspect(source,code,True)
        self.assertIn('synthesized_exact_source_transaction_alias',result['changes'])
        checked=inspect(source,result['code'])
        self.assertEqual(checked['findings'],[])
        self.assertTrue(checked['proofs'][0]['copied_before_mutation'])
        self.assertTrue(checked['proofs'][0]['commit_immediately_after_last_splice'])


if __name__=='__main__':unittest.main()
