"""Native Vue is the oracle for cache reads, identity and exception recovery."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_readonly_dependency_trace_v89 import propose,fixture
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable

STAGE=PROJECT.parent/'experiment_runs/v91_compare_readonly_cache_stage.mjs'


def compare(source,target,state,actions,name='selected'):
    settings=load_settings(project_root=PROJECT,environ={})
    request=dict(project=str(PROJECT),source=source,code=target,state=state,actions=actions,name=name,
        executable=browser_executable(profile(settings)['browser']))
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(request).encode(),capture_output=True,
        timeout=45,cwd=PROJECT,env=_environment())
    result=json.loads(proc.stdout)
    if proc.returncode:raise AssertionError(result)
    return result


def read(name):return {'type':'read','name':name}


class ReadonlyCacheTests(unittest.TestCase):
    def check(self,source,target,state,actions,name='selected'):
        result=compare(source,target,state,actions,name)
        self.assertTrue(result['all_equal'],result)
        self.assertFalse(result['production_admission'])
        return result

    def test_cache_identity_branch_switch_and_same_slot_splice_match_vue(self):
        source,target=fixture()
        actions=[read('initial'),read('again'),
            {'type':'set','path':['rows',0,'done'],'value':True},read('unread-field'),
            {'type':'splice-same','path':['rows'],'index':0,'count':1},read('same-slot-is-not-an-invalidation'),
            {'type':'set','path':['flag'],'value':True},read('new-branch'),
            {'type':'set','path':['rows',1,'done'],'value':False},read('read-field-changed'),
            {'type':'push','path':['rows'],'values':[{'id':3,'done':True}]},read('iteration-changed')]
        result=self.check(source,target,{'rows':[{'id':1,'done':False},{'id':2,'done':True}],'flag':False,'needle':1},actions)
        self.assertTrue(next(r for r in result['rows'] if r['name']=='same-slot-is-not-an-invalidation')['source_same_identity'])

    def test_direct_index_splice_tracks_actual_slot_changes_not_every_later_index(self):
        source,target=fixture('selected(){return [this.rows[1]]}')
        self.check(source,target,{'rows':[1,2,3],'flag':False,'needle':1},[
            read('initial'),{'type':'splice','path':['rows'],'index':2,'count':1,'values':[4]},read('unread-later-index'),
            {'type':'splice','path':['rows'],'index':0,'count':0,'values':[0]},read('observed-index-shifted'),
            {'type':'splice-same','path':['rows'],'index':1,'count':1},read('same-index-value')])

    def test_native_getter_error_retains_previous_value_but_refreshes_partial_dependencies(self):
        fields='flag:false,left:[],right:[]'
        source='<template><p>{{selected}}</p></template><script>module.exports={data(){return {'+fields+'}},computed:{selected(){return this.flag?this.left.reduce((a,b)=>a+b):this.right.reduce((a,b)=>a+b)}}}</script>'
        target='<template><p>{{selected}}</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {'+fields+'}}})</script>'
        target=propose(source,target)
        result=self.check(source,target,{'flag':False,'left':[],'right':[1,2]},[
            read('initial'),{'type':'set','path':['flag'],'value':True},read('getter-throws'),read('cached-after-error'),
            {'type':'push','path':['right'],'values':[3]},read('old-dependency-no-longer-active'),
            {'type':'push','path':['left'],'values':[7]},read('new-dependency-recovers')])
        failed=next(row for row in result['rows'] if row['name']=='getter-throws')
        self.assertEqual(failed['source_error']['name'],'TypeError')
        retained=next(row for row in result['rows'] if row['name']=='cached-after-error')
        self.assertIsNone(retained['source_error']);self.assertEqual(retained['source_value'],3)

    def test_actual_task_readonly_cache_obeys_filter_and_record_subscriptions(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201';rows=json.loads((root/'before/corpus.json').read_bytes())
        row=next(r for r in rows if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_bytes().decode('utf8')
        target=(root/'full_known_corpus_gate_v81/TaskManager/candidate.san').read_bytes().decode('utf8')
        tasks=[{'id':1,'completed':False,'title':'alpha','description':'one','priority':'high','dueDate':'2000-01-01'},
            {'id':2,'completed':True,'title':'beta','description':'two','priority':'low','dueDate':'2099-01-01'}]
        self.check(source,target,{'tasks':tasks,'currentFilter':'all','searchKeyword':''},[
            read('initial'),read('cached'),{'type':'set','path':['tasks',0,'completed'],'value':True},read('all-filter-does-not-read-completed'),
            {'type':'set','path':['currentFilter'],'value':'completed'},read('completed-filter'),
            {'type':'set','path':['tasks',0,'completed'],'value':False},read('completed-dependency'),
            {'type':'set','path':['searchKeyword'],'value':'beta'},read('search'),
            {'type':'set','path':['tasks',1,'title'],'value':'gamma'},read('search-result-changed')],'filteredTasks')


if __name__=='__main__':unittest.main()
