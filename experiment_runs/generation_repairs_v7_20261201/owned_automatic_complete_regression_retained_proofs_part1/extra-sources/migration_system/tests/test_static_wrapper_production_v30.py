"""Physical Source DOM restoration must precede existing native-event proofs."""
import json
import unittest
from hashlib import sha256
from unittest.mock import patch
import test_static_wrapper_staging_v30 as controls
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.stages.normalization import normalize_proposal


class StaticWrapperProductionControls(controls.StaticWrapperStageTests):
    @classmethod
    def setUpClass(cls):
        cls.path=patch.object(controls,'STAGE',PROJECT/'browser/source-static-wrapper.mjs')
        cls.path.start()

    @classmethod
    def tearDownClass(cls):cls.path.stop()


class StaticWrapperProductionDispatch(unittest.TestCase):
    def normalize(self,source,code):
        settings=load_settings(project_root=PROJECT,environ={})
        ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'Overlay.vue',sha256(source.encode()).hexdigest())['ssm']
        result=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,profile(settings)),
            source,code,ssm,{'dimensions':{},'diagnostics':[]},prefer_runtime_recovery=False)
        return settings,ssm,result

    def test_restored_shape_reenables_existing_self_click_guard_and_real_browser_behavior(self):
        source='''<template><main><section class="modal-overlay" v-if="show" @click.self="show=false"><div class="content"><h3 class="title">Title</h3><p>Body</p></div></section></main></template><script>module.exports={data(){return {show:true}}}</script>'''
        code='''<template><main><section class="modal-overlay" s-if="show" on-click="show=false"><div class="content"><div class="header"><h3 class="title">Title</h3></div><p>Body</p></div></section></main></template><script>const san=require('san');module.exports=san.defineComponent({initData(){return {show:true}}})</script>'''
        settings,ssm,result=self.normalize(source,code)
        self.assertIn('source_exact_static_subtree_wrapper_v30',str(result['changes']))
        self.assertNotIn('on-click="show=false"',result['code'])
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        errors={e['code'] for e in checked['validation_errors']}
        self.assertFalse(errors & {'dom_child_order_mismatch','missing_self_click_guard','invalid_san_event_handler_syntax'},errors)
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,result['code'],{},[
            {'name':'inner-heading-keeps-overlay','type':'click','selector':'.title'},
            {'name':'overlay-self-closes','type':'click','selector':'.modal-overlay'}])
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[])
            self.assertEqual(len(raw[side]['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])

    def test_real_generated_monitoring_overlay_no_longer_loses_native_self_proof(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='MonitoringDashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        code=(root/'frontend_v28_remaining_three/MonitoringDashboard/candidate.san').read_text(encoding='utf-8')
        settings,ssm,result=self.normalize(source,code)
        self.assertIn('source_exact_static_subtree_wrapper_v30',str(result['changes']))
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        errors={e['code'] for e in checked['validation_errors']}
        self.assertFalse(errors & {'dom_child_order_mismatch','missing_self_click_guard','invalid_san_event_handler_syntax'},errors)
        # Existing watcher and record mutation failures are not waived.
        self.assertIn('nested_state_mutation',errors)
        self.assertIn('missing_watch_migration',errors)


if __name__=='__main__':unittest.main()
