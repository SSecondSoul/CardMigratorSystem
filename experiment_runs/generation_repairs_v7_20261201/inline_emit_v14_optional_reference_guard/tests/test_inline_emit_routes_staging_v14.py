"""Restore source native event payloads through a fully accounted private helper."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

STAGE=PROJECT.parent/'experiment_runs/inline_emit_routes_v14.mjs'
SOURCE='''<template><main><options-view :settings="settings" @update="update"/><b>{{settings.view}}/{{settings.enabled}}/{{delayType}}</b></main></template><script>
const OptionsView={props:['settings'],template:`<section><select :value="settings.view" @change="$emit('update','view',$event.target.value)"><option value="list">list</option><option value="board">board</option></select><input type="checkbox" :checked="settings.enabled" @change="$emit('update','enabled',$event.target.checked)"><select :value="settings.delay" @change="$emit('update','delay',$event.target.value)"><option value="30">30</option><option value="60">60</option></select></section>`};
module.exports={components:{'options-view':OptionsView},data(){return {settings:{view:'list',enabled:true,delay:30}}},computed:{delayType(){return typeof this.settings.delay}},methods:{update(property,next){this.settings[property]=next}}}</script>'''
TARGET='''<template><main><options-view settings="{{settings}}" on-update="update"/><b>{{settings.view}}/{{settings.enabled}}/{{delayType}}</b></main></template><script>
const san=require('san');const OptionsView=san.defineComponent({dataTypes:{settings:san.DataTypes.any},template:`<section><select value="{{settings.view}}" on-change="changed('view')"><option value="list">list</option><option value="board">board</option></select><input type="checkbox" checked="{{settings.enabled}}" on-change="changed('enabled')"><select value="{{settings.delay}}" on-change="changed('delay')"><option value="30">30</option><option value="60">60</option></select></section>`,changed(property,event){const result=property==='delay'?Number(event.target.value):event.target.checked;this.fire('update',property,result)}});
module.exports=san.defineComponent({components:{'options-view':OptionsView},initData(){return {settings:{view:'list',enabled:true,delay:30}}},computed:{delayType(){return typeof this.data.get('settings.delay')}},update(property,next){this.data.set('settings.'+property,next)}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.inlineEmitRouteEdits(p.source,p.code,require);let code=p.code;
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
require('@babel/parser').parse(require('@vue/compiler-sfc').parse(code).descriptor.script.content,{sourceType:'unambiguous'});
process.stdout.write(JSON.stringify({code,edits,production_admission:false}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
        input=json.dumps(dict(source=source,code=code,stage=str(STAGE))),text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(r.stdout)


class InlineEmitRouteStagingTests(unittest.TestCase):
    def test_routes_pack_using_source_parent_formals_and_remove_only_unused_private_helper(self):
        r=propose(SOURCE,TARGET)
        self.assertTrue(r['edits'])
        self.assertIn('update($event.property,$event.next)',r['code'])
        self.assertNotIn("changed('",r['code'])
        self.assertNotIn('changed(property,event)',r['code'])
        self.assertIn('this.fire("update",{property:\'view\',next:event.target.value})',r['code'])
        self.assertIn('this.fire("update",{property:\'enabled\',next:event.target.checked})',r['code'])
        self.assertEqual(propose(SOURCE,r['code'])['edits'],[])

    def test_named_source_route_accepts_equivalent_private_function_property_shape(self):
        r=propose(SOURCE,TARGET.replace('changed(property,event){','changed:function(property,event){'))
        self.assertTrue(r['edits'])
        self.assertNotIn('changed:function',r['code'])

    def test_browser_select_checkbox_recheck_and_string_type_match_source(self):
        r=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'view','type':'select','selector':'select','value':'board'},
            {'name':'disable','type':'click','selector':'input'},
            {'name':'reenable','type':'click','selector':'input'},
            {'name':'delay','type':'select','selector':'select:nth-of-type(2)','value':'60'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),5)
        def text(n):return ([n['label']] if n.get('label','').startswith('#text:') else [])+sum((text(c) for c in n.get('children',[])),[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(text(a['dom']),text(b['dom']))
            self.assertEqual([(s['value'],s['checked']) for s in a['styles'] if s['tag'] in ('select','input')],
                             [(s['value'],s['checked']) for s in b['styles'] if s['tag'] in ('select','input')])
        self.assertIn('#text:board/true/string',text(raw['san']['snapshots'][-1]['dom']))

    def test_effects_additional_callers_and_unproven_routes_refuse(self):
        for source,target in [
            (SOURCE,TARGET.replace('const result=', 'audit();const result=')),
            (SOURCE,TARGET.replace('changed(property,event){', 'other(){this.changed("view",event)},changed(property,event){')),
            (SOURCE,TARGET.replace('changed(property,event){', 'other(){this?.changed("view",event)},changed(property,event){')),
            (SOURCE,TARGET.replace('changed(property,event){', 'other(){return this},changed(property,event){')),
            (SOURCE,TARGET.replace("changed('view')", "changed('wrong')")),
            (SOURCE,TARGET.replace('on-update="update"','on-update="other"')),
            (SOURCE,TARGET.replace("const OptionsView=", "const alias=san;alias.defineComponent=other;const OptionsView=")),
            (SOURCE,TARGET.replace('Number(event.target.value)','other(event.target.value)')),
            (SOURCE.replace("@change=\"$emit('update','view'", "@change.stop=\"$emit('update','view'"),TARGET),
            (SOURCE.replace("props:['settings'],", "methods:{extra(){this.$emit('update','view','board')}},props:['settings'],"),TARGET)]:
            self.assertEqual(propose(source,target)['edits'],[])

    def test_source_refs_and_generated_helper_prop_collisions_are_not_ignored(self):
        self.assertEqual(propose(SOURCE.replace('<options-view ', '<options-view ref="panel" '),TARGET)['edits'],[])
        source=SOURCE.replace("props:['settings']", "props:['settings','__sourceInlineEmit']")
        target=TARGET.replace('dataTypes:{settings:', 'dataTypes:{__sourceInlineEmit:san.DataTypes.any,settings:')
        r=propose(source,target)
        self.assertTrue(r['edits'])
        self.assertNotIn('on-change="__sourceInlineEmit($event)"',r['code'])

    def test_real_settings_route_is_source_derived_not_component_named(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v13_remaining_three/TaskManager/candidate.san').read_text(encoding='utf-8')
        r=propose(source,target)
        self.assertTrue(r['edits'])
        self.assertNotIn('onChangeSetting',r['code'])
        self.assertIn('updateSettings($event.key,$event.value)',r['code'])
        self.assertEqual(propose(source,r['code'])['edits'],[])
        ssm=json.loads((PROJECT.parent/row['folder']/'artifacts/ssm.json').read_bytes())['ssm']
        payload=subprocess.run(['node','migration_pipeline/utils/source_payload_semantics.cjs'],cwd=PROJECT/'engine',
            input=json.dumps(dict(vue=source,code=r['code'],ssm=ssm,repair=False)),text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
        checked=json.loads(payload.stdout)
        self.assertNotIn('error',checked)
        proof=next((p for p in checked['proofs'] if p['contract']=='settings-panel@update'),None)
        self.assertIsNotNone(proof,checked['reviews'])
        self.assertTrue(proof['complete'])


if __name__=='__main__':unittest.main()
