"""Production paired RNG, native Date/timers, strict raw negative controls."""
from copy import deepcopy
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.stages.evaluation import candidate_decision
from test_seed_epoch_inputs_v72 import SOURCE, TARGET


def plan(source, code, seed=123456789):
    program = """const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const p=JSON.parse(fs.readFileSync(0,'utf8'));(async()=>{
const m=await import(require('url').pathToFileURL(process.argv[1]));
process.stdout.write(JSON.stringify(m.randomInputPlan(p.source,p.code,
createRequire(path.join(process.argv[2],'engine/package.json')),p.request)))})()"""
    request = {'policy': 'paired_rng_native_time_v1', 'seed': seed}
    proc = subprocess.run(['node', '-e', program, str(PROJECT/'browser/random-inputs.mjs'), str(PROJECT)],
        input=json.dumps(dict(source=source,code=code,request=request)),
        capture_output=True, text=True, encoding='utf8', check=True, timeout=30)
    return json.loads(proc.stdout)


def evaluate(source=SOURCE, code=TARGET, actions=None):
    settings = load_settings(project_root=PROJECT,environ={})
    return BrowserEvaluator(settings, profile(settings)).evaluate(source, code, {}, actions or [])


class RandomInputPolicyTests(unittest.TestCase):
    def test_direct_rng_uses_source_bound_seed_but_does_not_change_component_bytes(self):
        observed=plan(SOURCE,TARGET)
        self.assertEqual(observed['mode'],'paired',observed)
        self.assertEqual(observed['seed'],123456789)
        self.assertTrue(observed['native_date_untouched'])
        self.assertFalse(observed['source_or_target_rewritten'])

    def test_alias_reflection_mutation_and_inline_template_escapes_keep_native_inputs(self):
        for expression in ['Math.random','Math["random"]()',
            '(Math.random=()=>1,Math.random())','window["Math"].random()',
            'Reflect.get(globalThis,"Math").random()','new Function("return Math.random()")()',
            'window.document.defaultView.Math.random()','window.parent.Math.random()']:
            with self.subTest(expression=expression):
                value=plan(SOURCE.replace('Math.random()',expression),TARGET)
                self.assertEqual(value['mode'],'native',value)
                self.assertTrue(value['reasons'])
        escaped=SOURCE.replace('{{value}}','{{Math.random.name}}')
        self.assertEqual(plan(escaped,TARGET)['mode'],'native')
        inline=SOURCE.replace('methods:{','components:{Row:{template:`<p>{{Math.random.name}}</p>`}},methods:{')
        self.assertEqual(plan(inline,TARGET)['mode'],'native')

    def test_native_date_identity_need_not_disable_paired_rng(self):
        source=SOURCE.replace('trusted:false','trusted:false,dateIdentity:new Date().constructor===Date,prototypeIdentity:Date.prototype.constructor===Date')
        target=TARGET.replace('trusted:false','trusted:false,dateIdentity:new Date().constructor===Date,prototypeIdentity:Date.prototype.constructor===Date')
        self.assertEqual(plan(source,target)['mode'],'paired')
        raw=evaluate(source,target)
        self.assertEqual(raw['comparison_runtime_inputs']['mode'],'paired')
        for side in ('vue','san'):
            self.assertFalse(raw[side]['errors'])
            clock=raw[side]['runtime_inputs']
            self.assertTrue(clock['native_date_untouched'])
            self.assertGreater(clock['native_clock_end_ms']-clock['native_clock_start_ms'],100)

    def test_spurious_target_random_calls_cannot_change_the_source_input_policy(self):
        source=SOURCE.replace('Math.random()','0.25')
        self.assertEqual(plan(source,TARGET)['mode'],'native')
        self.assertEqual(plan(source,TARGET.replace('Math.random()','0.25'))['mode'],'native')

    def test_native_timers_real_click_and_raw_dom_are_preserved(self):
        raw=evaluate(actions=[{'name':'draw','type':'click','selector':'button'}])
        for side in ('vue','san'):
            self.assertFalse(raw[side]['errors'])
            self.assertIn('|true|true',str(raw[side]['snapshots'][-1]['dom']))
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_extra_random_call_and_wrong_timer_update_remain_visible(self):
        for code in [TARGET.replace('value:Math.random()','value:(Math.random(),Math.random())'),
                TARGET.replace("this.data.set('state','ready')","this.data.set('state','broken')")]:
            raw=evaluate(code=code)
            self.assertGreater(compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric']['distance'],0)

    def test_declared_initial_wait_covers_the_800ms_loading_boundary(self):
        source=SOURCE.replace(',100)',',800)')
        target=TARGET.replace(',100)',',800)')
        raw=evaluate(source,target)
        self.assertEqual(raw['comparison_runtime_inputs']['effective_initial_settle_ms'],1500)
        for side in ('vue','san'):
            self.assertIn('ready|true',str(raw[side]['snapshots'][0]['dom']))

    def test_repair_cannot_change_seed_or_evaluation_mode_to_gain_acceptance(self):
        previous={'dimensions':{'static':'fail'},'diagnostics':[{'code':'old'}],
            'evaluation_input_binding':{'policy':'paired_rng_native_time_v1','mode':'paired',
                'seed':123,'source_sha256':'a'*64,'effective_initial_settle_ms':1500}}
        for key,value in [('seed',456),('mode','native'),('effective_initial_settle_ms',500),
                          ('source_sha256','b'*64),('policy','another')]:
            candidate=deepcopy(previous);candidate['evaluation_input_binding'][key]=value
            self.assertEqual(candidate_decision(previous,candidate)['reason'],'evaluation_input_policy_changed')
        candidate=deepcopy(previous);candidate.pop('evaluation_input_binding')
        self.assertEqual(candidate_decision(previous,candidate)['reason'],'evaluation_input_policy_changed')

    def test_actual_analytics_is_not_selected_by_component_name(self):
        base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        rows=json.loads((base/'before/corpus.json').read_bytes())
        row=next(r for r in rows if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_bytes().decode('utf8')
        target=(base/'full_known_corpus_gate_v81/analytics_dashboard/candidate.san').read_bytes().decode('utf8')
        result=plan(source,target)
        self.assertEqual(result['mode'],'paired',result)

    def test_syntax_only_parent_has_no_browser_inputs_to_compare(self):
        from card_migration_system.stages.syntax import failed_syntax
        previous=failed_syntax({'status':'fail','diagnostics':[{'code':'target_script_syntax_error'}]},'a'*64)
        candidate=deepcopy(previous)
        candidate.update(syntax={'status':'pass'},source_blocked=False,passed=False,
            evaluation_input_binding={'policy':'paired_rng_native_time_v1','mode':'native',
                'seed':None,'source_sha256':'a'*64,'effective_initial_settle_ms':1500})
        candidate['dimensions'].update(compile_runtime='pass',source_baseline='pass')
        result=candidate_decision(previous,candidate)
        self.assertTrue(result['accepted'],result)
        self.assertEqual(result['reason'],'syntax_unblocked_semantic_checks')
        self.assertFalse(result['migration_passed'])


if __name__=='__main__':unittest.main()
