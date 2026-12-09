"""Unobserved internal stores must not become a blanket mutation exemption."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT

STAGE=PROJECT.parent/'experiment_runs/v50_internal_store_observation_stage.mjs'
SOURCE='''<template><main><button @click="save">save</button><p>{{visible}}</p></main></template><script>
module.exports={data(){return {cache:{one:null},history:[],visible:0}},methods:{
save(){this.cache.one=this.visible;this.history.unshift(this.visible);if(this.history.length>3)this.history.pop();this.visible++}}}</script>'''
TARGET='''<template><main><button on-click="save">save</button><p>{{visible}}</p></main></template><script>
const san=require('san');module.exports=san.defineComponent({initData(){return {cache:{one:null},history:[],visible:0}},
save(){this.data.get('cache').one=this.data.get('visible');this.data.get('history').unshift(this.data.get('visible'));if(this.data.get('history').length>3)this.data.get('history').pop();this.data.set('visible',this.data.get('visible')+1)}})</script>'''


def propose(source,code):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(api.internalStorePlan(p.source,p.code,require)));})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,'stage':str(STAGE)}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(proc.stdout)


class InternalStoreObservationStagingTests(unittest.TestCase):
    PRODUCTION_ADMISSION=False
    def test_same_named_source_only_stores_have_no_reactive_consumer(self):
        # Source/Target counter increment is intentionally different syntax:
        # without complete method parity even a private store is not waived.
        self.assertEqual(propose(SOURCE,TARGET)['proofs'],[])
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1')
        result=propose(source,TARGET)
        self.assertEqual(result['production_admission'],self.PRODUCTION_ADMISSION)
        self.assertEqual({r['field'] for r in result['proofs']},{'cache','history'},result)
        self.assertTrue(all(r['not_a_method_semantic_or_public_contract_waiver'] for r in result['proofs']))

    def test_actual_frozen_cache_and_history_methods_are_classified_without_code_change(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v44_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=propose(source,code)
        self.assertEqual({(r['field'],r['name']) for r in result['proofs']},{
            ('dataCache','loadChartData'),('dataCache','manualRefresh'),('dataCache','autoRefresh'),('eventHistory','addEventToHistory')},result)

    def test_direct_and_transitive_computed_or_template_readers_remain_strict(self):
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1')
        cases=[
            source.replace('{{visible}}','{{cache.one}}'),
            source.replace('methods:{','computed:{cached(){return this.cache.one}},methods:{'),
            source.replace('methods:{','computed:{cached(){return this.readCache()}},methods:{readCache(){return this.cache.one},'),
            source.replace('{{visible}}','{{readCache()}}').replace('methods:{','methods:{readCache(){return this.cache.one},'),
            source.replace('methods:{','watch:{"cache.one"(){this.save()}},methods:{'),
        ]
        for altered in cases:
            with self.subTest(source=altered):self.assertNotIn('cache',{r['field'] for r in propose(altered,TARGET)['proofs']})

    def test_escaped_alias_nested_mutation_extra_target_observers_and_changed_body_refuse(self):
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1')
        cases=[
            (source.replace('methods:{','methods:{leak(){return this.cache},'),TARGET),
            (source.replace('methods:{','methods:{leak(){const alias=this;return alias.cache},'),TARGET),
            (source.replace('methods:{','methods:{leak(){this.cache.one.push(1)},'),TARGET),
            (source.replace('methods:{','methods:{leak(){const value=this.cache.one;value.push(1)},'),TARGET),
            (source.replace('methods:{','methods:{leak(){Object.defineProperty(this.cache.one,"field",{get(){return 1}})},'),TARGET),
            (source,TARGET.replace('save(){',"computed:{cached(){return this.data.get('cache').one}},save(){")),
            (source,TARGET.replace('save(){',"inited(){this.watch('cache.one',()=>{})},save(){")),
            (source,TARGET.replace("this.data.get('cache').one=this.data.get('visible')","this.data.get('cache').one=99")),
        ]
        for a,b in cases:
            with self.subTest(source=a,code=b):self.assertNotIn('cache',{r['field'] for r in propose(a,b)['proofs']})

    def test_target_only_indirect_computed_and_render_helper_observation_refuse(self):
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1').replace('methods:{','methods:{size(){return this.history.length},')
        code=TARGET.replace('save(){',"size(){return this.data.get('history').length},save(){")
        self.assertIn('history',{r['field'] for r in propose(source,code)['proofs']})
        for altered in [code.replace('initData(){','computed:{sizeNow(){return this.size()}},initData(){'),
                        code.replace('initData(){','computed:{sizeNow(){return this.newHelper()}},newHelper(){return this.size()},initData(){'),
                        code.replace('{{visible}}','{{size()}}'),
                        code.replace('<p>','<p title="{{size()}}">')]:
            with self.subTest(code=altered):self.assertNotIn('history',{r['field'] for r in propose(source,altered)['proofs']})

    def test_native_tampering_watch_alias_and_dynamic_reader_refuse(self):
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1')
        for altered in [TARGET.replace("const san=require('san');","const san=require('san');Object.assign(san.Data.prototype,{get(){return {}}});"),
                        TARGET.replace('save(){','inited(){const observe=this.watch;observe("cache",()=>{})},save(){'),
                        TARGET.replace('save(){','extra(key){return this[key]},save(){')]:
            with self.subTest(code=altered):self.assertEqual(propose(source,altered)['proofs'],[])

    def test_explicit_template_instance_readers_are_not_hidden_by_missing_target_markup(self):
        source=SOURCE.replace('this.visible++','this.visible=this.visible+1')
        for reader in ('this.cache.one','$data.cache.one','this.$data.cache.one','$root.cache.one','JSON.stringify(this)'):
            altered=source.replace('{{visible}}','{{'+reader+'}}')
            with self.subTest(reader=reader):self.assertNotIn('cache',{r['field'] for r in propose(altered,TARGET)['proofs']})


if __name__=='__main__':unittest.main()
