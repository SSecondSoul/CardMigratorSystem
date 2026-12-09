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


if __name__=='__main__':unittest.main()
