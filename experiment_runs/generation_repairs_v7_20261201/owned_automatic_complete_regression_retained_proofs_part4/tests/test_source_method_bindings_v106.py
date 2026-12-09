"""Bound native San business methods keep Vue callback receivers and identity."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual
import test_source_bound_owner_assembly_v102 as assembly_helpers
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

PLANNER = PROJECT.parent / 'experiment_runs/v106_source_method_bindings_stage.cjs'


def plan(source, target):
    proc = subprocess.run(['node', str(PLANNER)], input=json.dumps({'source': source, 'code': target}).encode(),
                          capture_output=True, cwd=PROJECT, timeout=45)
    if proc.returncode:
        raise AssertionError(proc.stderr.decode('utf8', 'replace')[:500])
    return json.loads(proc.stdout)


def fixture():
    source = '''<template><main><button class="resize" @click="send">resize</button><p>{{width}}|{{calls}}</p></main></template><script>
module.exports={data(){return {width:0,calls:0}},mounted(){this.measure();window.addEventListener('resize',this.measure)},beforeUnmount(){window.removeEventListener('resize',this.measure)},methods:{measure(){this.width=window.innerWidth;this.calls=this.calls+1},send(){window.dispatchEvent(new Event('resize'))}}}</script>'''
    target = '''<template><main><button class="resize" on-click="send">resize</button><p>{{width}}|{{calls}}</p></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {width:0,calls:0}},attached(){this.measure();window.addEventListener('resize',this.measure)},disposed(){window.removeEventListener('resize',this.measure)},measure(){this.data.set('width',window.innerWidth);this.data.set('calls',this.data.get('calls')+1)},send(){window.dispatchEvent(new Event('resize'))}})</script>'''
    return source, target


def evaluate(source, target, actions):
    settings = load_settings(project_root=PROJECT, environ={})
    return BrowserEvaluator(settings, profile(settings)).evaluate(source, target, {}, actions)


class SourceMethodBindingsTests(unittest.TestCase):
    def test_callbacks_installed_on_window_keep_the_component_receiver(self):
        source, target = fixture()
        raw, proposal = assembly_helpers.SourceBoundOwnerAssemblyTests().check(source, target, [
            {'name': 'first-native-resize', 'type': 'click', 'selector': '.resize'},
            {'name': 'second-native-resize', 'type': 'click', 'selector': '.resize'}])
        self.assertIn('|3', str(raw['san']['snapshots'][-1]['dom']))
        self.assertEqual(proposal['owners'][0]['source_bound_methods'], ['measure', 'send'])

    def test_unbound_old_behavior_is_a_real_native_error_negative_control(self):
        source, target = fixture()
        proposal = assembly_helpers.assemble(source, target)
        self.assertTrue(proposal['eligible'], proposal.get('error'))
        broken = proposal['code'].replace('original.bind(component)', 'original')
        self.assertTrue(broken != proposal['code'])
        raw = evaluate(source, broken, [{'name': 'unbound-native-resize', 'type': 'click', 'selector': '.resize'}])
        self.assertEqual(raw['vue']['errors'], [])
        self.assertTrue(raw['san']['errors'])

    def test_actual_methods_are_complete_body_and_capture_bound_without_name_whitelists(self):
        for sample, owners in [('TaskManager', 6), ('MonitoringDashboard', 8)]:
            with self.subTest(sample=sample):
                result = plan(*actual(sample))
                self.assertTrue(result['eligible'], result.get('error'))
                self.assertEqual(len(result['owners']), owners)
                self.assertFalse(result['source_lifecycle_order_or_cleanup_proven'])
                if sample == 'MonitoringDashboard':
                    chart = next(row for row in result['owners'] if row['path'] == 'parent.components.real-time-chart')
                    self.assertIn('updateWidth', [row['target_method'] for row in chart['methods']])

    def test_unmatched_methods_lexical_capture_and_native_namespace_collisions_are_not_bound(self):
        source, target = fixture()
        self.assertFalse(plan(source, target.replace("this.data.get('calls')+1", "this.data.get('calls')+2"))['eligible'])
        self.assertFalse(plan(source.replace('window.innerWidth', 'hiddenWidth'), target.replace('window.innerWidth', 'hiddenWidth'))['eligible'])
        self.assertFalse(plan(source.replace('measure', '_update'), target.replace('measure', '_update'))['eligible'])

    def test_child_mounted_effects_and_listener_removal_follow_visible_source_lifetime(self):
        source = '''<template><main><button class="resize" @click="send">resize</button><button class="hide" @click="hide">hide</button><p>{{trace}}</p><row-view v-if="visible" @measure="record"/></main></template><script>
const Row={data(){return {width:0}},mounted(){this.measure();window.addEventListener('resize',this.measure)},beforeUnmount(){window.removeEventListener('resize',this.measure)},methods:{measure(){this.width=window.innerWidth;this.$emit('measure',this.width)}},template:`<section>{{width}}</section>`};
module.exports={components:{'row-view':Row},data(){return {trace:0,visible:true}},methods:{record(value){this.trace=this.trace+1},send(){window.dispatchEvent(new Event('resize'))},hide(){this.visible=false}}}</script>'''
        target = '''<template><main><button class="resize" on-click="send">resize</button><button class="hide" on-click="hide">hide</button><p>{{trace}}</p><row-view s-if="visible" on-measure="record"/></main></template><script>
const san=require('san'),Row=san.defineComponent({initData(){return {width:0}},attached(){this.measure();window.addEventListener('resize',this.measure)},disposed(){window.removeEventListener('resize',this.measure)},measure(){this.data.set('width',window.innerWidth);this.fire('measure',this.data.get('width'))},template:`<section>{{width}}</section>`});
module.exports=san.defineComponent({components:{'row-view':Row},initData(){return {trace:0,visible:true}},record(value){this.data.set('trace',this.data.get('trace')+1)},send(){window.dispatchEvent(new Event('resize'))},hide(){this.data.set('visible',false)}})</script>'''
        raw, _ = assembly_helpers.SourceBoundOwnerAssemblyTests().check(source, target, [
            {'name': 'mounted-listener', 'type': 'click', 'selector': '.resize'},
            {'name': 'dispose-child', 'type': 'click', 'selector': '.hide'},
            {'name': 'disposed-listener-is-removed', 'type': 'click', 'selector': '.resize'}])
        self.assertIn('#text:2', str(raw['san']['snapshots'][-1]['dom']))


if __name__ == '__main__':
    unittest.main()
