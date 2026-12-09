"""Ghost notifications must not publish raw conditional state after errors."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_committed_dependency_group_v78 import fixture as array_fixture
from test_source_template_dependencies_v80 import runtime_helper
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v82_owned_view_plan_stage.cjs'


def plan(source,code):
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(dict(source=source,code=code)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=35)
    return json.loads(proc.stdout)


def fixture(compile_conditions=True):
    source,target=array_fixture(False)
    source=source.replace('<p>{{record.notes?record.notes.length:0}}</p>',
        '<p>{{record.notes?record.notes.length:0}}</p><b v-if="record.notes">array available</b>')
    target=target.replace('<p>{{record.notes?record.notes.length:0}}</p>',
        '<p>{{record.notes?record.notes.length:0}}</p><b s-if="record.notes">array available</b>')
    proposal=plan(source,target)
    if proposal.get('error'):raise AssertionError(proposal)
    if not all(row['eligible'] for row in proposal['owners']):raise AssertionError(proposal['owners'])
    target=proposal['code'] if compile_conditions else target
    root=next(row for row in proposal['owners'] if row['path']=='parent')
    child=next(row for row in proposal['owners'] if row['path']!='parent')
    target=target.replace("()=>[{path:['record'],kind:'value'}]",'()=>__sourceProfile(this,'+json.dumps(root['profile'])+')')
    old="()=>[{path:['record','notes'],kind:'value'},...(Array.isArray(child.data.get('record').notes)?[{path:['record','notes'],kind:'iterate'},{path:['record','notes'],kind:'length'}]:[])]"
    target=target.replace(old,'()=>__sourceProfile(child,'+json.dumps(child['profile'])+')')
    if compile_conditions:
        target=target.replace('const child=event.value;',
            'const child=event.value;const childSnapshot=('+child['condition_getter']+');child.data.set('+json.dumps(child['field'])+',childSnapshot(child),{silent:true});')
        target=target.replace('this.__group.register(child,[],null,',
            'this.__group.register(child,[],()=>child.data.set('+json.dumps(child['field'])+',childSnapshot(child),{silent:true}),')
    target=target.replace("const san=require('san'),",'const __sourceProfile=('+runtime_helper()+");const san=require('san'),")
    return source,target


class OwnedViewPlanTests(unittest.TestCase):
    def evaluate(self,compiled):
        source,target=fixture(compiled);settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'failed-initial-array','type':'click','selector':'.append'},
            {'name':'still-parked','type':'click','selector':'.append'},
            {'name':'replacement-recovers','type':'click','selector':'.reset'}])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        return raw

    def test_automatic_profile_and_committed_condition_snapshot_preserve_error_recovery(self):
        raw=self.evaluate(True)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertEqual(sum(r['tag']=='b' for r in raw['san']['snapshots'][1]['styles']),0)
        self.assertEqual(sum(r['tag']=='b' for r in raw['san']['snapshots'][-1]['styles']),1)

    def test_raw_native_condition_releases_a_real_wrong_branch_under_a_ghost_notice(self):
        raw=self.evaluate(False)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][1]['dom'],raw['san']['snapshots'][1]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
