"""Post-render mounted hooks must compose with parent renders and watchers."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
import test_source_bound_owner_assembly_v102 as helpers
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

MODULE = PROJECT.parent / 'experiment_runs/v107_source_mounted_stage.cjs'


def fixture(fault=False, quiet_parent=False):
    fail = 'throw Error("MOUNTED_FAULT")' if fault else ''
    source = '''<template><main><p>{{trace}}</p><b>{{log}}|{{observed}}</b><row-view @record="record"/></main></template><script>
const Row={data(){return {n:0}},mounted(){this.$emit('record','C');''' + fail + '''},template:`<section>{{n}}</section>`};
module.exports={components:{'row-view':Row},data(){return {trace:'',log:'',observed:'unset'}},watch:{trace(){this.log=this.log+'W'}},mounted(){this.log=this.log+'P';this.observed=this.$el.querySelector('p').textContent},methods:{record(value){this.trace=this.trace+value}}}</script>'''
    target = '''<template><main><p>{{trace}}</p><b>{{log}}|{{observed}}</b><row-view on-record="record"/></main></template><script>
const san=require('san'),Row=san.defineComponent({initData(){return {n:0}},attached(){this.fire('record','C');''' + fail + '''},template:`<section>{{n}}</section>`});
module.exports=san.defineComponent({components:{'row-view':Row},initData(){return {trace:'',log:'',observed:'unset'}},attached(){this.data.set('log',this.data.get('log')+'P');this.data.set('observed',this.el.querySelector('p').textContent)},record(value){this.data.set('trace',this.data.get('trace')+value)}})</script>'''
    if quiet_parent:
        source = source.replace("watch:{trace(){this.log=this.log+'W'}},mounted(){this.log=this.log+'P';this.observed=this.$el.querySelector('p').textContent},", '')
        target = target.replace("attached(){this.data.set('log',this.data.get('log')+'P');this.data.set('observed',this.el.querySelector('p').textContent)},", '')
    return source, target


def evaluate(source, target):
    settings = load_settings(project_root=PROJECT, environ={})
    return BrowserEvaluator(settings, profile(settings)).evaluate(source, target, {}, [])


class SourceMountedTests(unittest.TestCase):
    def test_child_then_parent_mounted_precedes_parent_watch_and_rerender(self):
        source, target = fixture()
        raw, proposal = helpers.SourceBoundOwnerAssemblyTests().check(source, target, [])
        self.assertIn('#text:PW|', str(raw['san']['snapshots'][0]['dom']))
        self.assertTrue(all(owner['source_mounted_post_render'] for owner in proposal['owners']))

    def test_old_synchronous_native_hook_is_not_an_equivalent_substitute(self):
        source, target = fixture(quiet_parent=True)
        proposal = helpers.assemble(source, target)
        self.assertTrue(proposal['eligible'], proposal.get('error'))
        before = 'holder.controller.owner.post(()=>{if(!component.lifeCycle.disposed)run()})'
        after = 'if(!component.lifeCycle.disposed)run()'
        self.assertIn(before, proposal['code'])
        raw = evaluate(source, proposal['code'].replace(before, after))
        self.assertEqual(raw['vue']['errors'], [])
        self.assertTrue(raw['san']['errors'] or compare_dom(raw['vue']['snapshots'][0]['dom'], raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'] > 0)

    def test_thrown_child_mounted_does_not_silently_execute_remaining_parent_hook(self):
        source, target = fixture(fault=True)
        proposal = helpers.assemble(source, target)
        self.assertTrue(proposal['eligible'], proposal.get('error'))
        raw = evaluate(source, proposal['code'])
        for side in ('vue', 'san'):
            self.assertEqual(len(raw[side]['errors']), 1, raw[side]['errors'])
            self.assertIn('MOUNTED_FAULT', raw[side]['errors'][0])
        self.assertEqual(compare_dom(raw['vue']['snapshots'][0]['dom'], raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'], 0)

    def test_changed_or_unmatched_target_attached_body_is_not_moved_as_source_mounted(self):
        source, target = fixture()
        for changed in [target.replace("+'P'", "+'wrong'"), target.replace("this.fire('record','C')", "this.fire('record','wrong')")]:
            proc = subprocess.run(['node', str(MODULE)], input=json.dumps({'source': source, 'code': changed}).encode(),
                                  capture_output=True, cwd=PROJECT, timeout=30)
            result = json.loads(proc.stdout)
            self.assertFalse(result['eligible'])
            self.assertEqual(result['error'], 'source_mounted_complete_body_mismatch')


if __name__ == '__main__':
    unittest.main()
