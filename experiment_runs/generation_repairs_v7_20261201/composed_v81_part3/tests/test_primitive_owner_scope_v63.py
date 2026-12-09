"""Source union alone cannot authorize ghosting extra Target render readers."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_primitive_watch_registration_staging_v43 import SOURCE,TARGET


def propose(source,code):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(api.primitiveOwnerScope(p.source,p.code,require)));})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,
        'stage':str(PROJECT.parent/'experiment_runs/v63_primitive_owner_scope_stage.mjs')}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


class PrimitiveOwnerScopeTests(unittest.TestCase):
    def test_source_and_target_closed_render_reads_and_total_boolean_conditions(self):
        result=propose(SOURCE,TARGET)
        self.assertTrue(result['eligible'],result.get('reason'))
        self.assertFalse(result['production_admission'])
        self.assertTrue(result['source_target_render_dependency_shape_proven'])
        self.assertTrue(result['condition_snapshot_totality_for_internal_writers_proven'])

    def test_extra_target_state_read_is_not_hidden_by_a_source_only_union(self):
        source=SOURCE.replace("events:[]","events:[],noise:false")
        target=TARGET.replace("events:[]","events:[],noise:false").replace('</p>','{{noise}}</p>')
        result=propose(source,target)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['reason'],'target_extra_render_dependency')

    def test_extra_target_render_helper_cannot_hide_instance_reads(self):
        target=TARGET.replace('</p>','{{hidden()}}</p>').replace('initData(){',"hidden(){return this.data.get('a')},initData(){")
        result=propose(SOURCE,target)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['reason'],'target_render_call_requires_independent_read_proof')

    def test_source_total_condition_is_not_inferred_for_nullable_members(self):
        source=SOURCE.replace('events:[]','events:[],extra:null').replace('<p>','<aside>{{a}}|{{b}}|{{eventText}}|{{extra}}</aside><p v-if="extra.value">')
        target=TARGET.replace('events:[]','events:[],extra:null').replace('<p>','<aside>{{a}}|{{b}}|{{eventText}}|{{extra}}</aside><p s-if="extra.value">')
        result=propose(source,target)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['reason'],'condition_totality_unproven')

    def test_render_phase_side_effects_are_not_silently_admitted(self):
        source=SOURCE.replace('data(){','updated(){this.a=!this.a},data(){')
        result=propose(source,TARGET)
        self.assertFalse(result['eligible'])
        # Existing watched-writer guards or this extra phase guard must refuse.
        self.assertIn(result['reason'],('source_phase_writer','source_parent_phase_observer_unproven','watched_writer_body_changed'))

    def test_external_dom_observers_and_native_array_model_writes_need_other_proofs(self):
        source=SOURCE.replace("module.exports=","const observer=new MutationObserver(()=>{});module.exports=")
        result=propose(source,TARGET)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['reason'],'source_external_render_observer_unproven')
        source=SOURCE.replace('<p>','<input type="checkbox" v-model="a"><p>')
        target=TARGET.replace('<p>','<input type="checkbox" checked="{= a =}"><p>')
        result=propose(source,target)
        self.assertFalse(result['eligible'])
        self.assertEqual(result['reason'],'native_array_model_write_representation_unproven')

    def test_observer_map_and_json_natives_cannot_be_shadowed_or_modified(self):
        for prefix in ('const Map={};','const Set={};','const WeakMap={};','const JSON={};',
                       'Map.prototype.set=()=>{};','Object.assign(Map,{x:1});'):
            result=propose(SOURCE,TARGET.replace("const san=",prefix+'const san='))
            self.assertFalse(result['eligible'])
            self.assertIn(result['reason'],('observer_runtime_native_shadow','observer_runtime_native_mutation',
                                          'source_readonly_computed_graph_unproven'))

    def test_non_json_state_and_unknown_function_capture_are_not_ordinary_closed_owners(self):
        pairs=[(SOURCE.replace('events:[]','events:[],extra:()=>0'),TARGET.replace('events:[]','events:[],extra:()=>0')),
               (SOURCE.replace('this.b=!this.b;','this.b=!this.b;unknown(this.a);'),
                TARGET.replace("this.data.set('b',!this.data.get('b'));","this.data.set('b',!this.data.get('b'));unknown(this.data.get('a'));")),
               (SOURCE.replace('module.exports=','const extra={value:1};module.exports=').replace('this.b=!this.b;','this.b=!this.b;console.log(extra.value);'),
                TARGET.replace("const san=","const extra={value:1};const san=").replace("this.data.set('b',!this.data.get('b'));","this.data.set('b',!this.data.get('b'));console.log(extra.value);"))]
        for source,target in pairs:
            result=propose(source,target)
            self.assertFalse(result['eligible'])
            self.assertIn(result['reason'],('ordinary_json_root_factory_required','source_opaque_function_call_unproven',
                'source_outer_closure_observer_unproven','source_readonly_computed_graph_unproven'))

    def test_actual_source_has_five_registered_owners_and_one_boolean_condition(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v62_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertTrue(result['eligible'],result.get('reason'))
        self.assertEqual(result['registered_owners_checked'],5)
        self.assertEqual(result['condition_fields'],['isLoading'])
        self.assertNotIn('dataCache',result['source_render_roots'])
        self.assertNotIn('eventHistory',result['source_render_roots'])
        self.assertFalse(result['full_arbitrary_public_input_equivalence_proven'])


if __name__=='__main__':unittest.main()
