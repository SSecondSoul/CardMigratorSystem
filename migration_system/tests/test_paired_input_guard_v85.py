"""Align inputs only after checking observable native identity/escape risks."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT

STAGE=PROJECT.parent/'experiment_runs/v85_paired_input_guard_stage.cjs'


def inspect(source,code=None):
    return json.loads(subprocess.run(['node',str(STAGE)],input=json.dumps({'source':source,'code':code or source}),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=40).stdout)


def fixture(body,template='<p>{{value}}</p>'):
    return '<template>'+template+'</template><script>module.exports={data(){return {value:0}},methods:{read(){'+body+'}}}</script>'


class PairedInputGuardTests(unittest.TestCase):
    def test_native_date_values_and_random_draws_are_audited_without_rewriting_code(self):
        source=fixture('const d=new Date();d.setHours(0,0,0,0);return d.getTime()+Date.now()+Math.random()')
        result=inspect(source)
        self.assertTrue(result['eligible'],result['reviews'])
        self.assertTrue(result['needed']);self.assertTrue(result['uses_date']);self.assertTrue(result['uses_random'])
        self.assertFalse(result['original_code_rewritten'])
        self.assertFalse(result['production_admission'])

    def test_date_identity_prototypes_function_aliases_and_unknown_date_consumers_refuse_alignment(self):
        for body in ['return Date.name','const d=new Date();return d.constructor===Date',
                     'return Object.getPrototypeOf(new Date())','const d=new Date();return consume(d)',
                     'const D=Date;return new D()','return Math.random===saved',
                     'return window["Date"].now()','return Reflect.get(globalThis,"Date")',
                     'const Math={random:()=>1};return Math.random()',
                     'const d=new Date();return d[key]()','return new Date()',
                     'return Intl.DateTimeFormat().format()','return performance.now()',
                     'Math.random=()=>0;return Math.random()']:
            with self.subTest(body=body):self.assertFalse(inspect(fixture(body))['eligible'])

    def test_inline_and_outer_template_expressions_are_not_omitted_from_the_audit(self):
        self.assertFalse(inspect(fixture('return 1','<p>{{Date.name}}</p>'))['eligible'])
        source=fixture('return 1').replace('methods:{','components:{Row:{template:`<p>{{Date.name}}</p>`}},methods:{')
        self.assertFalse(inspect(source)['eligible'])
        safe=fixture('return 1','<p>{{Math.abs(value)}}</p>')
        self.assertTrue(inspect(safe)['eligible'])

    def test_no_temporal_calls_do_not_require_input_replacement(self):
        result=inspect(fixture('return 1'))
        self.assertTrue(result['eligible']);self.assertFalse(result['needed'])
        features=inspect(fixture("return 'Notification' in window && typeof window==='object' && Date.now()>0"))
        self.assertTrue(features['eligible'],features['reviews'])

    def test_date_formatter_parameters_need_closed_native_uses_and_an_unrebound_owner_method(self):
        source=fixture('const d=new Date();return this.label(d,7)').replace('methods:{',
            'methods:{label(date,days){return days<=7?date.getDate():date.toISOString()},')
        self.assertTrue(inspect(source)['eligible'],inspect(source)['reviews'])
        escaped=source.replace('date.getDate()','consume(date)')
        self.assertFalse(inspect(escaped)['eligible'])
        reassigned=source.replace('const d=new Date();','this.label=other;const d=new Date();')
        self.assertFalse(inspect(reassigned)['eligible'])
        indirect=source.replace('const d=new Date();','Object.assign(this,{label:other});const d=new Date();')
        self.assertFalse(inspect(indirect)['eligible'])

    def test_actual_three_residual_components_are_audited_not_selected_by_name(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201';rows=json.loads((root/'before/corpus.json').read_bytes())
        for name in ['analytics_dashboard','TaskManager','MonitoringDashboard']:
            row=next(row for row in rows if row['sample']['id']==name)
            source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
            code=(root/'full_known_corpus_gate_v81'/name/'candidate.san').read_text(encoding='utf8')
            result=inspect(source,code)
            self.assertNotIn('error',result,result.get('error'))
            self.assertTrue(result['eligible'],(name,result['reviews']))
            self.assertTrue(result['needed'])
            if name=='analytics_dashboard':
                self.assertIn('verified_target_inspection_projection',result)
                corrupted=code.replace('let alive=true,started=false,waiting=false',
                    'let alive=true,started=false,waiting=true',1)
                self.assertNotEqual(code,corrupted)
                refused=inspect(source,corrupted)
                self.assertFalse(refused['eligible'])
                self.assertIn('owned_runtime_projection_not_freshly_proven',{row['reason'] for row in refused['reviews']})


if __name__=='__main__':unittest.main()
