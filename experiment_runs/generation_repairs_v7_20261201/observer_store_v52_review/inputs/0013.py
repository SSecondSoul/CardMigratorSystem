"""Source-matched misplaced default primitive watchers; staged, no waiver."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.adapters.legacy_checks import legacy_stage

STAGE=PROJECT.parent/'experiment_runs/v43_primitive_watch_registration_stage.mjs'
SOURCE='''<template><main><button class="reverse" @click="reverse">reverse</button><button class="bounce" @click="bounce">bounce</button><p>{{a}}|{{b}}|{{eventText}}</p></main></template><script>
module.exports={data(){return {a:false,b:false,events:[]}},computed:{eventText(){return this.events.join('|')}},
watch:{a(value,old){this.record('a',value,old)},b(value,old){this.record('b',value,old)}},methods:{
reverse(){this.b=!this.b;this.a=!this.a},bounce(){this.a=!this.a;this.a=!this.a},
record(name,value,old){this.events=[...this.events,name+':'+old+'>'+value]}}}</script>'''
TARGET='''<template><main><button class="reverse" on-click="reverse">reverse</button><button class="bounce" on-click="bounce">bounce</button><p>{{a}}|{{b}}|{{eventText}}</p></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {a:false,b:false,events:[]}},computed:{eventText(){return this.data.get('events').join('|')}},
watch(){this.watch('a',(value,old)=>{this.record('a',value,old)},{immediate:false});this.watch('b',(value,old)=>{this.record('b',value,old)},{immediate:false})},
reverse(){this.data.set('b',!this.data.get('b'));this.data.set('a',!this.data.get('a'))},bounce(){this.data.set('a',!this.data.get('a'));this.data.set('a',!this.data.get('a'))},
record(name,value,old){this.data.set('events',[...this.data.get('events'),name+':'+old+'>'+value])}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),plan=api.primitiveWatchPlan(p.source,p.code,require);let code=p.code;
for(const e of [...plan.edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({...plan,code}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    p=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(source=source,code=code,stage=str(STAGE))),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class PrimitiveWatchRegistrationStageTests(unittest.TestCase):
    def test_complete_callbacks_and_source_writers_are_required_before_relocation(self):
        result=propose(SOURCE,TARGET)
        self.assertTrue(result['eligible'],result.get('reason'))
        self.assertFalse(result['production_admission'])
        self.assertEqual(result['proofs'][0]['effect_methods'],['record'])
        self.assertFalse(result['proofs'][0]['source_error_render_abort_equivalence_proven'])
        self.assertNotIn('watch(){',result['code'])
        self.assertIn("record(name,value,old){this.data.set('events'",result['code'])

    def test_actual_frozen_primitive_parameter_callbacks_use_the_same_rule(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'full_known_corpus_gate_v38/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertTrue(result['eligible'],result.get('reason'))
        self.assertEqual(result['proofs'][0]['fields'],['isDarkMode','isCompactView'])
        self.assertEqual(result['proofs'][0]['effect_methods'],['addEventToHistory'])

    def test_fresh_existing_validator_removes_only_actual_registration_failure(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'full_known_corpus_gate_v38/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        ssm=json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        result=propose(source,code)
        self.assertTrue(result['eligible'],result.get('reason'))
        settings=load_settings(project_root=PROJECT,environ={})
        checked=legacy_stage(settings.repository_root,'validate',source=source,code=result['code'],ssm=ssm)
        codes={e['code'] for e in checked['validation_errors']}
        self.assertNotIn('watch_registration_not_in_lifecycle',codes)
        self.assertNotIn('missing_watch_migration',codes)
        self.assertIn('nested_state_mutation',codes)

    def test_changed_effect_missing_registration_options_and_unknown_values_are_refused(self):
        cases=[
            (SOURCE,TARGET.replace("this.record('a',value,old)","this.record('a',old,value)")),
            (SOURCE,TARGET.replace("name+':'+old+'>'+value","name+':changed'")),
            (SOURCE,TARGET.replace('immediate:false','immediate:true')),
            (SOURCE.replace('this.a=!this.a','this.a={}'),TARGET),
            (SOURCE,TARGET.replace("this.data.set('a',!this.data.get('a'))","this.data.set('a',{})")),
            (SOURCE,TARGET.replace("this.watch('b',(value,old)=>{this.record('b',value,old)},{immediate:false})",'')),
            (SOURCE,TARGET.replace("const san=require('san');","const Promise={};const san=require('san');")),
        ]
        for source,code in cases:
            with self.subTest(code=code[:40]):self.assertFalse(propose(source,code)['eligible'])

    def test_real_source_enqueue_order_previous_values_and_same_turn_bounce_match(self):
        result=propose(SOURCE,TARGET)
        self.assertTrue(result['eligible'],result.get('reason'))
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,result['code'],{},[
            {'name':'enqueue-b-before-a','type':'click','selector':'.reverse'},
            {'name':'same-turn-bounce','type':'click','selector':'.bounce'},
            {'name':'second-enqueue','type':'click','selector':'.reverse'},
        ])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),4)
        self.assertEqual(len(raw['san']['snapshots']),4)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('b:false>true|a:false>true',str(raw['san']['snapshots'][1]['dom']))

    def test_instance_alias_phase_writer_and_watch_reentry_are_not_primitive_proofs(self):
        cases=[
            (SOURCE.replace('methods:{','methods:{leak(){const alias=this;alias.a={}},'),TARGET),
            (SOURCE.replace('methods:{','methods:{leak(){Object.assign(this,{a:{}})},'),TARGET),
            (SOURCE.replace('methods:{','mounted(){this.a={}},methods:{'),TARGET),
            (SOURCE.replace("this.record('a',value,old)","this.record('a',value,old);this.reverse()"),
             TARGET.replace("this.record('a',value,old)","this.record('a',value,old);this.reverse()")),
            (SOURCE,TARGET.replace('watch(){',"leak(){const store=this.data;store.set('a',{})},watch(){")),
        ]
        for source,code in cases:
            with self.subTest(source=source[-100:],code=code[-100:]):
                self.assertFalse(propose(source,code)['eligible'])

    def test_namespace_shadowing_eval_and_runtime_instance_discovery_refuse(self):
        cases=[
            (SOURCE.replace('computed:{','computed:{a(){return {}},'),TARGET),
            (SOURCE,TARGET.replace('computed:{','computed:{a(){return {}},')),
            (SOURCE.replace('methods:{','methods:{watch(){},'),TARGET),
            (SOURCE.replace('methods:{','methods:{leak(){eval("this.a={}")},'),TARGET),
            (SOURCE.replace('methods:{','methods:{leak(){document.querySelector("main").__vueParentComponent.ctx.a={}},'),TARGET),
            (SOURCE.replace('methods:{','methods:{leak(){this.reverse.constructor("this.a={}")()},'),TARGET),
        ]
        for source,code in cases:
            with self.subTest(source=source[-100:],code=code[-100:]):
                self.assertFalse(propose(source,code)['eligible'])


if __name__=='__main__':unittest.main()
