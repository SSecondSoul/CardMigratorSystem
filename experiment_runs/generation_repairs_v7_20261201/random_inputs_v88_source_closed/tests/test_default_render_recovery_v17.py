"""A pure missing-default repair may reveal, not introduce, an old wrapper defect."""
from copy import deepcopy
from hashlib import sha256
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import SSMExtractor
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.evaluation import assess,candidate_decision

SOURCE='''<template><main><label v-for="item in choices" :key="item.id"><input type="checkbox" :value="item.id">{{item.label}}</label><button>save</button></main></template><script>export default {props:{choices:{type:Array,default:()=>[{id:'a',label:'A'},{id:'b',label:'B'}]}}}</script><style></style>'''
TARGET='''<template><main><div><label s-for="item in choices trackby item.id"><input type="checkbox" value="{{item.id}}">{{item.label}}</label><button>save</button></div></main></template><script>const san=require('san');const DataTypes=san.DataTypes;module.exports=san.defineComponent({dataTypes:{choices:DataTypes.array},initData(){return {}}})</script><style></style>'''
THRESHOLDS={'structure':.95,'ui':.95,'pixel_difference':.05}


class DefaultRenderRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings=load_settings(project_root=PROJECT,environ={})
        cls.ssm=SSMExtractor(PROJECT/'engine').extract(SOURCE.encode(),'DefaultChoices.vue',sha256(SOURCE.encode()).hexdigest())['ssm']
        cls.candidate=legacy_stage(PROJECT/'engine','prop_defaults',source=SOURCE,code=TARGET,ssm=cls.ssm)['code']
        cls.observed=[]
        for code in (TARGET,cls.candidate):
            static=legacy_stage(PROJECT/'engine','validate',source=SOURCE,code=code,ssm=cls.ssm)
            browser=BrowserEvaluator(cls.settings,profile(cls.settings)).evaluate(SOURCE,code,{},[])
            cls.observed.append(assess(static,browser,[],THRESHOLDS,cls.ssm))

    def test_compile_success_does_not_hide_source_default_render_recovery(self):
        before,after=self.observed
        self.assertEqual(before['dimensions']['compile_runtime'],'pass')
        self.assertEqual(after['dimensions']['compile_runtime'],'pass')
        self.assertIn('missing_prop_defaults',{d['code'] for d in before['diagnostics']})
        self.assertNotIn('missing_prop_defaults',{d['code'] for d in after['diagnostics']})
        self.assertTrue(after['initial_control_state']['values_equal_in_order'])
        self.assertFalse(after['initial_control_state']['equal'])
        self.assertTrue(candidate_decision(before,after)['accepted'],candidate_decision(before,after))
        self.assertFalse(after['passed'])
        self.assertEqual(after['dimensions']['structure'],'fail')

    def test_unknown_changed_or_extra_edit_witnesses_never_gain_refinement(self):
        before,after=self.observed
        for tamper in ('source','runtime','code','extra','missing','source_blocked'):
            a,b=deepcopy(before),deepcopy(after)
            if tamper=='source':b['default_recovery_binding']['input_sha256']='different'
            if tamper=='runtime':b['default_recovery_binding']['runtime_sha256']='different'
            if tamper=='code':b['default_recovery_binding']['code_sha256']='different'
            if tamper=='extra':a['default_recovery_binding']['changes'].append('unproved_template_rewrite')
            if tamper=='missing':a.pop('default_recovery_binding')
            if tamper=='source_blocked':b['source_blocked']=True
            with self.subTest(tamper=tamper):self.assertFalse(candidate_decision(a,b)['accepted'])

    def test_the_existing_wrapper_defect_remains_in_the_report(self):
        _,after=self.observed
        codes={d['code'] for d in after['diagnostics']}
        self.assertIn('rendered_control_position_mismatch',codes)
        self.assertIn('rendered_dom_mismatch',codes)
        self.assertLess(after['dom_ted']['similarity'],THRESHOLDS['structure'])


if __name__=='__main__':unittest.main()
