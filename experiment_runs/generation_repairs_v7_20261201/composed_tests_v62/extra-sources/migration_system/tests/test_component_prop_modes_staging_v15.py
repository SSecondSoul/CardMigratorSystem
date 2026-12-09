"""Registered Source :prop is one-way; do not guess component model/key semantics."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/component_prop_modes_v15.mjs'
SOURCE='''<template><main><leaf-card v-for="(row, i) in records" :key="row.id" :record="row" :index="i"/><button @click="next">next</button></main></template><script>
const Leaf={props:['record','index'],template:`<b>{{index}}:{{record.title}}</b>`};
module.exports={components:{'leaf-card':Leaf},data(){return {records:[{id:1,title:'first'},{id:2,title:'second'}]}},methods:{next(){this.records=this.records.map(row=>({...row,title:row.title+'!'}))}}}</script>'''
TARGET='''<template><main><leaf-card s-for="row, i in records trackby row.id" record="{= row =}" index="{= i =}"/><button on-click="next">next</button></main></template><script>
const san=require('san');const Leaf=san.defineComponent({dataTypes:{record:san.DataTypes.any,index:san.DataTypes.any},template:`<b>{{index}}:{{record.title}}</b>`});
module.exports=san.defineComponent({components:{'leaf-card':Leaf},initData(){return {records:[{id:1,title:'first'},{id:2,title:'second'}]}},next(){this.data.set('records',this.data.get('records').map(row=>({...row,title:row.title+'!'})))}})</script>'''


def propose(source,code):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),edits=api.componentPropModeEdits(p.source,p.code,require);let code=p.code;
for(const e of edits)code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
process.stdout.write(JSON.stringify({code,edits,production_admission:false}));})().catch(e=>{console.error(e);process.exitCode=1});'''
    r=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',
        input=json.dumps(dict(stage=str(STAGE),source=source,code=code)),text=True,encoding='utf-8',capture_output=True,check=True,timeout=40)
    return json.loads(r.stdout)


class ComponentPropModeStagingTests(unittest.TestCase):
    def test_declared_registered_props_with_source_loop_scope_get_one_way_only(self):
        r=propose(SOURCE,TARGET)
        self.assertEqual(len(r['edits']),2)
        self.assertIn('record="{{ row }}"',r['code'])
        self.assertIn('index="{{ i }}"',r['code'])
        self.assertEqual(r['code'].split('<script>')[1],TARGET.split('<script>')[1])
        self.assertEqual(propose(SOURCE,r['code'])['edits'],[])

    def test_browser_parent_record_replacement_preserves_child_updates(self):
        r=propose(SOURCE,TARGET)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'replace','type':'click','selector':'button'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_wrong_operands_sync_models_scopes_and_unknown_native_runtime_refuse(self):
        for source,target in [
            (SOURCE,TARGET.replace('record="{= row =}"','record="{= records =}"')),
            (SOURCE.replace(':record="row"',':record.sync="row"'),TARGET),
            (SOURCE.replace(':record="row"', 'v-model="row"'),TARGET),
            (SOURCE,TARGET.replace('const Leaf=', "const alias=san;alias.defineComponent=other;const Leaf=")),
            (SOURCE,TARGET.replace('s-for="row, i in records trackby row.id"','s-for="row, i in other trackby row.id"'))]:
            r=propose(source,target)
            self.assertNotIn('record="{{ row }}"',r['code'])
        self.assertEqual(propose(SOURCE,TARGET.replace('const Leaf=',"const alias=require('san');alias.defineComponent=other;const Leaf="))['edits'],[])

    def test_vnode_keys_and_undeclared_attributes_are_not_misrepresented_as_props(self):
        source=SOURCE.replace(':record="row"', ':record="row" :unknown="row"')
        target=TARGET.replace('record="{= row =}"', 'record="{= row =}" unknown="{= row =}" key="{= row.id =}"')
        r=propose(source,target)
        self.assertIn('unknown="{= row =}"',r['code'])
        self.assertIn('key="{= row.id =}"',r['code'])
        self.assertIn('record="{{ row }}"',r['code'])

    def test_real_frozen_registered_props_are_fixed_but_unproven_key_is_retained(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='TaskManager')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'frontend_v14_remaining_three/TaskManager/candidate.san').read_text(encoding='utf-8')
        r=propose(source,target)
        self.assertEqual(len(r['edits']),12)
        self.assertIn('task="{{ task }}"',r['code'])
        self.assertIn('settings="{{ settings }}"',r['code'])
        self.assertIn('key="{=',r['code'])
        self.assertEqual(propose(source,r['code'])['edits'],[])


if __name__=='__main__':unittest.main()
