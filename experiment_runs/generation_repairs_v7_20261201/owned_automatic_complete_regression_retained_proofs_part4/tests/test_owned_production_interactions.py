"""Native browser actions on the packaged, source-verified repair proposal."""
from functools import lru_cache
import unittest
from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.stages.normalization import normalize_proposal
from hashlib import sha256
import test_source_method_bindings_v106 as binding_fixtures


@lru_cache(maxsize=4)
def proposal(source,target):
    settings=load_settings(project_root=PROJECT,environ={})
    browser=BrowserEvaluator(settings,profile(settings))
    ssm=SSMExtractor(settings.repository_root).extract(source.encode(),'OwnerProbe.vue',sha256(source.encode()).hexdigest())['ssm']
    result=normalize_proposal(settings,legacy_stage,browser,source,target,ssm,{},prefer_runtime_recovery=False)
    if 'restored_source_bound_native_identity_owners' not in result['changes']:raise AssertionError('packaged owner proposal required')
    return result['code']


class OwnedProductionInteractionTests(unittest.TestCase):
    def check(self,source,target,actions):
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,proposal(source,target),{},actions)
        for side in ('vue','san'):
            self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
            self.assertEqual(len(raw[side]['snapshots']),len(actions)+1)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
            controls=lambda row:[(p['path'],p['value'],p['checked'],p['selected_values'])
                for p in row['styles'] if p['tag'] in ('input','textarea','select')]
            self.assertEqual(controls(a),controls(b),a['name'])
        return raw

    def test_actual_task_toggle_selected_record_and_comment(self):
        self.check(*actual('TaskManager'),[
            {'name':'toggle-first-task','type':'click','selector':'.task-item .task-checkbox'},
            {'name':'select-first-task','type':'click','selector':'.task-item .task-content'},
            {'name':'type-comment','type':'input','selector':'.comment-input input','value':'owner-production-probe'},
            {'name':'send-comment','type':'click','selector':'.comment-input button'}])

    def test_actual_task_settings_and_new_form_keep_native_model_values(self):
        raw=self.check(*actual('TaskManager'),[
            {'name':'open-settings','type':'click','selector':'.header-actions button[title="设置"]'},
            {'name':'change-view','type':'select','selector':'.settings-panel select','value':'board'},
            {'name':'close-settings','type':'click','selector':'.modal-header .close-btn'},
            {'name':'new-task','type':'click','selector':'.primary-btn'},
            {'name':'task-description','type':'input','selector':'.task-form textarea','value':'plain-description-probe'},
            {'name':'close-new-task','type':'click','selector':'.modal-header .close-btn'}])
        self.assertEqual([p['value'] for p in raw['san']['snapshots'][5]['styles'] if p['tag']=='textarea'],
            ['plain-description-probe'])

    def test_actual_monitoring_acknowledge_and_resolve_alerts(self):
        self.check(*actual('MonitoringDashboard'),[
            {'name':'acknowledge-first-alert','type':'click','selector':'.alert-list .alert-btn:not(.resolve)'},
            {'name':'resolve-first-alert','type':'click','selector':'.alert-list .alert-btn.resolve'}])

    def test_receiver_binding_survives_real_window_callbacks(self):
        source,target=binding_fixtures.fixture()
        source=source.replace('methods:{','watch:{width(){}},methods:{')
        raw=self.check(source,target,[{'name':'native-resize','type':'click','selector':'.resize'}])
        self.assertIn('|2',str(raw['san']['snapshots'][-1]['dom']))


if __name__=='__main__':unittest.main()
