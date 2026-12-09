"""The standalone production normalizer preserves native callback receivers."""
import unittest
import json
import subprocess
from test_modular_system import PROJECT
import test_source_method_bindings_v106 as fixtures
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.stages.evaluation import assess


def edits(source, code):
    script = '''const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const m=await import(require('url').pathToFileURL(p.module));
process.stdout.write(JSON.stringify(m.sourceMethodReceiverEdits(p.source,p.code,require)));})()'''
    proc = subprocess.run(['node','-e',script], input=json.dumps(dict(source=source,code=code,
        module=str(PROJECT/'browser/source-method-receivers.mjs'))).encode(),
        capture_output=True, check=True, cwd=PROJECT/'engine', timeout=30)
    return json.loads(proc.stdout)


class NativeMethodReceiverTests(unittest.TestCase):
    def setUp(self):
        settings = load_settings(project_root=PROJECT,environ={})
        self.browser = BrowserEvaluator(settings,profile(settings))

    def test_production_dispatch_repairs_resize_and_retains_raw_old_error(self):
        source, target = fixtures.fixture()
        actions = [{'name':'resize-one','type':'click','selector':'.resize'},
                   {'name':'resize-two','type':'click','selector':'.resize'}]
        broken = self.browser.evaluate(source,target,{},actions)
        self.assertTrue(broken['san']['errors'])
        proposal = self.browser.syntax(source,target,normalize=True)
        self.assertIn('source_native_method_receivers_v1',str(proposal['changes']))
        self.assertIn('this.measure=this.measure.bind(this)',proposal['code'])
        raw = self.browser.evaluate(source,proposal['code'],{},actions)
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)
        self.assertIn('|3',str(raw['san']['snapshots'][-1]['dom']))
        self.assertEqual(self.browser.syntax(source,proposal['code'],normalize=True)['code'],proposal['code'])

    def test_unknown_captures_changed_bodies_collisions_and_existing_hooks_are_not_overwritten(self):
        source, target = fixtures.fixture()
        changed = target.replace("this.data.get('calls')+1","this.data.get('calls')+2")
        self.assertNotIn('this.measure=',str(edits(source,changed)))
        self.assertNotIn('this.measure=',str(edits(source.replace('window.innerWidth','secret'),
            target.replace('window.innerWidth','secret'))))
        self.assertEqual(edits(source.replace('measure','_update').replace('send','data'),
            target.replace('measure','_update').replace('send','data')),[])
        existing = target.replace('initData(){','compiled(){this.marker=1},initData(){')
        self.assertEqual(edits(source,existing),[])

    def test_unbound_callback_is_reported_even_before_the_user_resizes(self):
        source,target=fixtures.fixture()
        raw=self.browser.evaluate(source,target,{},[])
        self.assertEqual(raw['san']['errors'],[])
        assessment=assess({'validation_passed':True,'validation_errors':[]},raw,[],
            {'structure':.95,'ui':.95,'pixel_difference':.05})
        self.assertEqual(assessment['dimensions']['compile_runtime'],'pass')
        self.assertEqual(assessment['dimensions']['static'],'fail')
        self.assertIn('source_method_receiver_not_bound',[d['code'] for d in assessment['diagnostics']])
        code=self.browser.syntax(source,target,normalize=True)['code']
        self.assertEqual(self.browser.evaluate(source,code,{},[])['source_method_receiver_findings'],[])

    def test_direct_calls_do_not_add_receiver_assignments_to_other_rule_artifacts(self):
        source,target=fixtures.fixture()
        source=source.replace("window.addEventListener('resize',this.measure)","this.measure()")
        source=source.replace("window.removeEventListener('resize',this.measure)","this.measure()")
        self.assertEqual(edits(source,target),[])

    def test_registered_child_and_el_alias_are_repaired_without_changing_export_or_body(self):
        source = '''<template><main><plot-view/></main></template><script>
const Plot={data(){return {width:0}},mounted(){window.addEventListener('resize',this.measure)},methods:{measure(){if(this.$el){this.width=this.$el.clientWidth}}},template:`<p>{{width}}</p>`};
module.exports={components:{'plot-view':Plot}}</script>'''
        target = '''<template><main><plot-view/></main></template><script>
const san=require('san'),Plot=san.defineComponent({initData(){return {width:0}},attached(){window.addEventListener('resize',this.measure)},measure(){if(this.el){this.data.set('width',this.el.clientWidth)}},template:`<p>{{width}}</p>`});module.exports=san.defineComponent({components:{'plot-view':Plot}})</script>'''
        result = edits(source,target)
        self.assertEqual(len(result),1)
        self.assertIn('this.measure=this.measure.bind(this)',result[0]['replacement'])
        self.assertEqual(target[result[0]['start']-1],'{')


if __name__ == '__main__':
    unittest.main()
