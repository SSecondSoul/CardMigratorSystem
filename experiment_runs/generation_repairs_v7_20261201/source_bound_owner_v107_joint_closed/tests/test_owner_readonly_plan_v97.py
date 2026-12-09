"""Registered getter graphs retain v16/v81 drift protection and native caches."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual,read
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable

MODULE=PROJECT.parent/'experiment_runs/v97_owner_readonly_plan_stage.cjs'
RUNNER=PROJECT.parent/'experiment_runs/v95_compare_identity_cache_stage.mjs'
CHART=['gradientId','dataPoints','maxValue','minValue','linePoints','areaPoints']


def plan(source,target,name,route):
    proc=subprocess.run(['node',str(MODULE)],input=json.dumps(dict(source=source,code=target,name=name,route=route)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=30)
    return json.loads(proc.stdout)


def compare(source,target,state,names,route,actions):
    settings=load_settings(project_root=PROJECT,environ={})
    request=dict(project=str(PROJECT),source=source,code=target,state=state,names=names,route=route,
        actions=actions,owner_observer=True,executable=browser_executable(profile(settings)['browser']))
    proc=subprocess.run(['node',str(RUNNER)],input=json.dumps(request).encode(),capture_output=True,cwd=PROJECT,
        env=_environment(),timeout=60)
    result=json.loads(proc.stdout)
    if proc.returncode:raise AssertionError(result)
    return result


class OwnerReadonlyPlanTests(unittest.TestCase):
    def test_actual_chart_and_request_getters_all_have_fresh_closed_owner_proofs(self):
        source,target=actual('MonitoringDashboard')
        for route,names in [(['real-time-chart'],CHART),(['request-chart'],['barWidth','maxCount','statusTypes'])]:
            for name in names:
                with self.subTest(route=route,name=name):
                    result=plan(source,target,name,route)
                    self.assertTrue(result['eligible'],result)
                    self.assertFalse(result['production_admission'])
                    self.assertFalse(result['source_or_target_rewritten'])

    def test_actual_chart_point_and_area_cache_chain_matches_native_options_instance(self):
        source,target=actual('MonitoringDashboard')
        actions=[read('line-initial','linePoints'),read('area-initial','areaPoints'),read('gradient-initial','gradientId'),
            {'type':'set','path':['data',0],'key':'value','value':120},read('line-value','linePoints'),read('area-value','areaPoints'),
            {'type':'set','key':'width','value':640},read('line-resized','linePoints'),read('area-resized','areaPoints'),
            {'type':'set','key':'color','value':'#abcdef'},read('gradient-color','gradientId'),
            {'type':'splice','path':['data'],'index':1,'count':1,'values':[]},read('single-line','linePoints'),read('single-area','areaPoints'),
            {'type':'set','key':'data','value':[]},read('empty-line','linePoints'),read('empty-area','areaPoints')]
        result=compare(source,target,{'data':[{'value':10},{'value':30}],'height':120,'color':'#333333','loading':False,'width':800},
            CHART,['real-time-chart'],actions)
        self.assertTrue(result['native_options_getter_oracle'])
        self.assertTrue(result['all_equal'],result)

    def test_actual_request_counts_and_static_list_are_lazy_identity_preserving(self):
        source,target=actual('MonitoringDashboard')
        result=compare(source,target,{'data':[{'count':50},{'count':80}],'height':100},
            ['barWidth','maxCount','statusTypes'],['request-chart'],[
                read('maximum','maxCount'),read('width','barWidth'),read('types','statusTypes'),
                {'type':'set','path':['data',0],'key':'count','value':40},read('unchanged-maximum','maxCount'),read('same-types','statusTypes'),
                {'type':'splice','path':['data'],'index':2,'count':0,'values':[{'count':150}]},
                read('new-maximum','maxCount'),read('new-width','barWidth'),read('still-same-types','statusTypes')])
        self.assertTrue(result['all_equal'],result)

    def test_changed_source_owned_helper_or_map_body_cannot_borrow_old_proof(self):
        source,target=actual('MonitoringDashboard')
        self.assertTrue(plan(source,target,'areaPoints',['real-time-chart'])['eligible'])
        for changed in [target.replace("return (index/(points.length-1))*this.data.get('width')", 'return 42'),
                target.replace('`${__sourceComputedHelper0(idx)},${__sourceComputedHelper1(val)}`','`${__sourceComputedHelper0(idx)},0`')]:
            with self.subTest(body_drift=changed!=target):
                self.assertTrue(changed!=target,'diagnostic mutation did not match frozen fixture')
                result=plan(source,changed,'areaPoints',['real-time-chart'])
                self.assertFalse(result['eligible'],result)


if __name__=='__main__':unittest.main()
