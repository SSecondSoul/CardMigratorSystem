"""Full Source-body ownership before proposing generic typed mutation calls."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_owned_record_notices_v71 import node as record_helper
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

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
        self.assertTrue(all(isinstance(e['start'],int) and isinstance(e['end'],int) and e['start']<e['end'] for e in result['edits']))
        self.assertTrue(result['code'].startswith('<template>'))
        self.assertFalse(result['production_admission'])
        self.assertFalse(result['methods'][0]['runtime_registration_and_ordinary_graph_proven'])
        self.assertIn('__sourceOwnedRecords_v79.set(row, "done", !row.done)',result['code'])
        self.assertIn('__sourceOwnedRecords_v79.push(row.notes,',result['code'])

    def test_drifted_method_unowned_parameter_and_value_used_assignment_are_not_proposed(self):
        self.assertEqual(plan(SOURCE,TARGET.replace('!row.done','true'))['edits'],[])
        for source,target in [(SOURCE.replace('row.done=!row.done','const assigned=(row.done=!row.done)'),
                               TARGET.replace('row.done=!row.done','const assigned=(row.done=!row.done)'))]:
            result=plan(source,target)
            self.assertEqual(result['edits'],[])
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

    def test_automatic_mutation_sites_and_owner_routes_drive_actual_native_san_views(self):
        source=SOURCE.replace('<p>{{rows}}</p>', '<main><button @click="change(1)">change</button><b>{{rows[0].done}}</b><i>{{rows[0].notes.length}}</i><ul><li v-for="row in rows">{{row.done}}|{{row.notes.length}}</li></ul></main>')
        target=TARGET.replace('<p>{{rows}}</p>', '<main><button on-click="change(1)">change</button><b>{{rows[0].done}}</b><i>{{rows[0].notes.length}}</i><ul><li s-for="row in rows">{{row.done}}|{{row.notes.length}}</li></ul></main>')
        proposed=plan(source,target)
        route_driver="const p=JSON.parse(require('fs').readFileSync(0,'utf8'));const api=require(process.argv[1]);process.stdout.write(JSON.stringify({plan:api.ownerNoticePlan(p.source,p.code),helper:api.createOwnerNotice.toString()}))"
        proc=subprocess.run(['node','-e',route_driver,str(PROJECT.parent/'experiment_runs/v73_owner_notice_routes_stage.cjs')],
            input=json.dumps(dict(source=source,code=target)),text=True,encoding='utf8',capture_output=True,check=True,timeout=40)
        route=json.loads(proc.stdout)
        self.assertTrue(route['plan']['eligible'],route['plan']['reviews'])
        owner=route['plan']['owners'][0]
        # No manual property paths or mutation-site names are supplied to either
        # planner. Runtime registration below is still an explicit test fixture.
        script="const __sourceOwnedRecords_v79=("+record_helper('helper')['helper']+")();const __sourceMakeNotice=("+route['helper']+");"
        code=proposed['code'].replace('module.exports=san.defineComponent({',script+'module.exports=san.defineComponent({')
        hook="inited(){this.__off=__sourceOwnedRecords_v79.register(this,"+json.dumps(owner['fields'])+",__sourceMakeNotice(this,"+json.dumps(owner['routes'])+"))},disposed(){this.__off();__sourceOwnedRecords_v79.dispose()},"
        code=code.replace('change(id){',hook+'change(id){')
        settings=load_settings(project_root=PROJECT,environ={});browser=BrowserEvaluator(settings,profile(settings))
        actions=[{'name':'toggle-and-append','type':'click','selector':'button'},
                 {'name':'repeat-toggle-and-append','type':'click','selector':'button'}]
        raw=browser.evaluate(source,code,{},actions)
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        broken=browser.evaluate(source,target,{},actions)
        self.assertGreater(compare_dom(broken['vue']['snapshots'][-1]['dom'],broken['san']['snapshots'][-1]['dom'])['raw_metric']['distance'],0)


if __name__=='__main__':unittest.main()
