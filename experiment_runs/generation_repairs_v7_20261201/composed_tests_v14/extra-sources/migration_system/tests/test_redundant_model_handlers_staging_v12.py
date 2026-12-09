"""Source-bound deletion of extra generated native model write handlers."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/redundant_model_handlers_v12.mjs'
SOURCE='''<template><main><input type="text" v-model="form.title"><textarea v-model="form.description"></textarea><select v-model="form.priority"><option value="low">low</option><option value="high">high</option></select><b>{{form.title}}/{{form.description}}/{{form.priority}}</b></main></template>
<script>module.exports={data(){return {form:{title:'first',description:'note',priority:'low'}}}}</script>'''
TARGET='''<template><main><input type="text" value="{=form.title=}" on-input="copyTitle"><textarea value="{=form.description=}" on-input="copyDescription"></textarea><select value="{=form.priority=}" on-change="copyPriority"><option value="low">low</option><option value="high">high</option></select><b>{{form.title}}/{{form.description}}/{{form.priority}}</b></main></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {form:{title:'first',description:'note',priority:'low'}}},
copyTitle:function(e){this.data.set('form',{...this.data.get('form'),title:e.target.value})},
copyDescription(e){this.data.set('form.description',e.target.value)},copyPriority(e){this.data.set('form.priority',e.target.value)}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.redundantModelHandlerEdits(p.source,p.code,require);let code=p.code;
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
require('@babel/parser').parse(require('@vue/compiler-sfc').parse(code).descriptor.script.content,{sourceType:'unambiguous'});
process.stdout.write(JSON.stringify({code,edits,production_admission:false}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,'stage':str(STAGE)}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(r.stdout)


class RedundantModelHandlerStagingTests(unittest.TestCase):
    def test_native_two_way_binding_alone_replaces_only_source_absent_extra_writes(self):
        r=propose(SOURCE,TARGET)
        self.assertEqual(len(r['edits']),4) # three attributes and one contiguous definition group
        self.assertNotIn('on-input=',r['code'])
        self.assertNotIn('on-change=',r['code'])
        self.assertNotIn('copyTitle',r['code'])
        self.assertIn('value="{=form.title=}"',r['code'])
        self.assertEqual(propose(SOURCE,r['code'])['edits'],[])

    def test_extra_effects_script_callers_source_handlers_modifiers_and_one_way_bindings_refuse(self):
        for source,target in [
            (SOURCE,TARGET.replace("this.data.set('form',{", "outside();this.data.set('form',{")),
            (SOURCE,TARGET.replace('initData(){','other(){this.copyTitle(event)},initData(){')),
            (SOURCE.replace('v-model="form.title"','v-model="form.title" @input="validate"'),TARGET),
            (SOURCE.replace('v-model="form.title"','v-model.trim="form.title"'),TARGET),
            (SOURCE,TARGET.replace('value="{=form.title=}"','value="{{form.title}}"')),
            (SOURCE.replace('type="text"','type="number"'),TARGET),
            (SOURCE,TARGET.replace("title:e.target.value","title:e.target.checked"))]:
            r=propose(source,target)
            self.assertIn('on-input="copyTitle"',r['code'])
            self.assertIn('copyTitle:function',r['code'])

    def test_source_imperative_listeners_custom_directives_and_render_override_refuse(self):
        for source in [SOURCE.replace('data(){','mounted(){this.$refs.title.addEventListener("input",()=>{})},data(){'),
            SOURCE.replace('data(){','render(){return other},data(){')]:
            self.assertEqual(propose(source,TARGET)['edits'],[],source)
        r=propose(SOURCE.replace('<input type=', '<input v-format type='),TARGET)
        self.assertIn('on-input="copyTitle"',r['code'])
        self.assertIn('copyTitle:function',r['code'])

    def test_computed_script_references_and_nontrivial_template_uses_preserve_handler(self):
        for target in [
            TARGET.replace('initData(){', "other(){this['copyTitle'](event)},initData(){"),
            TARGET.replace('initData(){', 'other(key){this[key](event)},initData(){'),
            TARGET.replace('<b>', '<button on-click="copyTitle(other)">reuse</button><b>'),
            TARGET.replace('<b>', '<button on-click="copyTitle($event); audit()">reuse</button><b>'),
            TARGET.replace('<b>', '<b>{{copyTitle}}</b><b>')]:
            r=propose(SOURCE,target)
            self.assertIn('on-input="copyTitle"',r['code'])
            self.assertIn('copyTitle:function',r['code'])

    def test_native_constructor_or_type_namespace_patches_and_escapes_refuse(self):
        for prefix in ('san.defineComponent=external;',
                       'const alias=san;alias.defineComponent=external;',
                       "const other=require('san');other.defineComponent=external;",
                       'const DataTypes=san.DataTypes;delete DataTypes.any;',
                       'const alias=san.DataTypes;alias.any=external;'):
            target=TARGET.replace("const san=require('san');", "const san=require('san');"+prefix)
            self.assertEqual(propose(SOURCE,target)['edits'],[],prefix)

    def test_browser_native_input_textarea_and_select_updates_match(self):
        r=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'title','type':'input','selector':'input','value':'changed'},
            {'name':'description','type':'input','selector':'textarea','value':'long note'},
            {'name':'priority','type':'select','selector':'select','value':'high'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),4)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            # value attribute reflection is handled by the independent native
            # serializer; the model contract here is live state/text updates.
            def labels(n):return [n.get('tag'),n.get('label','').split('|')[0],[labels(c) for c in n.get('children',[])]]
            self.assertEqual(labels(a['dom']),labels(b['dom']))
            self.assertEqual([x.get('value') for x in a['styles'] if x['tag'] in ('input','textarea','select')],
                [x.get('value') for x in b['styles'] if x['tag'] in ('input','textarea','select')])

    def test_an_empty_ignored_wrapper_is_removed_and_unknown_definitions_are_preserved(self):
        target=TARGET.replace('copyTitle:function(e)','methods:{copyTitle:function(e)').replace(
            "this.data.set('form.priority',e.target.value)}})","this.data.set('form.priority',e.target.value)}}})")
        r=propose(SOURCE,target)
        self.assertTrue(r['edits'])
        self.assertNotIn('methods:',r['code'])
        self.assertNotIn('copyTitle',r['code'])
        self.assertEqual(propose(SOURCE,r['code'])['edits'],[])
        target=target.replace('methods:{','methods:{unknown(){audit()},')
        r=propose(SOURCE,target)
        self.assertIn('unknown(){audit()}',r['code'])
        self.assertIn('methods:',r['code'])

    def test_frozen_registered_child_callbacks_are_removed_without_source_method_renaming(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'full_known_corpus_gate_v10/TaskManager/candidate.san').read_text(encoding='utf-8')
        r=propose(source,target)
        self.assertTrue(r['edits'])
        self.assertNotIn('on-input="onInputTitle"',r['code'])
        self.assertNotIn('on-change="onChangePriority"',r['code'])
        self.assertIn('createFormData(task)',r['code'])
        self.assertIn('handleSubmit()',r['code'])
        self.assertEqual(propose(source,r['code'])['edits'],[])


if __name__=='__main__':unittest.main()
