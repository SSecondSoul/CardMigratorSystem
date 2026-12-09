"""Whole frozen-component probes, explicitly not a production admission gate."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_seed_epoch_inputs_v72 import evaluate

STAGE=PROJECT.parent/'experiment_runs/v84_diagnostic_owned_group_stage.cjs'


def frozen(sample):
    base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
    row=next(r for r in json.loads((base/'before/corpus.json').read_bytes()) if r['sample']['id']==sample)
    source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
    code=(base/'frontend_v77_remaining_three'/sample/'candidate.san').read_text(encoding='utf8')
    return source,code


def assemble(source,code):
    return json.loads(subprocess.run(['node',str(STAGE)],input=json.dumps(dict(source=source,code=code)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=65).stdout)


def task_states(node):
    attrs=node.get('attributes',{});classes=attrs.get('class','').split()
    def text(n):return n.get('label','')[6:] if n.get('label','').startswith('#text:') else ''.join(text(c) for c in n.get('children',[]))
    result=[{'completed':'completed' in classes,'text':text(node)}] if 'task-item' in classes else []
    return result+[row for child in node.get('children',[]) for row in task_states(child)]


def nodes_with_class(node,name):
    result=[node] if name in node.get('attributes',{}).get('class','').split() else []
    return result+[value for child in node.get('children',[]) for value in nodes_with_class(child,name)]


class DiagnosticOwnedGroupTests(unittest.TestCase):
    def test_real_owners_and_mutations_are_assembled_but_broad_dependencies_never_claim_admission(self):
        for sample,count in [('TaskManager',6),('MonitoringDashboard',8)]:
            source,code=frozen(sample);result=assemble(source,code)
            self.assertNotIn('error',result,result.get('error'))
            self.assertTrue(result['eligible'])
            self.assertEqual(len(result['owners']),count)
            self.assertTrue(any(row['unsafe_broad_dependency_fallback'] for row in result['owners']))
            self.assertFalse(result['production_admission'])
            self.assertFalse(result['diagnostic_waiver_allowed'])
            self.assertFalse(result['whole_artifact_reentry_proven'])
            self.assertTrue(result['no_full_source_component_conversion'])
            self.assertIn('this.__sourceOwnedRecords_v79.',result['code'])
            self.assertEqual(result['code'].count('<style'),code.count('<style'))

    def test_actual_initial_rows_and_toggle_reach_native_san_without_component_loading_changes(self):
        source,code=frozen('TaskManager');proposal=assemble(source,code)
        self.assertTrue(proposal['eligible'],proposal.get('error'))
        raw=evaluate(source,proposal['code'],[{'name':'toggle-first-task','type':'click','selector':'.task-item .task-checkbox'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        self.assertEqual(len(raw['vue']['snapshots']),2)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            expected,actual=task_states(a['dom']),task_states(b['dom'])
            self.assertTrue(expected,a['name'])
            self.assertEqual(actual,expected,a['name'])
        before,after=(task_states(s['dom'])[0]['completed'] for s in raw['san']['snapshots'])
        self.assertNotEqual(before,after)
        # This checks an actual flow, not arbitrary errors or the unproved
        # broad root/computed dependency fallback used by the diagnostic.
        self.assertFalse(raw['comparison_runtime_inputs']['production_admission'])

    def test_actual_selected_record_view_receives_a_new_comment_alongside_its_row(self):
        source,code=frozen('TaskManager');proposal=assemble(source,code)
        raw=evaluate(source,proposal['code'],[
            {'name':'select-first-task','type':'click','selector':'.task-item .task-content'},
            {'name':'type-comment','type':'input','selector':'.comment-input input','value':'owned-record-probe'},
            {'name':'send-comment','type':'click','selector':'.comment-input button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(task_states(a['dom']),task_states(b['dom']),a['name'])
        for side in ('vue','san'):
            before=nodes_with_class(raw[side]['snapshots'][1]['dom'],'comment-item')
            after=nodes_with_class(raw[side]['snapshots'][-1]['dom'],'comment-item')
            self.assertEqual(len(after),len(before)+1)
            self.assertIn('owned-record-probe',str(after[-1]))
        # Visible record/row behavior is checked; this is not a reflection-based
        # identity proof or production waiver for all possible consumers.

    def test_actual_settings_and_task_form_open_edit_and_close_in_native_san(self):
        source,code=frozen('TaskManager');proposal=assemble(source,code)
        raw=evaluate(source,proposal['code'],[
            {'name':'open-settings','type':'click','selector':'.header-actions button[title="设置"]'},
            {'name':'change-view','type':'select','selector':'.settings-panel select','value':'board'},
            {'name':'close-settings','type':'click','selector':'.modal-header .close-btn'},
            {'name':'new-task','type':'click','selector':'.primary-btn'},
            {'name':'task-description','type':'input','selector':'.task-form textarea','value':'plain-description-probe'},
            {'name':'close-new-task','type':'click','selector':'.modal-header .close-btn'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(len(nodes_with_class(a['dom'],'modal-overlay')),len(nodes_with_class(b['dom'],'modal-overlay')),a['name'])
        for side in ('vue','san'):
            snapshots=raw[side]['snapshots']
            self.assertEqual([r['value'] for r in snapshots[2]['styles'] if r['tag']=='select'][0],'board')
            self.assertEqual([r['value'] for r in snapshots[5]['styles'] if r['tag']=='textarea'],['plain-description-probe'])
            self.assertEqual(nodes_with_class(snapshots[-1]['dom'],'modal-overlay'),[])

    def test_actual_monitoring_acknowledge_and_resolve_keep_native_alert_views_current(self):
        source,code=frozen('MonitoringDashboard');proposal=assemble(source,code)
        self.assertTrue(proposal['eligible'],proposal.get('error'))
        raw=evaluate(source,proposal['code'],[
            {'name':'acknowledge-first-alert','type':'click','selector':'.alert-list .alert-btn:not(.resolve)'},
            {'name':'resolve-first-alert','type':'click','selector':'.alert-list .alert-btn.resolve'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            expected,actual=nodes_with_class(a['dom'],'alert-title'),nodes_with_class(b['dom'],'alert-title')
            self.assertEqual(actual,expected,a['name'])
        for side in ('vue','san'):
            snapshots=raw[side]['snapshots']
            before=nodes_with_class(snapshots[0]['dom'],'alert-title')
            acknowledged=nodes_with_class(snapshots[1]['dom'],'alert-title')
            resolved=nodes_with_class(snapshots[-1]['dom'],'alert-title')
            self.assertGreater(len(before),0)
            self.assertEqual(acknowledged,before)
            self.assertEqual(resolved,before[1:])


if __name__=='__main__':unittest.main()
