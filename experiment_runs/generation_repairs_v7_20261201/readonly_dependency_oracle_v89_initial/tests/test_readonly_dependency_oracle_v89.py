"""Compare trace tokens with the pinned native Vue computed debug tracker."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_readonly_dependency_trace_v89 import fixture
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable

STAGE=PROJECT.parent/'experiment_runs/v89_compare_read_trace_stage.mjs'


def compare(source,target,state,name='selected'):
    settings=load_settings(project_root=PROJECT,environ={})
    executable=browser_executable(profile(settings)['browser'])
    request=dict(project=str(PROJECT),source=source,code=target,state=state,name=name,executable=executable)
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(request).encode(),capture_output=True,
        timeout=45,cwd=PROJECT,env=_environment())
    result=json.loads(proc.stdout)
    if proc.returncode:raise AssertionError(result)
    return result


class NativeReadonlyDependencyOracleTests(unittest.TestCase):
    def check(self,source,target,state,name='selected'):
        result=compare(source,target,state,name)
        self.assertTrue(result['values_equal'],result)
        self.assertTrue(result['tokens_equal'],result)
        self.assertFalse(result['production_admission'])
        self.assertFalse(result['computed_cache_equivalence_proven'])
        return result

    def test_branch_and_native_filter_reads_match_native_vue_not_a_manual_expected_list(self):
        source,target=fixture()
        for flag in (False,True):
            with self.subTest(flag=flag):self.check(source,target,
                {'rows':[{'id':1,'done':False},{'id':2,'done':True}],'flag':flag,'needle':1})

    def test_native_find_short_circuit_reads_match(self):
        source,target=fixture('selected(){return this.rows.find(row=>row.id===this.needle)}')
        result=self.check(source,target,{'rows':[{'id':1},{'id':2}],'flag':False,'needle':1})
        self.assertNotIn({'path':['rows',1,'id'],'kind':'value'},result['source_tokens'])

    def test_actual_task_getter_filter_search_and_date_helper_reads_match(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        rows=json.loads((root/'before/corpus.json').read_bytes())
        row=next(r for r in rows if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_bytes().decode('utf8')
        target=(root/'full_known_corpus_gate_v81/TaskManager/candidate.san').read_bytes().decode('utf8')
        tasks=[{'id':1,'completed':False,'title':'alpha','description':'one','priority':'high','dueDate':'2000-01-01'},
            {'id':2,'completed':True,'title':'beta','description':'two','priority':'low','dueDate':'2099-01-01'}]
        for filter_value,search in [('all',''),('completed',''),('all','alpha'),('active','')]:
            with self.subTest(filter=filter_value,search=search):
                self.check(source,target,{'tasks':tasks,'currentFilter':filter_value,'searchKeyword':search},'filteredTasks')


if __name__=='__main__':unittest.main()
