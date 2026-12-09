"""Development proposals only; no production mutation-check exemptions."""
import json
import subprocess
import unittest
from hashlib import sha256
from test_modular_system import PROJECT
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from card_migration_system.adapters.legacy_checks import legacy_stage

STAGE=PROJECT.parent/'experiment_runs/source_live_array_method_v11.cjs'
SOURCE='''<template><main><b>{{count}}/{{done}}/{{nextId}}</b><small>{{ids}}</small><button @click="add">add</button><button @click="cycle(1)">done</button></main></template>
<script>module.exports={data(){return {rows:[{id:1,seen:2,status:'pending'}],nextId:2}},computed:{count(){return this.rows.length},done(){return this.rows.filter(row=>row.status==='done').length},ids(){return this.rows.map(row=>row.id+'/'+row.seen).join(',')}},
methods:{add(){this.rows.push({id:this.nextId++,seen:this.nextId,status:'pending'});this.notify()},cycle(id){const row=this.rows.find(row=>row.id===id);row.status='done';this.notify()},notify(){this.$emit('change',this.rows.map(row=>Object.assign({},row)))}}}</script>'''
TARGET='''<template><main><b>{{count}}/{{done}}/{{nextId}}</b><small>{{ids}}</small><button on-click="add">add</button><button on-click="cycle(1)">done</button></main></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,seen:2,status:'pending'}],nextId:2}},computed:{count(){return this.data.get('rows').length},done(){return this.data.get('rows').filter(row=>row.status==='done').length},ids(){return this.data.get('rows').map(row=>row.id+'/'+row.seen).join(',')}},
add(){const next=this.data.get('nextId');const rows=this.data.get('rows');rows.push({id:next,seen:next,status:'pending'});this.data.set('rows',rows);this.data.set('nextId',next+1);this.notify()},cycle(id){const row=this.data.get('rows').find(row=>row.id===id);if(row){row.status='done';this.notify()}},notify(){this.fire('change',this.data.get('rows').map(row=>Object.assign({},row)))}})</script>'''


def propose(source,code):
    js="""const fs=require('fs'),p=JSON.parse(fs.readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(require(p.stage)(require).run({vue:p.source,code:p.code,repair:true})));"""
    r=subprocess.run(['node','-e',js],cwd=PROJECT/'engine',input=json.dumps({'source':source,'code':code,'stage':str(STAGE)}),
        text=True,encoding='utf-8',capture_output=True,check=True,timeout=35)
    return json.loads(r.stdout)


class LiveArrayMethodStagingTests(unittest.TestCase):
    def test_whole_method_preserves_increment_expression_and_commit_before_notify(self):
        r=propose(SOURCE,TARGET)
        self.assertFalse(r['production_admission'])
        self.assertEqual({p['method'] for p in r['proofs']},{'add','cycle'})
        self.assertTrue(r['changes'],r)
        self.assertIn('force:true',r['code'])
        self.assertIn('__sourceNumericValue_v11++',r['code'])
        again=propose(SOURCE,r['code'])
        self.assertEqual(again['code'],r['code'])
        self.assertTrue(all(p['landed'] for p in again['proofs']))

    def test_observers_instance_escape_unknown_dependencies_stay_unadmitted(self):
        for source,target in [(SOURCE.replace('computed:{','watch:{rows(){}},computed:{'),TARGET),
            (SOURCE.replace('methods:{','methods:{other(){return this.$refs.x},'),TARGET),
            (SOURCE,TARGET.replace('initData(){','inited(){this.watch("rows",()=>{})},initData(){')),
            (SOURCE,TARGET.replace("this.fire('change'","outside();this.fire('change'"))]:
            self.assertEqual(propose(source,target)['changes'],[])

    def test_source_captures_other_mutations_and_impure_lookups_are_not_waived(self):
        for source,method in [
            (SOURCE.replace('add(){','add(){outside();'),'add'),
            (SOURCE.replace('this.rows.push(', 'this.rows.pop();this.rows.push('),'add'),
            (SOURCE.replace('row=>row.id===id','row=>outside(row)'),'cycle'),
            (SOURCE.replace('add(){','add(){const captured=external;'),'add')]:
            r=propose(source,TARGET)
            self.assertNotIn(method,[p['method'] for p in r['proofs']],r)
        renamed=propose(SOURCE.replace('rows','entries').replace('nextId','sequence'),
            TARGET.replace('rows','entries').replace('nextId','sequence'))
        self.assertEqual({p['method'] for p in renamed['proofs']},{'add','cycle'})
        self.assertEqual({p['field'] for p in renamed['proofs']},{'entries'})

    def test_hidden_alias_mutations_assignment_values_and_runtime_rebinding_refuse(self):
        for source,target,method in [
            (SOURCE.replace('add(){','add(){const alias=this.rows;alias.pop();'),TARGET,'add'),
            (SOURCE.replace("row.status='done';", "row.status='done';row.extra='changed';"),TARGET,'cycle'),
            (SOURCE.replace('add(){',"add(){this.rows[0].status='done';"),TARGET,'add'),
            (SOURCE.replace('seen:this.nextId','seen:(this.nextId=6)'),TARGET,'add'),
            (SOURCE,TARGET.replace('const san=', 'const tools=Object;tools.assign=external;const san='),'add'),
            (SOURCE,TARGET.replace('initData(){','inited(){const tools=Object;tools.assign=external},initData(){'),'add'),
            (SOURCE,TARGET.replace('initData(){','inited(){this.data.set=external},initData(){'),'add'),
            (SOURCE,TARGET.replace('rows:[{id:1,seen:2,status:', 'rows:null,other:[{id:1,seen:2,status:'),'add'),
            (SOURCE.replace('methods:{','methods:{$emit(){},'),TARGET,'add')]:
            r=propose(source,target)
            self.assertNotIn(method,[p['method'] for p in r['proofs']],r)

    def test_landed_proof_binds_exact_parent_body_and_utf8_offset(self):
        source=SOURCE.replace('nextId:2','nextId:2,note:"中文🚩"')
        target=TARGET.replace('nextId:2','nextId:2,note:"中文🚩"')
        repaired=propose(source,target)
        checked=propose(source,repaired['code'])
        script=checked['code'].split('<script>',1)[1].split('</script>',1)[0]
        for proof in checked['proofs']:
            self.assertTrue(proof['landed'])
            self.assertEqual(proof['contract'],'source_owned_live_array_method_v11')
            self.assertEqual(len(proof['source_method_sha256']),64)
            offset=proof['target_body_utf8_offset']
            self.assertEqual(script.encode()[:offset].decode()[-1],'{')
            body=script.encode()[offset:]
            # Locate the following top-level method with the same byte stream
            # rather than interpreting an offset as Unicode character count.
            following=b'},cycle(' if proof['method']=='add' else b'},notify('
            value=body.split(following,1)[0]
            self.assertEqual(sha256(value).hexdigest(),proof['target_body_sha256'])
        altered=propose(source,repaired['code'].replace('force:true','force:false',1))
        self.assertFalse(next(p for p in altered['proofs'] if p['method']=='add')['landed'])

    def test_native_leaf_notification_does_not_capture_a_source_parameter_named_san(self):
        source=SOURCE.replace('cycle(id)','cycle(san)').replace('row.id===id','row.id===san')
        target=TARGET.replace('cycle(id)','cycle(san)').replace('row.id===id','row.id===san')
        r=propose(source,target)
        proof=next(p for p in r['proofs'] if p['name']=='cycle')
        self.assertEqual(proof['notification_contract'],'san_public_Data_fire_SET_v1')
        self.assertIn('this.data.fire(',r['code'])
        self.assertNotIn('san.parseExpr(',r['code'])
        self.assertTrue(next(p for p in propose(source,r['code'])['proofs'] if p['name']=='cycle')['landed'])

    def test_shared_records_cross_root_aliases_and_computed_record_views_are_not_admitted(self):
        cases=[
            SOURCE.replace('methods:{','methods:{select(id){const item=this.rows.find(row=>row.id===id);this.selected=item},'),
            SOURCE.replace('computed:{','computed:{visible(){return this.rows.filter(row=>row.id>0)},'),
            SOURCE.replace('methods:{','methods:{duplicate(){this.rows.push(this.rows[0])},'),
            SOURCE.replace('methods:{','methods:{select(id){this.rows.find(row=>{this.selected=row;return row.id===id})},'),
            SOURCE.replace('methods:{','methods:{select(){this.selected=this._data.rows[0]},')]
        for source in cases:self.assertEqual(propose(source,TARGET)['proofs'],[],source)

    def test_browser_full_array_updates_and_postincrement_value_order(self):
        r=propose(SOURCE,TARGET)
        self.assertTrue(r['changes'],r)
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(SOURCE,r['code'],{},[
            {'name':'append-with-counter-value-read-after-increment','type':'click','selector':'button:first-of-type'},
            {'name':'record-status','type':'click','selector':'button:last-of-type'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),3)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0)

    def test_proposal_metadata_does_not_suppress_diagnostics_for_altered_code(self):
        r=propose(SOURCE,TARGET)
        altered=r['code'].replace('force:true','force:false')
        result=legacy_stage(PROJECT/'engine','validate',source=SOURCE,code=altered,ssm={})
        self.assertIn('nested_state_mutation',{i['code'] for i in result['validation_errors']})
        self.assertIn('source_live_array_method_not_landed',{i['code'] for i in result['validation_errors']})
        self.assertFalse(r['production_admission'])

    def test_frozen_generated_failure_uses_generic_method_shapes_and_browser_actions(self):
        folder=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201'
        row=next(r for r in json.loads((folder/'before/corpus.json').read_bytes()) if r['sample']['id']=='milestone_timeline')
        source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf-8')
        target=(folder/'full_known_corpus_gate_v9/milestone_timeline/candidate.san').read_text(encoding='utf-8')
        r=propose(source,target)
        self.assertTrue(r['changes'],r)
        self.assertEqual({p['method'] for p in r['proofs']},{'addMilestone','cycleStatus'})
        settings=load_settings(project_root=PROJECT,environ={})
        code=target_syntax(settings,source,r['code'],normalize=True)['code']
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,code,{},[
            {'name':'draft','type':'input','selector':'.milestone-entry input','value':'new milestone'},
            {'name':'append','type':'click','selector':'.milestone-entry button'},
            {'name':'cycle-added-status','type':'click','selector':'li:last-child .status-dot'},
            {'name':'move-added-up','type':'click','selector':'li:last-child .row-actions button:first-child'},
            {'name':'remove-last','type':'click','selector':'li:last-child .row-actions button:last-child'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[])
        self.assertEqual(len(raw['vue']['snapshots']),6)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            comparison=compare_dom(a['dom'],b['dom'])
            self.assertEqual(comparison['raw_metric']['distance'],0,(a['name'],comparison['raw_differences'][:8]))


if __name__=='__main__':unittest.main()
