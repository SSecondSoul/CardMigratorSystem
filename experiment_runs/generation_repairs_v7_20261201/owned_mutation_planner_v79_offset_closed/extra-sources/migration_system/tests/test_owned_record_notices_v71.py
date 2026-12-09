"""One identity must update every owned alias, including child array loops."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_public_ref_record_notification_probe_v31 import SOURCE,TARGET
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v71_owned_record_notices_stage.mjs'


def node(action):
    script=r'''const p=JSON.parse(require('fs').readFileSync(0,'utf8'));(async()=>{const api=await import(require('url').pathToFileURL(p.stage));
if(p.action==='helper'){process.stdout.write(JSON.stringify({helper:api.createOwnedRecordNotices.toString(),scope:api.scope}));return}
const record={done:false,comments:[]},copy={...record},array=[record],state={array,selected:record,editing:record,copy,notesAlias:record.comments},events=[];
const registry=api.createOwnedRecordNotices(),owner={data:{get:name=>state[name]}},off=registry.register(owner,Object.keys(state),change=>events.push(change));
const setResult=registry.set(record,'done',true),setEvents=events.splice(0);
const pushResult=registry.push(record.comments,'a','b'),pushEvents=events.splice(0);
const removed=registry.splice(array,0,1),spliceEvents=events.splice(0);
const sameRecord=removed[0]===record&&state.selected===record&&state.editing===record&&copy!==record,
 sameArray=copy.comments===record.comments&&state.notesAlias===record.comments;
off();registry.set(record,'done',false);registry.dispose();
process.stdout.write(JSON.stringify({setResult,pushResult,setEvents,pushEvents,spliceEvents,sameRecord,sameArray,eventsAfterDispose:events.length,scope:api.scope}));
})().catch(e=>{console.error(e);process.exitCode=1});'''
    proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({'action':action,'stage':str(STAGE)}),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=20)
    return json.loads(proc.stdout)


class OwnedRecordNoticesTests(unittest.TestCase):
    def test_all_registered_json_aliases_keep_identity_and_receive_typed_deltas(self):
        result=node('exercise')
        self.assertTrue(result['sameRecord']);self.assertTrue(result['sameArray'])
        self.assertTrue(result['setResult']);self.assertEqual(result['pushResult'],2)
        paths=lambda rows:{tuple(p['value'] for p in row['expr']['paths']) for row in rows}
        self.assertEqual(paths(result['setEvents']),{('array',0,'done'),('selected','done'),('editing','done')})
        self.assertEqual(paths(result['pushEvents']),{('array',0,'comments'),('selected','comments'),('editing','comments'),('copy','comments'),('notesAlias',)})
        self.assertTrue(all(e['type']==2 and e['insertions']==['a','b'] and e['index']==0 and e['deleteCount']==0 for e in result['pushEvents']))
        self.assertEqual(paths(result['spliceEvents']),{('array',)})
        self.assertEqual(result['spliceEvents'][0]['deleteCount'],1)
        self.assertEqual(result['eventsAfterDispose'],0)
        self.assertFalse(result['scope']['production_admission'])
        self.assertFalse(result['scope']['source_mutation_emitter_implemented'])

    def exercise_browser(self,missing=False,check_negative=False):
        source=SOURCE.replace('<p class="detail">{{record.completed}}|{{record.notes.length}}</p>',
            '<section><p class="detail">{{record.completed}}|{{record.notes.length}}</p><ul><li v-for="note in record.notes">{{note}}</li></ul></section>')
        target=TARGET.replace('<p class="detail">{{record.completed}}|{{record.notes.length}}</p>',
            '<section><p class="detail">{{record.completed}}|{{record.notes.length}}</p><ul><li s-for="note in record.notes">{{note}}</li></ul></section>')
        helper=node('helper')['helper']
        target=target.replace("const san=require('san');", "const san=require('san');const __createNotices=("+helper+");")
        childHooks="inited(){this.dispatch('__ownedRecords',this)},disposed(){if(this.__off)this.__off()},"
        target=target.replace('dataTypes:{record:san.DataTypes.any},','dataTypes:{record:san.DataTypes.any},'+childHooks)
        target=target.replace("components:{'row-card':Row,'detail-card':Detail},", "components:{'row-card':Row,'detail-card':Detail},"+
            # This fixture's parent passes the record to children but owns no
            # comments loop. A parent SPLICE would make San apply the same
            # shared-array mutation again at the child prop boundary. Only the
            # actual child loop owner receives the typed splice delta.
            "inited(){this.__notices=__createNotices();this.__off=this.__notices.register(this,['rows','selected','identity'],change=>this.data.fire(change.type===2?{...change,type:1,value:this.data.get(change.expr)}:change))},"+
            "messages:{__ownedRecords(event){const child=event.value;child.__off=this.__notices.register(child,['record'],change=>child.data.fire(change))}},"+
            "disposed(){this.__off();this.__notices.dispose()},")
        target=target.replace("record.completed=!record.completed;this.__notify(record,['completed'])", "this.__notices.set(record,'completed',!record.completed)")
        target=target.replace("row.notes.push('one');this.__notify(row,['notes'])", "this.__notices.push(row.notes,'one')")
        if missing:
            source=source.replace('completed:false,notes:[]','completed:false')
            target=target.replace('completed:false,notes:[]','completed:false')
            source=source.replace('record.notes.length','(record.notes?record.notes.length:0)')
            target=target.replace('record.notes.length','(record.notes?record.notes.length:0)')
            # Match the real Source addComment shape: assignment is a statement,
            # then read the exposed value. Capturing a fresh assignment RHS and
            # comparing it with Vue's proxy-wrapped re-read is a different,
            # unsupported identity observation (retained in the earlier red).
            source=source.replace('const row=this.rows[0],notes=row.notes;',
                'const row=this.rows[0];row.notes=row.notes||[];const notes=row.notes;')
            target=target.replace("const row=this.data.get('rows')[0],notes=row.notes;",
                "const row=this.data.get('rows')[0];this.__notices.set(row,'notes',row.notes||[]);const notes=row.notes;")
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'select','type':'click','selector':'.select'},{'name':'toggle','type':'click','selector':'.toggle'},
            {'name':'append','type':'click','selector':'.comment'},{'name':'append-again','type':'click','selector':'.comment'},
            {'name':'toggle-back','type':'click','selector':'.toggle'}])
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        self.assertEqual(len(raw['san']['snapshots']),6)
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
        self.assertIn('#text:true',str(raw['san']['snapshots'][-1]['dom']))
        # Broadcasting a typed splice at both sides of an ancestor-record prop
        # boundary is not a harmless duplicate event: San's bind code applies
        # the mutation again. Preserve this negative control for an emitter.
        if check_negative:
            bad=target.replace("change=>this.data.fire(change.type===2?{...change,type:1,value:this.data.get(change.expr)}:change)",
                               "change=>this.data.fire(change)")
            wrong=BrowserEvaluator(settings,profile(settings)).evaluate(source,bad,{},[
                {'name':'select','type':'click','selector':'.select'},
                {'name':'append','type':'click','selector':'.comment'}])
            self.assertGreater(compare_dom(wrong['vue']['snapshots'][-1]['dom'],wrong['san']['snapshots'][-1]['dom'])['raw_metric']['distance'],0)

    def test_native_child_notices_update_repeated_comments_without_cloning_records(self):
        self.exercise_browser(check_negative=True)

    def test_missing_array_set_then_push_does_not_double_insert_a_comment(self):
        self.exercise_browser(missing=True)


if __name__=='__main__':unittest.main()
