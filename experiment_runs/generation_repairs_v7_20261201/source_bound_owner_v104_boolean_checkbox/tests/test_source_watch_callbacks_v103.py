"""Default watcher plans require Source payload and complete effect-graph matches."""
import json
import subprocess
import unittest

from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual

MODULE = PROJECT.parent / 'experiment_runs/v103_source_watch_callbacks_stage.cjs'


def compile_watch(source, target):
    proc = subprocess.run(['node', str(MODULE)], input=json.dumps({'source': source, 'code': target}).encode(),
                          capture_output=True, cwd=PROJECT, timeout=45)
    if proc.returncode:
        raise AssertionError(proc.stderr.decode('utf8', 'replace')[:600])
    return json.loads(proc.stdout)


def fixture():
    source = '''<template><p>{{trace}}</p></template><script>module.exports={data(){return {rows:[],trace:''}},watch:{rows:{deep:true,handler(){this.remember()}}},methods:{remember(){this.trace=this.trace+'w'}}}</script>'''
    target = '''<template><p>{{trace}}</p></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[],trace:''}},remember(){this.data.set('trace',this.data.get('trace')+'w')}})</script>'''
    return source, target


class SourceWatchCallbacksTests(unittest.TestCase):
    def test_default_deep_watch_is_selected_by_shape_and_complete_transitive_body(self):
        source, target = fixture()
        result = compile_watch(source, target)
        self.assertTrue(result['eligible'], result.get('error'))
        self.assertEqual(result['owners'][0]['effect_methods'], ['remember'])
        self.assertEqual(result['owners'][0]['watchers'][0]['field'], 'rows')
        self.assertTrue(result['owners'][0]['watchers'][0]['deep'])
        self.assertFalse(result['source_scheduler_and_lifecycle_proven'])
        self.assertFalse(result['production_admission'])
        self.assertTrue(result['code_unchanged'])

    def test_mismatched_effect_and_unproven_lexical_capture_are_not_waived(self):
        source, target = fixture()
        self.assertFalse(compile_watch(source, target.replace("+'w'", "+'wrong'"))['eligible'])
        result = compile_watch(source.replace("this.remember()", "this.remember();unknownHelper()"), target)
        self.assertFalse(result['eligible'])
        self.assertIn('external_lexical_capture', result['owners'][0]['reviews'][0]['reason'])
        result = compile_watch(source.replace('<script>', '<script>const localStorage={};'), target)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['error'], 'source_watch_global_namespace_shadowed')

    def test_current_monitor_watch_and_task_form_registration_have_fresh_body_witnesses(self):
        result = compile_watch(*actual('MonitoringDashboard'))
        self.assertTrue(result['eligible'], result.get('error'))
        self.assertEqual(len(result['owners']), 8)
        self.assertEqual(result['owners'][0]['watchers'][0]['field'], 'settings')
        self.assertIn('refreshAllData', result['owners'][0]['effect_methods'])
        task = compile_watch(*actual('TaskManager'))
        self.assertTrue(task['eligible'], task.get('error'))
        self.assertEqual([row['field'] for row in task['owners'][0]['watchers']], ['tasks', 'settings'])
        self.assertIn('autoSync', task['owners'][0]['effect_methods'])
        self.assertEqual([(row['path'], row['field']) for row in task['removable_registrations']],
                         [('parent.components.task-form', 'task')])

    def test_dotted_paths_computed_watches_and_nondefault_options_are_not_mistaken_for_root_watches(self):
        source, target = fixture()
        for changed in [source.replace('watch:{rows:', "watch:{'rows.length':"),
                        source.replace('watch:{rows:', 'computed:{size(){return this.rows.length}},watch:{size:'),
                        source.replace('deep:true,handler', "deep:true,flush:'sync',handler")]:
            with self.subTest(source=changed[:80]):
                result = compile_watch(changed, target)
                self.assertFalse(result['eligible'])
                self.assertEqual(result['error'], 'source_watch_default_async_callback_shape_required')


if __name__ == '__main__':
    unittest.main()
