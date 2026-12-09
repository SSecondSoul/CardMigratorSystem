"""Reuse the existing closed readonly DAG for Source render-method reads."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable

PLAN=PROJECT.parent/'experiment_runs/v93_readonly_render_method_stage.cjs'
ORACLE=PROJECT.parent/'experiment_runs/v93_compare_render_method_stage.mjs'


def inspect(source,target,name='count',route=None):
    return json.loads(subprocess.run(['node',str(PLAN)],input=json.dumps(dict(source=source,code=target,name=name,route=route or [])),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=30).stdout)


def compare(source,target,state,args,name='count',route=None):
    settings=load_settings(project_root=PROJECT,environ={})
    request=dict(project=str(PROJECT),source=source,code=target,state=state,args=args,name=name,route=route or [],
        executable=browser_executable(profile(settings)['browser']))
    proc=subprocess.run(['node',str(ORACLE)],input=json.dumps(request).encode(),capture_output=True,
        timeout=45,cwd=PROJECT,env=_environment())
    result=json.loads(proc.stdout)
    if proc.returncode:raise AssertionError(result)
    return result


def fixture(method='count(flag){return flag?this.rows.filter(row=>row.done).length:this.rows.length}'):
    source='<template><p>{{count(true)}}</p></template><script>module.exports={data(){return {rows:[]}},methods:{'+method+'}}</script>'
    target='<template><p>{{count(true)}}</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {rows:[]}}})</script>'
    return source,target


class ReadonlyRenderMethodTests(unittest.TestCase):
    def test_original_method_arguments_and_transitive_state_reads_use_existing_graph(self):
        source,target=fixture();result=inspect(source,target)
        self.assertTrue(result['eligible'],result)
        self.assertEqual(result['parameters'],['flag']);self.assertEqual(result['fields'],['rows'])
        self.assertFalse(result['production_admission'])
        self.assertFalse(result['target_render_binding_equivalence_proven'])
        for flag in (False,True):
            actual=compare(source,target,{'rows':[{'done':False},{'done':True}]},[flag])
            self.assertTrue(actual['values_equal'],actual);self.assertTrue(actual['tokens_equal'],actual)

    def test_impure_recursive_and_shadowed_graphs_remain_unproven(self):
        for body in ['count(flag){this.rows=[];return 1}',
                     'count(flag){return this.count(flag)}',
                     'count(flag){return unknown(this.rows)}']:
            with self.subTest(body=body):self.assertFalse(inspect(*fixture(body))['eligible'])
        source,target=fixture()
        self.assertFalse(inspect(source.replace('module.exports=', 'const Math={};module.exports='),target)['eligible'])

    def test_actual_task_counts_match_native_vue_for_each_declared_filter(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201';rows=json.loads((root/'before/corpus.json').read_bytes())
        row=next(r for r in rows if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_bytes().decode('utf8')
        target=(root/'full_known_corpus_gate_v81/TaskManager/candidate.san').read_bytes().decode('utf8')
        plan=inspect(source,target,'getTaskCount')
        self.assertTrue(plan['eligible'],plan);self.assertIn('isOverdue',plan['methods'])
        state={'tasks':[{'id':1,'completed':False,'priority':'high','dueDate':'2000-01-01'},
            {'id':2,'completed':True,'priority':'low','dueDate':'2099-01-01'}]}
        for filter_value in ('all','active','completed','overdue','urgent'):
            with self.subTest(filter=filter_value):
                actual=compare(source,target,state,[filter_value],'getTaskCount')
                self.assertTrue(actual['values_equal'],actual);self.assertTrue(actual['tokens_equal'],actual)

    def test_source_declared_child_route_is_analyzed_without_component_name_rules(self):
        source='''<template><row-card/></template><script>const Row={data(){return {rows:[]}},methods:{count(flag){return flag?this.rows.filter(row=>row.done).length:this.rows.length}},template:`<p>{{count(true)}}</p>`};module.exports={components:{'row-card':Row}}</script>'''
        target='''<template><row-card/></template><script>const san=require('san');const Row=san.defineComponent({initData(){return {rows:[]}},template:`<p/>`});module.exports=san.defineComponent({components:{'row-card':Row}})</script>'''
        result=inspect(source,target,route=['row-card']);self.assertTrue(result['eligible'],result)
        actual=compare(source,target,{'rows':[{'done':True}]},[True],route=['row-card'])
        self.assertTrue(actual['values_equal'],actual);self.assertTrue(actual['tokens_equal'],actual)


if __name__=='__main__':unittest.main()
