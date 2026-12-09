"""Actual-object subscriptions survive failed commits and shallow props."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable

STAGE=PROJECT.parent/'experiment_runs/v94_compare_identity_dependencies_stage.mjs'
MODULE=PROJECT.parent/'experiment_runs/v94_identity_dependencies_stage.mjs'


def compare(spec):
    settings=load_settings(project_root=PROJECT,environ={})
    request=dict(project=str(PROJECT),spec=spec,executable=browser_executable(profile(settings)['browser']))
    proc=subprocess.run(['node',str(STAGE)],input=json.dumps(request).encode(),capture_output=True,
        timeout=45,cwd=PROJECT,env=_environment())
    result=json.loads(proc.stdout)
    if proc.returncode:raise AssertionError(result)
    return result


class IdentityDependencyTests(unittest.TestCase):
    def check(self,state,source,target,actions,**extra):
        result=compare(dict(state=state,source_read=source,target_read=target,actions=actions,**extra))
        self.assertTrue(result['all_equal'],result)
        self.assertFalse(result['production_admission'])
        return result

    def test_failed_render_keeps_old_record_not_same_path_in_replacement(self):
        result=self.check({'record':{'title':'old'}},'return state.record.title',
            "return context.get(context.root('record'),'title')",[
                {'type':'capture','path':['record'],'name':'old'},
                {'type':'set','key':'record','value':{'title':'new'},'name':'replacement-before-failed-watch'},
                {'type':'set','alias':'old','key':'title','value':'old changed','name':'old-object-still-subscribed'},
                {'type':'set','path':['record'],'key':'title','value':'new changed','name':'new-object-not-yet-subscribed'},
                {'type':'read','name':'recovered-render'},
                {'type':'set','alias':'old','key':'title','value':'detached','name':'old-now-unsubscribed'},
                {'type':'set','path':['record'],'key':'title','value':'active','name':'new-now-subscribed','flush':True}])
        self.assertFalse(next(row for row in result['rows'] if row['name']=='new-object-not-yet-subscribed')['target_pending'])

    def test_shallow_prop_array_is_not_implicitly_made_reactive(self):
        self.check({'items':[{'name':'a'}]},'return state.items.map(item=>item.name)',
            "return context.invoke(context.root('items'),'map',[item=>context.get(item,'name')])",[
                {'type':'splice','path':['items'],'index':1,'count':0,'values':[{'name':'b'}],'name':'unowned-prop-not-reactive'},
                {'type':'set','path':['items',0],'key':'name','value':'changed','name':'unowned-nested-not-reactive'},
                {'type':'read','name':'explicit-next-render'}],shallow=True)

    def test_shallow_prop_can_hold_reactive_parent_owned_records(self):
        # The containing props bucket is shallow; its ordinary business array is
        # inherited from a reactive parent, not implicitly claimed by the child.
        self.check({'items':[{'name':'a'}]},'return state.items.map(item=>item.name)',
            "return context.invoke(context.root('items'),'map',[item=>context.get(item,'name')])",[
                {'type':'set','path':['items',0],'key':'name','value':'b','name':'inherited-record','flush':True},
                {'type':'splice-same','path':['items'],'index':0,'count':1,'name':'same-record-no-fake-invalidation'},
                {'type':'splice','path':['items'],'index':0,'count':1,'values':[{'name':'c'}],'name':'real-record-replacement','flush':True}],
            shallow=True,reactive_fields=['items'])

    def test_array_length_index_and_same_slot_changes_follow_native_notifications(self):
        self.check({'items':[1,2,3]},'return [state.items.length,state.items[1]]',
            "const items=context.root('items');return [context.get(items,'length'),context.get(items,1)]",[
                {'type':'splice-same','path':['items'],'index':1,'count':1,'name':'same-slot'},
                {'type':'splice','path':['items'],'index':2,'count':1,'values':[4],'name':'unread-slot'},
                {'type':'splice','path':['items'],'index':0,'count':0,'values':[0],'name':'shifted-slot','flush':True},
                {'type':'set','path':['items'],'key':'length','value':1,'name':'explicit-truncation','flush':True},
                {'type':'set','path':['items'],'key':'3','value':9,'name':'sparse-extension','flush':True},
                {'type':'set','path':['items'],'key':'1','undefined_value':True,'name':'undefined-hole-does-not-notify'},
                {'type':'delete','path':['items'],'key':'1','name':'deleting-present-undefined-does-not-change-length'}])

    def test_deep_watch_missing_property_addition_and_deletion(self):
        self.check({'record':{'name':'a'}},'context.traverse(state.record);return 1',
            "context.traverse(context.root('record'));return 1",[
                {'type':'set','path':['record'],'key':'new','undefined_value':True,'name':'missing-property-added','flush':True},
                {'type':'set','path':['record'],'key':'new','undefined_value':True,'name':'unchanged-undefined'},
                {'type':'delete','path':['record'],'key':'new','name':'property-deleted','flush':True},
                {'type':'delete','path':['record'],'key':'new','name':'already-missing'}])

    def test_unsupported_owned_graph_is_rejected_atomically_without_running_getter(self):
        script="""(async()=>{const {createIdentityDependencies}=await import(require('url').pathToFileURL(process.argv[1]));
const d=createIdentityDependencies(),safe={name:'a'},root={safe};let reads=0;
Object.defineProperty(root,'bad',{get(){reads++;return 3},enumerable:true});let error;
try{d.markOwned(root)}catch(e){error=e.message}
const frame=d.begin(key=>({target:root,key,value:root[key]}));frame.context.get(safe,'name');d.commit('view',frame);
process.stdout.write(JSON.stringify({error,reads,affected:d.affected({type:'set',target:safe,key:'name',hadKey:true,oldValue:'a',value:'b'}),
production_admission:d.production_admission}));})()"""
        proc=subprocess.run(['node','-e',script,str(MODULE)],capture_output=True,text=True,encoding='utf8',check=True,timeout=20)
        result=json.loads(proc.stdout)
        self.assertEqual(result['error'],'identity_accessor_scope_unproven')
        self.assertEqual(result['reads'],0)
        self.assertEqual(result['affected'],[])
        self.assertFalse(result['production_admission'])


if __name__=='__main__':unittest.main()
