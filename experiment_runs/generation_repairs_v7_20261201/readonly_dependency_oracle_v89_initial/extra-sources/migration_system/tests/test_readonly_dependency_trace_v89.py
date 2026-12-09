"""Trace existing Source-owned readonly getters without broad subscriptions."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT

STAGE=PROJECT.parent/'experiment_runs/v89_readonly_dependency_trace_stage.cjs'
RUNTIME=PROJECT.parent/'experiment_runs/v89_readonly_dependency_runtime_stage.mjs'


def propose(source,target):
    script="""const p=JSON.parse(require('fs').readFileSync(0,'utf8')),path=require('path');
const anchor=path.join(process.argv[1],'engine/migration_pipeline/utils/source_missing_computed_semantics.cjs');
const result=require(anchor)(require('module').createRequire(anchor)).run(p.source,p.code,true);
process.stdout.write(JSON.stringify(result));"""
    result=json.loads(subprocess.run(['node','-e',script,str(PROJECT)],input=json.dumps(dict(source=source,code=target)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=30).stdout)
    return result['code']


def plan(source,target,name='selected'):
    return json.loads(subprocess.run(['node',str(STAGE)],input=json.dumps(dict(source=source,code=target,name=name)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=30).stdout)


def trace(callback,state,alter=''):
    script="""const p=JSON.parse(require('fs').readFileSync(0,'utf8'));
(async()=>{const m=await import(require('url').pathToFileURL(process.argv[1]));
try{new Function('state',p.alter)(p.state);const callback=new Function('return ('+p.callback+')')();
process.stdout.write(JSON.stringify(m.traceReadonly(p.state,callback)))}
catch(e){process.stdout.write(JSON.stringify({error:e.message}))}})()"""
    return json.loads(subprocess.run(['node','-e',script,str(RUNTIME)],input=json.dumps(dict(callback=callback,state=state,alter=alter)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=30).stdout)


def fixture(getter='selected(){return this.flag?this.rows.filter(row=>row.done):[...this.rows]}',methods=''):
    fields='rows:[],flag:false,needle:1'
    source='<template><p>{{selected}}</p></template><script>module.exports={data(){return {'+fields+'}},computed:{'+getter+'},methods:{'+methods+'}}</script>'
    target='<template><p>{{selected}}</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {'+fields+'}}})</script>'
    return source,propose(source,target)


class ReadonlyDependencyTraceTests(unittest.TestCase):
    def test_actual_evaluated_branch_records_iteration_but_not_unread_record_fields(self):
        source,target=fixture();compiled=plan(source,target)
        self.assertTrue(compiled['eligible'],compiled)
        state={'rows':[{'id':1,'done':False},{'id':2,'done':True}],'flag':False,'needle':1}
        initial=trace(compiled['callback'],state)
        self.assertNotIn('error',initial,initial)
        self.assertEqual(initial['value'],state['rows'])
        self.assertIn({'path':['rows'],'kind':'iterate'},initial['tokens'])
        self.assertFalse(any(t['path'][-1]=='done' for t in initial['tokens']))
        state['flag']=True
        filtered=trace(compiled['callback'],state)
        self.assertEqual(filtered['value'],[state['rows'][1]])
        self.assertIn({'path':['rows',0,'done'],'kind':'value'},filtered['tokens'])
        self.assertIn({'path':['rows',1,'done'],'kind':'value'},filtered['tokens'])

    def test_native_find_short_circuit_does_not_subscribe_later_record_properties(self):
        source,target=fixture('selected(){return this.rows.find(row=>row.id===this.needle)}')
        compiled=plan(source,target);self.assertTrue(compiled['eligible'],compiled)
        observed=trace(compiled['callback'],{'rows':[{'id':1},{'id':2}],'flag':False,'needle':1})
        self.assertEqual(observed['value'],{'id':1})
        self.assertIn({'path':['rows',0,'id'],'kind':'value'},observed['tokens'])
        self.assertNotIn({'path':['rows',1,'id'],'kind':'value'},observed['tokens'])

    def test_lexical_source_helpers_are_reused_without_public_instance_calls(self):
        source,target=fixture('selected(){return this.rows.filter(row=>this.matches(row))}',
            'matches(row){return row.done&&row.title.toLowerCase().includes("a")}')
        compiled=plan(source,target);self.assertTrue(compiled['eligible'],compiled)
        observed=trace(compiled['callback'],{'rows':[{'done':False,'title':'b'},{'done':True,'title':'A'}],'flag':False,'needle':1})
        self.assertEqual(len(observed['value']),1)
        self.assertNotIn({'path':['rows',0,'title'],'kind':'value'},observed['tokens'])
        self.assertIn({'path':['rows',1,'title'],'kind':'value'},observed['tokens'])

    def test_changed_target_body_cannot_borrow_a_frozen_source_getter_witness(self):
        source,target=fixture()
        self.assertTrue(plan(source,target)['eligible'])
        changed=target.replace('row.done','!row.done')
        self.assertNotEqual(changed,target)
        refused=plan(source,changed)
        self.assertFalse(refused['eligible'])
        self.assertEqual(refused['reason'],'fresh_existing_v9_getter_proof_required')

    def test_accessors_custom_prototypes_and_shadowed_array_queries_are_refused(self):
        source,target=fixture();callback=plan(source,target)['callback']
        state={'rows':[{'done':True}],'flag':True,'needle':1}
        for alter in ['Object.defineProperty(state.rows[0],"done",{get(){throw Error("must_not_execute")}})',
                'Object.setPrototypeOf(state.rows[0],{done:true})',
                'state.rows.filter=()=>[]']:
            with self.subTest(alter=alter):
                observed=trace(callback,state,alter)
                self.assertIn('error',observed)
                self.assertNotEqual(observed['error'],'must_not_execute')

    def test_primitive_field_aliases_do_not_turn_into_a_broad_root_subscription(self):
        source,target=fixture('selected(){return this.rows.map(row=>row.title)}')
        compiled=plan(source,target);self.assertTrue(compiled['eligible'],compiled)
        observed=trace(compiled['callback'],{'rows':[{'id':1,'title':'a','done':False}],'flag':False,'needle':1})
        self.assertIn({'path':['rows',0,'title'],'kind':'value'},observed['tokens'])
        self.assertNotIn({'path':['rows',0,'done'],'kind':'value'},observed['tokens'])
        self.assertNotIn({'path':['flag'],'kind':'value'},observed['tokens'])
        self.assertFalse(observed['computed_cache_equivalence_proven'])

    def test_actual_task_filtered_getter_can_trace_source_owned_branch_reads(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        rows=json.loads((root/'before/corpus.json').read_bytes())
        row=next(r for r in rows if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_bytes().decode('utf8')
        target=(root/'full_known_corpus_gate_v81/TaskManager/candidate.san').read_bytes().decode('utf8')
        compiled=plan(source,target,'filteredTasks')
        self.assertTrue(compiled['eligible'],compiled)
        self.assertIn('isOverdue',compiled['helpers'])
        records=[{'id':1,'completed':False,'title':'alpha','description':'one','priority':'high','dueDate':'2000-01-01'},
            {'id':2,'completed':True,'title':'beta','description':'two','priority':'low','dueDate':'2099-01-01'}]
        state={'tasks':records,'currentFilter':'all','searchKeyword':''}
        initial=trace(compiled['callback'],state)
        self.assertNotIn('error',initial,initial)
        self.assertEqual(initial['value'],records)
        self.assertFalse(any(t['path'][-1]=='completed' for t in initial['tokens']))
        state['currentFilter']='completed'
        filtered=trace(compiled['callback'],state)
        self.assertEqual(filtered['value'],[records[1]])
        self.assertIn({'path':['tasks',0,'completed'],'kind':'value'},filtered['tokens'])
        self.assertIn({'path':['tasks',1,'completed'],'kind':'value'},filtered['tokens'])
        self.assertFalse(compiled['production_admission'])


if __name__=='__main__':unittest.main()
