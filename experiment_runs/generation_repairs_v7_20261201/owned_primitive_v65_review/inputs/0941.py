"""Closed native two-splice reorder with an early guard; not record mutation permission."""
import json,subprocess,unittest
from test_modular_system import PROJECT
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage

SOURCE='''<template><main><button @click="move(1)">move</button><ol><li v-for="row in rows" :key="row.id">{{row.id}}</li></ol></main></template>
<script>export default {data(){return {rows:[{id:1},{id:2}]}},methods:{move(index){if(index<1)return;
const item=this.rows.splice(index,1)[0];this.rows.splice(index-1,0,item);this.report()},report(){this.$emit('changed',this.rows.slice())}}}</script><style></style>'''
TARGET='''<template><main><button on-click="move(1)">move</button><ol><li s-for="row in rows trackby row.id">{{row.id}}</li></ol></main></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1},{id:2}]}},
move(index){if(index<1)return;const list=this.data.get('rows');const item=list.splice(index,1)[0];list.splice(index-1,0,item);this.data.set('rows',list);this.report()},report(){this.fire('changed',this.data.get('rows').slice())}})</script><style></style>'''


class LinearReorderTests(unittest.TestCase):
    def rule(self,source=SOURCE,code=TARGET):
        p=subprocess.run(['node',str(PROJECT/'engine/migration_pipeline/utils/source_array_transaction_semantics.cjs')],
            input=json.dumps({'vue':source,'code':code,'repair':True}).encode(),capture_output=True,timeout=20,check=True)
        result=json.loads(p.stdout);self.assertNotIn('error',result);return result

    def test_guarded_linear_splices_get_one_detached_container_and_immediate_commit(self):
        r=self.rule();self.assertIn('detached_and_committed_source_array_transaction',r['changes'])
        self.assertIn("const list=this.data.get('rows').slice()",r['code'])
        self.assertEqual(self.rule(code=r['code'])['changes'],[])
        checked=legacy_stage(PROJECT/'engine','validate',source=SOURCE,code=r['code'],ssm={})
        self.assertNotIn('nested_state_mutation',[e['code'] for e in checked['validation_errors']])
        renamed=self.rule(SOURCE.replace('move','reorder').replace('rows','entries'),TARGET.replace('move','reorder').replace('rows','entries'))
        self.assertIn('detached_and_committed_source_array_transaction',renamed['changes'])

    def test_wrong_guard_indices_record_writes_capture_and_extra_effects_do_not_acquire_proof(self):
        for code in (
            TARGET.replace('index<1','index<2'),
            TARGET.replace('splice(index-1,0,item)','splice(index+1,0,item)'),
            TARGET.replace('list.splice(index-1,0,item);','item.id++;list.splice(index-1,0,item);'),
            TARGET.replace('const item=list.splice','outside(list);const item=list.splice'),
            TARGET.replace('const item=list.splice','setTimeout(()=>outside(list));const item=list.splice'),
            TARGET.replace('list.splice(index-1,0,item);','this.report();list.splice(index-1,0,item);').replace("this.data.set('rows',list);this.report()","this.data.set('rows',list)"),
        ):
            with self.subTest(code=code):
                self.assertNotIn('detached_and_committed_source_array_transaction',self.rule(code=code)['changes'])

    def test_native_map_initializer_is_array_type_evidence_not_permission_to_rewrite_initialization(self):
        source=SOURCE.replace("data(){return {rows:[{id:1},{id:2}]}}",
            "props:{seeds:{type:Array,default:()=>[{id:1},{id:2}]}},data(){return {rows:this.seeds.map(row=>Object.assign({},row))}}")
        r=self.rule(source);self.assertIn('detached_and_committed_source_array_transaction',r['changes'])
        self.assertIn('initData(){return {rows:[{id:1},{id:2}]}}',r['code'])
        unknown=source.replace('this.seeds.map(row=>Object.assign({},row))','unknown(this.seeds)')
        self.assertEqual(self.rule(unknown)['changes'],[])

    def test_browser_order_changes_and_guard_remains_observable(self):
        r=self.rule();self.assertIn('detached_and_committed_source_array_transaction',r['changes'])
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[{'name':'move','type':'click','selector':'button'}])
        self.assertFalse(raw['san']['errors'],raw['san']['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):self.assertEqual(a['dom'],b['dom'])
        self.assertNotEqual(raw['san']['snapshots'][0]['dom'],raw['san']['snapshots'][-1]['dom'])

    def test_native_sparse_holes_and_record_identities_survive_the_local_reorder(self):
        source=SOURCE.replace('rows:[{id:1},{id:2}]','rows:[{id:1},,{id:3}]')
        target=TARGET.replace('rows:[{id:1},{id:2}]','rows:[{id:1},,{id:3}]')
        r=self.rule(source,target);self.assertIn('detached_and_committed_source_array_transaction',r['changes'])
        # Execute only these fixed trusted fixtures, never uploaded components.
        js="""const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const p=JSON.parse(fs.readFileSync(0,'utf8')),req=createRequire(path.join(p.engine,'package.json'));
const script=c=>req('@vue/compiler-sfc').parse(c).descriptor.script.content;
const moduleFor=c=>{const m={exports:null};new Function('require','module',script(c))(req,m);return m.exports};
const src=moduleFor(p.source.replace('export default','module.exports ='));
const original=Object.assign(src.data(),src.methods,{$emit(){}}),Component=moduleFor(p.code),san=new Component();
const first=original.rows[0],third=original.rows[2],sanFirst=san.data.get('rows')[0],sanThird=san.data.get('rows')[2];
original.move(2);san.move(2);
const snapshot=a=>Array.from({length:a.length},(_,i)=>({present:Object.hasOwn(a,i),id:a[i]?.id}));
process.stdout.write(JSON.stringify({source:snapshot(original.rows),target:snapshot(san.data.get('rows')),
sourceIdentity:original.rows[0]===first&&original.rows[1]===third,
targetIdentity:san.data.get('rows')[0]===sanFirst&&san.data.get('rows')[1]===sanThird}));"""
        p=subprocess.run(['node','-e',js],input=json.dumps({'engine':str(PROJECT/'engine'),'source':source,'code':r['code']}).encode(),
            capture_output=True,timeout=20,check=True)
        actual=json.loads(p.stdout);self.assertEqual(actual['source'],actual['target'])
        self.assertFalse(actual['target'][2]['present']);self.assertTrue(actual['sourceIdentity']);self.assertTrue(actual['targetIdentity'])


if __name__=='__main__':unittest.main()
