"""SET transport must not masquerade as a Source array-identity replacement."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_committed_dependency_group_v78 import fixture as original_fixture
from test_source_template_dependencies_v80 import compile_profiles,runtime_helper
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

GROUP=PROJECT.parent/'experiment_runs/v90_semantic_dependency_group_stage.mjs'
TRANSPORT=PROJECT.parent/'experiment_runs/v90_semantic_notice_transport_stage.mjs'
ROUTES=PROJECT.parent/'experiment_runs/v73_owner_notice_routes_stage.cjs'


def helper(filename,name):
    script="(async()=>{const m=await import(require('url').pathToFileURL(process.argv[1]));process.stdout.write(JSON.stringify(m[process.argv[2]].toString()))})()"
    return json.loads(subprocess.run(['node','-e',script,str(filename),name],capture_output=True,
        text=True,encoding='utf8',check=True,timeout=20).stdout)


def fixture(preset=False,semantic_group=True):
    source,target=original_fixture(preset)
    source=source.replace('<ul><li v-for="note in record.notes">{{note}}</li></ul>','')
    target=target.replace('<ul><li s-for="note in record.notes">{{note}}</li></ul>','')
    if '<ul>' in source or '<ul>' in target:raise AssertionError('fixture_loop_removal_failed')
    profiles=compile_profiles(source)['owners']
    if not all(row['eligible'] for row in profiles):raise AssertionError(profiles)
    root=next(row for row in profiles if row['path']=='parent')['plan']
    child=next(row for row in profiles if row['path']!='parent')['plan']
    target=target.replace("()=>[{path:['record'],kind:'value'}]",'()=>__sourceProfile(this,'+json.dumps(root)+')')
    old="()=>[{path:['record','notes'],kind:'value'},...(Array.isArray(child.data.get('record').notes)?[{path:['record','notes'],kind:'iterate'},{path:['record','notes'],kind:'length'}]:[])]"
    target=target.replace(old,'()=>__sourceProfile(child,'+json.dumps(child)+')')
    prefix='const __sourceProfile=('+runtime_helper()+'),__makeSemanticTransport=('+helper(TRANSPORT,'createSemanticNoticeTransport')+'),__makeOwnerNotice=('+helper(ROUTES,'createOwnerNotice')+');'
    if semantic_group:prefix+='const __makeSemanticGroup=('+helper(GROUP,'createDeferredRenderGroup')+');'
    target=target.replace("const san=require('san'),",prefix+"const san=require('san'),")
    old='inited(){this.__group=__makeGroup();this.__records=__makeRecords();'
    new='inited(){this.__transport=__makeSemanticTransport(__makeRecords,__makeOwnerNotice);this.__group='+(
        '__makeSemanticGroup(change=>this.__transport.semanticOf(change))' if semantic_group else '__makeGroup()')+';this.__records=this.__transport.records();'
    if old not in target:raise AssertionError('fixture_group_anchor_failed')
    target=target.replace(old,new)
    target=target.replace('change=>this.data.fire(change.type===2?{...change,type:1,value:this.data.get(change.expr)}:change)',
        'this.__transport.notice(this,{eligible:true,conflicts:[],loops:[]})')
    target=target.replace('change=>child.data.fire(change)',
        'this.__transport.notice(child,{eligible:true,conflicts:[],loops:[]})')
    return source,target


class SemanticNoticeTransportTests(unittest.TestCase):
    def evaluate(self,preset,semantic):
        source,target=fixture(preset,semantic)
        settings=load_settings(project_root=PROJECT,environ={})
        return BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'watch-fails','type':'click','selector':'.append'},
            {'name':'append-same-array','type':'click','selector':'.append'},
            {'name':'replace-array','type':'click','selector':'.reset'},
            {'name':'append-observed-array','type':'click','selector':'.append'}])

    def test_original_source_delta_not_native_set_controls_failed_render_recovery(self):
        for preset in (False,True):
            with self.subTest(preset=preset):
                raw=self.evaluate(preset,True)
                for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
                for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
                    self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
                self.assertIn('#text:'+('2' if preset else '0'),str(raw['san']['snapshots'][2]['dom']))
                self.assertIn('#text:1',str(raw['san']['snapshots'][3]['dom']))
                self.assertIn('#text:2',str(raw['san']['snapshots'][4]['dom']))

    def test_previous_transport_based_dependency_filter_is_a_real_negative_control(self):
        raw=self.evaluate(False,False)
        self.assertGreater(compare_dom(raw['vue']['snapshots'][2]['dom'],raw['san']['snapshots'][2]['dom'])['raw_metric']['distance'],0)
        self.assertIn('#text:0',str(raw['vue']['snapshots'][2]['dom']))
        self.assertIn('#text:2',str(raw['san']['snapshots'][2]['dom']))

    def test_pending_set_coalescing_does_not_erase_the_original_splice(self):
        script="""const p=JSON.parse(require('fs').readFileSync(0,'utf8'));
(async()=>{const transport=await import(require('url').pathToFileURL(p.transport)),records=await import(require('url').pathToFileURL(p.records)),routes=require(p.routes);
const channel=transport.createSemanticNoticeTransport(records.createOwnedRecordNotices,routes.createOwnerNotice),r={id:1},state={record:r},events=[];
const component={data:{get:key=>typeof key==='string'?state[key]:key.paths.reduce((v,k)=>v[k.value],state),fire:change=>{
const semantic=channel.semanticOf(change);events.push({native:change.type,source:semantic.type,index:semantic.index,deleteCount:semantic.deleteCount})}}};
const store=channel.records();store.register(component,['record'],channel.notice(component,{eligible:true,conflicts:[],loops:[]}));
store.set(r,'notes',[]);store.push(r.notes,'a');store.push(r.notes,'b');store.splice(r.notes,0,1);
process.stdout.write(JSON.stringify({events,value:r.notes,production_admission:channel.production_admission}));})()"""
        request=dict(transport=str(TRANSPORT),records=str(PROJECT.parent/'experiment_runs/v71_owned_record_notices_stage.mjs'),routes=str(ROUTES))
        observed=json.loads(subprocess.run(['node','-e',script],input=json.dumps(request),capture_output=True,
            text=True,encoding='utf8',check=True,timeout=25).stdout)
        self.assertEqual([row['native'] for row in observed['events']],[1,1,1,1])
        self.assertEqual([row['source'] for row in observed['events']],[1,2,2,2])
        self.assertEqual(observed['events'][2]['index'],1)
        self.assertEqual(observed['events'][3]['deleteCount'],1)
        self.assertEqual(observed['value'],['b'])
        self.assertFalse(observed['production_admission'])


if __name__=='__main__':unittest.main()
