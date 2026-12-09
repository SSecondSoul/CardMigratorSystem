"""A union of conditional reads is not an exact publication dependency set."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT


def inspect(source,code=''):
    script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage));process.stdout.write(JSON.stringify(api.rootRenderDependencies(p.source,p.code,require)));})().catch(e=>{console.error(e);process.exitCode=1});'''
    result=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,
        'stage':str(PROJECT.parent/'experiment_runs/v56_root_render_dependencies_stage.mjs')}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(result.stdout)


class RootRenderDependenciesTests(unittest.TestCase):
    def test_static_classes_models_and_unconditional_computed_tests_are_exact(self):
        source='''<template><main :class="{dark:dark}"><input v-model="query"/><p>{{filtered.length}}</p><i v-if="loading">loading</i></main></template><script>
module.exports={data(){return {dark:false,query:'',rows:[],loading:false,unused:0}},computed:{filtered(){let result=[...this.rows];if(this.query){result=result.filter(row=>row.name.includes(this.query))}return result}}}</script>'''
        result=inspect(source)
        self.assertTrue(result['eligible'],result.get('reason'))
        self.assertEqual(result['may_read'],['dark','loading','query','rows'])
        self.assertEqual(result['must_read'],result['may_read'])
        self.assertNotIn('unused',result['render_fields'])
        self.assertFalse(result['production_admission'])

    def test_conditional_render_computed_and_empty_loop_reads_are_not_exact_unions(self):
        for template,computed in [
            ('<p>{{flag ? a : b}}</p>',''),
            ('<p v-if="flag">{{a}}</p>',''),
            ('<p>{{chosen}}</p>','computed:{chosen(){return this.flag?this.a:this.b}},'),
            ('<p v-for="row in rows">{{a}} {{row.id}}</p>',''),
        ]:
            source='<template><main>'+template+'</main></template><script>module.exports={data(){return {flag:false,a:1,b:2,rows:[]}},'+computed+'}</script>'
            with self.subTest(template=template):
                result=inspect(source)
                self.assertFalse(result['eligible'],result)
                self.assertTrue(result.get('conditional_only'),result)

    def test_loop_alias_shadowing_does_not_create_a_root_dependency(self):
        source='''<template><main><i v-for="row in rows">{{row.id}}</i></main></template><script>module.exports={data(){return {rows:[],row:{id:9}}}}</script>'''
        result=inspect(source)
        self.assertTrue(result['eligible'],result)
        self.assertEqual(result['render_fields'],['rows'])

    def test_actual_frozen_root_has_closed_unconditional_dependency_shape(self):
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((root/'before/corpus.json').read_bytes()) if r['sample']['id']=='analytics_dashboard')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(root/'frontend_v54_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
        result=inspect(source,code)
        self.assertTrue(result['eligible'],result)
        self.assertTrue(result['ordinary_json_readonly_computed_graph_proven'],result)
        self.assertNotIn('dataCache',result['render_fields'])
        self.assertNotIn('eventHistory',result['render_fields'])
        self.assertIn('filteredActivities',result['render_fields'])
        self.assertFalse(result['full_computed_totality_proven'])


if __name__=='__main__':unittest.main()
