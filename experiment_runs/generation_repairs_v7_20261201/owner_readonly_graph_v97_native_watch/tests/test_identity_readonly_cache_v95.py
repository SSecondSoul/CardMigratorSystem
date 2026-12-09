"""Nested computed values must retain native laziness, identity and errors."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_readonly_dependency_trace_v89 import propose
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable

STAGE=PROJECT.parent/'experiment_runs/v95_compare_identity_cache_stage.mjs'


def compare(source,target,state,names,actions):
    settings=load_settings(project_root=PROJECT,environ={})
    request=dict(project=str(PROJECT),source=source,code=target,state=state,names=names,actions=actions,
        executable=browser_executable(profile(settings)['browser']))
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(request).encode(),capture_output=True,
        timeout=45,cwd=PROJECT,env=_environment())
    result=json.loads(proc.stdout)
    if proc.returncode:raise AssertionError(result)
    return result


def fixture(fields,getters):
    source='<template><p>{{summary}}</p></template><script>module.exports={data(){return {'+fields+'}},computed:{'+getters+'}}</script>'
    target='<template><p>{{summary}}</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {'+fields+'}}})</script>'
    for _ in range(4):
        candidate=propose(source,target)
        if candidate==target:break
        target=candidate
    return source,target


def read(name,getter='summary'):return {'type':'read','name':name,'getter':getter}


def actual(name):
    root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
    row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']==name)
    return ((PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_bytes().decode('utf8'),
        (root/'full_known_corpus_gate_v88'/name/'candidate.san').read_bytes().decode('utf8'))


class IdentityReadonlyCacheTests(unittest.TestCase):
    def check(self,source,target,state,names,actions):
        result=compare(source,target,state,names,actions)
        self.assertTrue(result['all_equal'],result)
        self.assertFalse(result['production_admission'])
        return result

    def test_unchanged_nested_scalar_does_not_recompute_allocating_parent(self):
        source,target=fixture('count:0,unused:0','parity(){return this.count%2},summary(){return [this.parity]}')
        result=self.check(source,target,{'count':0,'unused':0},['parity','summary'],[
            read('initial'),read('cached'),{'type':'set','key':'count','value':2},read('same-parity'),
            {'type':'set','key':'unused','value':9},read('unread'),
            {'type':'set','key':'count','value':3},read('new-parity')])
        self.assertTrue(next(row for row in result['rows'] if row['name']=='same-parity')['target_same'])

    def test_branch_switch_drops_old_child_without_eagerly_running_unused_getter(self):
        source,target=fixture('flag:false,left:2,right:3',
            'a(){return this.left*2},b(){return this.right*3},summary(){return this.flag?[this.a]:[this.b]}')
        self.check(source,target,{'flag':False,'left':2,'right':3},['a','b','summary'],[
            read('initial'),{'type':'set','key':'left','value':4},read('unused-getter-stays-lazy'),
            {'type':'set','key':'flag','value':True},read('switch'),
            {'type':'set','key':'right','value':9},read('old-child-not-subscribed'),
            {'type':'set','key':'left','value':8},read('active-child')])

    def test_nested_getter_exception_keeps_native_partial_dependencies_and_cached_value(self):
        source,target=fixture('flag:false,left:[],right:[1,2]',
            'total(){return this.flag?this.left.reduce((a,b)=>a+b):this.right.reduce((a,b)=>a+b)},summary(){return [this.total]}')
        self.check(source,target,{'flag':False,'left':[],'right':[1,2]},['total','summary'],[
            read('initial'),{'type':'set','key':'flag','value':True},read('child-throws'),read('cached-after-error'),
            {'type':'splice','path':['right'],'index':2,'count':0,'values':[3]},read('detached-branch'),
            {'type':'splice','path':['left'],'index':0,'count':0,'values':[8]},read('partial-dependency-recovers')])

    def test_root_replacement_preserves_record_identity_and_drops_old_subscription(self):
        source,target=fixture("record:{title:'old'},other:0",'summary(){return [this.record.title]}')
        self.check(source,target,{'record':{'title':'old'},'other':0},['summary'],[
            read('initial'),{'type':'capture','path':['record'],'name':'old'},
            {'type':'set','key':'record','value':{'title':'new'}},read('replaced'),
            {'type':'set','alias':'old','key':'title','value':'detached'},read('old-object-does-not-invalidate'),
            {'type':'set','path':['record'],'key':'title','value':'active'},read('active-record')])

    def test_unobserved_new_object_epoch_after_nested_failure_matches_native(self):
        source,target=fixture('flag:false,left:[],right:[1,2],unread:{value:0}',
            'total(){return this.flag?this.left.reduce((a,b)=>a+b):this.right.reduce((a,b)=>a+b)},summary(){return [this.total]}')
        self.check(source,target,{'flag':False,'left':[],'right':[1,2],'unread':{'value':0}},['total','summary'],[
            read('initial'),{'type':'set','key':'flag','value':True},read('child-throws'),read('same-epoch'),
            {'type':'set','path':['unread'],'key':'value','value':1},read('unobserved-object-advances-native-global-epoch'),
            {'type':'splice','path':['left'],'index':0,'count':0,'values':[6]},read('recovery')])

    def test_actual_task_filter_graph_preserves_native_counts_and_identity(self):
        source,target=actual('TaskManager')
        state={'tasks':[{'id':1,'completed':False,'title':'alpha','description':'one','priority':'high','dueDate':'2000-01-01'},
            {'id':2,'completed':True,'title':'beta','description':'two','priority':'low','dueDate':'2099-01-01'}],
            'currentFilter':'all','searchKeyword':''}
        self.check(source,target,state,['filteredTasks'],[
            read('initial','filteredTasks'),{'type':'set','path':['tasks',0],'key':'completed','value':True},read('unread-completed','filteredTasks'),
            {'type':'set','key':'currentFilter','value':'completed'},read('completed','filteredTasks'),
            {'type':'set','path':['tasks',0],'key':'completed','value':False},read('record-changed','filteredTasks'),
            {'type':'set','key':'searchKeyword','value':'beta'},read('search','filteredTasks')])

    def test_actual_monitoring_health_chain_and_log_filter(self):
        source,target=actual('MonitoringDashboard')
        state={'kpiData':[{'value':30}],'logFilter':'all','systemLogs':[{'id':1,'level':'info'}]}
        self.check(source,target,state,['systemHealth','systemHealthText','filteredLogs'],[
            read('health-initial','systemHealthText'),{'type':'set','path':['kpiData',0],'key':'value','value':40},read('same-health','systemHealthText'),
            {'type':'set','path':['kpiData',0],'key':'value','value':70},read('health-warning','systemHealthText'),
            {'type':'set','path':['kpiData',0],'key':'value','value':90},read('health-critical','systemHealthText'),
            read('logs','filteredLogs'),{'type':'set','key':'logFilter','value':'error'},read('empty-error-filter','filteredLogs'),
            {'type':'splice','path':['systemLogs'],'index':1,'count':0,'values':[{'id':2,'level':'error'}]},read('new-error-log','filteredLogs')])


if __name__=='__main__':unittest.main()
