"""Full Source-body ownership before proposing generic typed mutation calls."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT

STAGE=PROJECT.parent/'experiment_runs/v79_owned_mutation_planner_stage.cjs'
SOURCE='''<template><p>{{rows}}</p></template><script>module.exports={data(){return {rows:[{id:1,done:false,notes:[]}]}},methods:{change(id){const row=this.rows.find(r=>r.id===id);if(row){row.done=!row.done;row.notes=row.notes||[];row.notes.push('a')}}}}</script>'''
TARGET='''<template><p>{{rows}}</p></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,done:false,notes:[]}]}},change(id){const row=this.data.get('rows').find(r=>r.id===id);if(row){row.done=!row.done;row.notes=row.notes||[];row.notes.push('a')}}})</script>'''


def plan(source,code):
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(dict(source=source,code=code)),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=40)
    return json.loads(proc.stdout)


class OwnedMutationPlannerTests(unittest.TestCase):
    def test_three_exact_mutations_are_proposed_without_claiming_runtime_admission(self):
        result=plan(SOURCE,TARGET)
        self.assertNotIn('error',result,result.get('error'))
        self.assertTrue(result['eligible'])
        self.assertEqual(len(result['edits']),3)
        self.assertFalse(result['production_admission'])
        self.assertFalse(result['methods'][0]['runtime_registration_and_ordinary_graph_proven'])
        self.assertIn('__sourceOwnedRecords_v79.set(row, "done", !row.done)',result['code'])
        self.assertIn('__sourceOwnedRecords_v79.push(row.notes,',result['code'])

    def test_drifted_method_unowned_parameter_and_value_used_assignment_are_not_proposed(self):
        self.assertEqual(plan(SOURCE,TARGET.replace('!row.done','true'))['edits'],[])
        for source,target in [(SOURCE.replace('row.done=!row.done','const assigned=(row.done=!row.done)'),
                               TARGET.replace('row.done=!row.done','const assigned=(row.done=!row.done)'))]:
            result=plan(source,target)
            self.assertNotIn('owned_record_statement_set',[e['kind'] for e in result['edits'] if '"done"' in e['replacement']])
        source='<template><p/></template><script>module.exports={data(){return {}},methods:{change(row){row.done=true}}}</script>'
        target='<template><p/></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {}},change(row){row.done=true}})</script>'
        self.assertEqual(plan(source,target)['edits'],[])

    def test_alias_alpha_renaming_is_matched_by_binding_not_component_or_method_names(self):
        renamed=TARGET.replace('change(id)','setFlag(key)').replace('===id','===key').replace('const row=','const item=').replace('if(row)','if(item)').replace('row.done','item.done').replace('row.notes','item.notes')
        source=SOURCE.replace('change(id)','setFlag(id)')
        self.assertEqual(len(plan(source,renamed)['edits']),3)

    def test_actual_four_methods_have_source_owned_proposals_without_component_branches(self):
        base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        rows=json.loads((base/'before/corpus.json').read_bytes())
        for sample,expected in [('TaskManager',{'toggleTaskStatus','addComment'}),('MonitoringDashboard',{'acknowledgeAlert','resolveAlert'})]:
            row=next(r for r in rows if r['sample']['id']==sample)
            source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
            code=(base/'frontend_v77_remaining_three'/sample/'candidate.san').read_text(encoding='utf8')
            result=plan(source,code)
            self.assertNotIn('error',result,result.get('error'))
            self.assertTrue(expected<={p['method'] for p in result['methods']},result['reviews'])
            if sample=='MonitoringDashboard':
                kinds=next(p['mutation_kinds'] for p in result['methods'] if p['method']=='resolveAlert')
                self.assertIn('owned_root_array_splice',kinds)
                self.assertIn('restore_source_root_push_identity',kinds)


if __name__=='__main__':unittest.main()
