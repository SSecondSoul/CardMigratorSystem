"""Automatically derived owner specs and writer repairs compose in native San."""
import json
import subprocess
import unittest

from test_modular_system import PROJECT
from test_source_owner_profiles_v98 import fixture as read_fixture
from test_identity_readonly_cache_v95 import actual
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from test_diagnostic_owned_group_v84 import task_states, nodes_with_class

ASSEMBLER = PROJECT.parent / 'experiment_runs/v102_source_bound_owner_assembly_stage.cjs'


def assemble(source, target):
    proc = subprocess.run(['node', str(ASSEMBLER)], input=json.dumps({'source': source, 'code': target}).encode(),
                          capture_output=True, cwd=PROJECT, timeout=90)
    if proc.returncode:
        raise AssertionError(proc.stderr.decode('utf8', 'replace')[:600])
    return json.loads(proc.stdout)


def fixture():
    source, target = read_fixture()
    fields = "rows:[{id:'a',title:'alpha',done:false},{id:'b',title:'beta',done:true},{id:'c',title:'gamma',done:true}],flag:true"
    source, target = source.replace('rows:[],flag:false', fields), target.replace('rows:[],flag:false', fields)
    source = source.replace('<main>', '<main><button class="change" @click="change">change</button><button class="move" @click="move">move</button><button class="insert" @click="insert">insert</button>')
    target = target.replace('<main>', '<main><button class="change" on-click="change">change</button><button class="move" on-click="move">move</button><button class="insert" on-click="insert">insert</button>')
    source = source.replace('methods:{', "methods:{change(){this.rows[0].done=!this.rows[0].done},move(){const [value]=this.rows.splice(0,1);this.rows.push(value)},insert(){this.rows.unshift({id:'d',title:'delta',done:true})},", 1)
    target = target.replace('module.exports=san.defineComponent({', "module.exports=san.defineComponent({change(){const copy=[...this.data.get('rows')];copy[0].done=!copy[0].done;this.data.set('rows',copy)},move(){const copy=this.data.get('rows').slice();const [value]=copy.splice(0,1);copy.push(value);this.data.set('rows',copy)},insert(){this.data.set('rows',[{id:'d',title:'delta',done:true},...this.data.get('rows')])},", 1)
    return source, target


class SourceBoundOwnerAssemblyTests(unittest.TestCase):
    def check(self, source, target, actions):
        proposal = assemble(source, target)
        self.assertTrue(proposal['eligible'], proposal.get('error'))
        self.assertFalse(proposal['production_admission'])
        settings = load_settings(project_root=PROJECT, environ={})
        raw = BrowserEvaluator(settings, profile(settings)).evaluate(source, proposal['code'], {}, actions)
        for side in ('vue', 'san'):
            self.assertEqual(raw[side]['errors'], [], raw[side]['errors'])
        self.assertEqual(len(raw['vue']['snapshots']), len(raw['san']['snapshots']))
        for first, second in zip(raw['vue']['snapshots'], raw['san']['snapshots']):
            self.assertEqual(compare_dom(first['dom'], second['dom'])['raw_metric']['distance'], 0, first['name'])
            controls = lambda snapshot: [(row['path'], row['value'], row['checked'], row['selected_values'])
                for row in snapshot['styles'] if row['tag'] in ('input', 'textarea', 'select')]
            self.assertEqual(controls(first), controls(second), first['name'])
        return raw, proposal

    def test_automatic_compiled_setup_keeps_source_data_factory_literal_and_composes_live_native_lists(self):
        source, target = fixture()
        raw, result = self.check(source, target, [
            {'name': 'in-place-record-change', 'type': 'click', 'selector': '.change'},
            {'name': 'source-array-reorder', 'type': 'click', 'selector': '.move'},
            {'name': 'source-array-insert', 'type': 'click', 'selector': '.insert'},
            {'name': 'new-front-record-change', 'type': 'click', 'selector': '.change'}])
        self.assertIn("initData(){return {rows:", result['code'])
        self.assertEqual(len(result['owners']), 1)
        self.assertEqual(len(result['writer_methods']), 3)
        self.assertFalse(result['source_or_target_template_rewritten'])

    def test_source_async_completion_and_native_owned_sort_keep_original_target_constructors(self):
        source = '''<template><main><button class="sort" @click="sort">sort</button><button class="refresh" @click="refresh">refresh</button><b>{{loading}}</b><p v-for="row in rows" :key="row.id">{{row.value}}</p></main></template><script>
module.exports={data(){return {rows:[{id:'a',value:3},{id:'b',value:1},{id:'c',value:2}],loading:false}},methods:{sort(){this.rows.sort((a,b)=>a.value-b.value)},async refresh(){this.loading=true;await new Promise(done=>setTimeout(done,10));this.loading=false}}}</script>'''
        target = '''<template><main><button class="sort" on-click="sort">sort</button><button class="refresh" on-click="refresh">refresh</button><b>{{loading}}</b><p s-for="row in rows trackby row.id">{{row.value}}</p></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:'a',value:3},{id:'b',value:1},{id:'c',value:2}],loading:false}},sort(){this.data.get('rows').sort((a,b)=>a.value-b.value)},refresh(){this.data.set('loading',true);setTimeout(()=>{this.data.set('loading',false)},10)}})</script>'''
        self.check(source, target, [{'name': 'sort-owned-records', 'type': 'click', 'selector': '.sort'},
                                   {'name': 'awaited-refresh', 'type': 'click', 'selector': '.refresh'}])

    def test_actual_fourteen_owner_assemblies_do_not_claim_missing_watch_or_lifecycle_equivalence(self):
        for sample, total in [('TaskManager', 6), ('MonitoringDashboard', 8)]:
            with self.subTest(sample=sample):
                source, target = actual(sample)
                result = assemble(source, target)
                self.assertTrue(result['eligible'], result.get('error'))
                self.assertEqual(len(result['owners']), total)
                self.assertFalse(result['source_watch_lifecycle_and_model_binding_proven'])
                self.assertFalse(result['whole_artifact_reentry_proven'])
                self.assertFalse(result['production_admission'])
                self.assertFalse(result['diagnostic_waiver_allowed'])
                self.assertTrue(any(owner['source_watch_preserved_without_equivalence_claim'] for owner in result['owners']))

    def test_automatically_registered_child_owners_keep_drafts_across_moves_and_reset_only_changed_keys(self):
        rows = "[{id:'a',title:'alpha'},{id:'b',title:'beta'},{id:'c',title:'gamma'}]"
        source = '''<template><main><button class="move" @click="move">move</button><button class="rename" @click="rename">rename</button><row-view v-for="row in rows" :key="row.id" :task="row"/></main></template><script>
const Row={props:{task:Object},data(){return {draft:this.task.title}},template:`<section :data-row="task.title"><b>{{task.title}}</b><input class="draft" v-model="draft"/></section>`};
module.exports={components:{'row-view':Row},data(){return {rows:''' + rows + '''}},methods:{move(){const first=this.rows.shift();this.rows.push(first)},rename(){this.rows[0].id=this.rows[0].id+'x'}}}</script>'''
        target = '''<template><main><button class="move" on-click="move">move</button><button class="rename" on-click="rename">rename</button><row-view s-for="row in rows trackby row.id" task="{{row}}"/></main></template><script>
const san=require('san'),Row=san.defineComponent({initData(){return {task:null,draft:''}},inited(){this.data.set('draft',this.data.get('task').title)},template:`<section data-row="{{task.title}}"><b>{{task.title}}</b><input class="draft" value="{=draft=}"/></section>`});
module.exports=san.defineComponent({components:{'row-view':Row},initData(){return {rows:''' + rows + '''}},move(){const copy=this.data.get('rows').slice();const first=copy.shift();copy.push(first);this.data.set('rows',copy)},rename(){const copy=[...this.data.get('rows')];copy[0].id=copy[0].id+'x';this.data.set('rows',copy)}})</script>'''
        raw, proposal = self.check(source, target, [
            {'name': 'edit-local-child-draft', 'type': 'input', 'selector': '[data-row="alpha"] .draft', 'value': 'kept-local'},
            {'name': 'move-retains-child-owner', 'type': 'click', 'selector': '.move'},
            {'name': 'different-key-recreates-only-corresponding-child', 'type': 'click', 'selector': '.rename'},
            {'name': 'second-move-retains-other-drafts', 'type': 'click', 'selector': '.move'}])
        self.assertEqual(len(proposal['owners']), 2)
        self.assertEqual([row['value'] for row in raw['san']['snapshots'][-1]['styles'] if row['tag'] == 'input'],
                         ['gamma', 'kept-local', 'beta'])

    def test_actual_task_default_deep_watch_updates_statistics_and_shared_row_views(self):
        source, target = actual('TaskManager')
        proposal = assemble(source, target)
        self.assertTrue(proposal['eligible'], proposal.get('error'))
        settings = load_settings(project_root=PROJECT, environ={})
        raw = BrowserEvaluator(settings, profile(settings)).evaluate(source, proposal['code'], {}, [
            {'name': 'complete-first-task', 'type': 'click', 'selector': '.task-item .task-checkbox'},
            {'name': 'restore-first-task', 'type': 'click', 'selector': '.task-item .task-checkbox'}])
        for side in ('vue', 'san'):
            self.assertEqual(raw[side]['errors'], [], raw[side]['errors'])
        for first, second in zip(raw['vue']['snapshots'], raw['san']['snapshots']):
            self.assertTrue(task_states(first['dom']), first['name'])
            self.assertEqual(task_states(first['dom']), task_states(second['dom']), first['name'])
            self.assertEqual(nodes_with_class(first['dom'], 'stat-value'), nodes_with_class(second['dom'], 'stat-value'), first['name'])
        self.assertTrue(proposal['source_watch_callbacks_and_effect_graph_bound'])
        self.assertFalse(proposal['production_admission'])

    def test_actual_task_settings_and_shallow_form_watch_compose_without_user_field_configuration(self):
        source, target = actual('TaskManager')
        proposal = assemble(source, target)
        self.assertTrue(proposal['eligible'], proposal.get('error'))
        settings = load_settings(project_root=PROJECT, environ={})
        raw = BrowserEvaluator(settings, profile(settings)).evaluate(source, proposal['code'], {}, [
            {'name': 'open-settings', 'type': 'click', 'selector': '.header-actions button[title="\u8bbe\u7f6e"]'},
            {'name': 'change-default-view', 'type': 'select', 'selector': '.settings-panel select', 'value': 'board'},
            {'name': 'close-settings', 'type': 'click', 'selector': '.modal-header .close-btn'},
            {'name': 'open-new-task', 'type': 'click', 'selector': '.primary-btn'},
            {'name': 'edit-task-description', 'type': 'input', 'selector': '.task-form textarea', 'value': 'source-bound-description'},
            {'name': 'close-new-task', 'type': 'click', 'selector': '.modal-header .close-btn'}])
        for side in ('vue', 'san'):
            self.assertEqual(raw[side]['errors'], [], raw[side]['errors'])
            snapshots = raw[side]['snapshots']
            self.assertEqual([row['value'] for row in snapshots[2]['styles'] if row['tag'] == 'select'][0], 'board')
            self.assertEqual([row['value'] for row in snapshots[5]['styles'] if row['tag'] == 'textarea'], ['source-bound-description'])
            self.assertEqual(nodes_with_class(snapshots[-1]['dom'], 'modal-overlay'), [])
        form = next(owner for owner in proposal['owners'] if owner['path'] == 'parent.components.task-form')
        self.assertEqual(form['default_watch_fields'], ['task'])

    def test_actual_monitor_boolean_checkboxes_can_toggle_back_and_save_under_default_source_shape(self):
        source, target = actual('MonitoringDashboard')
        proposal = assemble(source, target)
        self.assertTrue(proposal['eligible'], proposal.get('error'))
        settings = load_settings(project_root=PROJECT, environ={})
        raw = BrowserEvaluator(settings, profile(settings)).evaluate(source, proposal['code'], {}, [
            {'name': 'open-monitor-settings', 'type': 'click', 'selector': '.action-buttons .icon-btn:nth-child(3)'},
            {'name': 'disable-auto-refresh', 'type': 'click', 'selector': '.settings-form .form-group:nth-child(4) input'},
            {'name': 'enable-auto-refresh-again', 'type': 'click', 'selector': '.settings-form .form-group:nth-child(4) input'},
            {'name': 'enable-desktop-notifications', 'type': 'click', 'selector': '.settings-form .form-group:nth-child(5) input'},
            {'name': 'save-monitor-settings', 'type': 'click', 'selector': '.settings-form .submit-btn'}])
        for side in ('vue', 'san'):
            self.assertEqual(raw[side]['errors'], [], raw[side]['errors'])
            snapshots = raw[side]['snapshots']
            for index, expected in [(1, [True, False]), (2, [False, False]), (3, [True, False]), (4, [True, True])]:
                self.assertEqual([row['checked'] for row in snapshots[index]['styles'] if row['tag'] == 'input' and row['checked'] is not None
                                  and row['path'] in {item['path'] for item in snapshots[1]['styles'] if item['tag'] == 'input' and item['value'] == 'on'}], expected)
            self.assertEqual(nodes_with_class(snapshots[-1]['dom'], 'settings-form'), [])
        form = next(owner for owner in proposal['owners'] if owner['path'] == 'parent.components.settings-form')
        self.assertEqual(len(form['model_attribute_repairs']), 2)
        self.assertFalse(form['source_model_value_semantics_proven'])


if __name__ == '__main__':
    unittest.main()
