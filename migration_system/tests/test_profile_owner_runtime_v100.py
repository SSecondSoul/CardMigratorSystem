"""AST-derived plans join real native render reads without eager/double getters."""
import json
import subprocess
import unittest
import test_identity_owner_runtime_v96 as legacy_helpers
from test_modular_system import PROJECT
from test_source_owner_profiles_v98 import fixture as read_fixture
from test_identity_readonly_cache_v95 import actual
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

BUILDER=PROJECT.parent/'experiment_runs/v100_profile_specs_stage.cjs'


def build(source,target):
    proc=subprocess.run(['node',str(BUILDER)],input=json.dumps(dict(source=source,code=target)).encode(),capture_output=True,
        cwd=PROJECT,timeout=90)
    return json.loads(proc.stdout)


def runtime(evaluate_name,new=True):
    script="""(async()=>{const path=require('path'),url=require('url'),base=process.argv[1],name=process.argv[2],
d=await import(url.pathToFileURL(path.join(base,'v94_identity_dependencies_stage.mjs'))),
c=await import(url.pathToFileURL(path.join(base,'v95_identity_readonly_cache_stage.mjs'))),
o=await import(url.pathToFileURL(path.join(base,'v96_identity_owner_runtime_stage.mjs'))),
p=await import(url.pathToFileURL(path.join(base,'v98_identity_profile_runtime_stage.mjs'))),
v=require(path.join(base,'v100_profile_owner_runtime_stage.cjs'));
process.stdout.write('const __makeIdentityDeps=('+d.createIdentityDependencies.toString()+'),__makeIdentityCache=('+c.createIdentityReadonlyCache.toString()+'),__makeOwnerJobs=('+o.createSourceOwnerJobs.toString()+'),__makeOwners=('+v.createProfileOwnerRuntime.toString()+'),'+name+'=('+p.evaluateIdentityProfile.toString()+');');})()"""
    if not new:script=script.replace('v.createProfileOwnerRuntime.toString()','o.createIdentityOwnerRuntime.toString()')
    return subprocess.run(['node','-e',script,str(PROJECT.parent/'experiment_runs'),evaluate_name],capture_output=True,
        text=True,encoding='utf8',check=True,timeout=30).stdout


def fixture(new=True,active=False):
    source,target=read_fixture()
    fields="rows:[{id:1,title:'alpha',done:false},{id:2,title:'beta',done:true}],flag:"+str(active).lower()
    source=source.replace('rows:[],flag:false',fields)
    target=target.replace('rows:[],flag:false',fields)
    source=source.replace('<main>', '<main><button class="change" @click="change">change</button><button class="flip" @click="flip">flip</button>')
    target=target.replace('<main>', '<main><button class="change" on-click="change">change</button><button class="flip" on-click="flip">flip</button>')
    source=source.replace('methods:{',"methods:{change(){this.rows[0].done=!this.rows[0].done},flip(){this.flag=!this.flag},",1)
    target=target.replace('module.exports=san.defineComponent({',"module.exports=san.defineComponent({change(){this.__group.set(this.data.get('rows')[0],'done',!this.data.get('rows')[0].done)},flip(){this.data.set('flag',!this.data.get('flag'))},",1)
    plan=build(source,target)
    if not plan['eligible']:raise AssertionError(plan)
    spec=plan['owners'][0]['spec']
    probe="""const __spec="""+spec+""";
const __selected=__spec.computed.selected;__spec.computed.selected=function(c){console.warn('V100_GETTER_SELECTED');return __selected(c)};
for(const item of Object.values(__spec.renderer_methods)){const original=item.run;item.run=function(...args){console.warn('V100_RENDER_METHOD');return original(...args)}};
"""
    target=target.replace('<script>','<script>'+runtime(plan['evaluate_name'],new)+probe,1)
    target=target.replace('initData(){',"inited(){this.__off=this.__group.install(this)},disposed(){this.__off.dispose();this.__group.dispose()},initData(){this.__group=__makeOwners(san,__makeIdentityDeps,__makeIdentityCache,__makeOwnerJobs);this.__group.prepare(this,__spec);",1)
    return source,target


def evaluate(source,target,actions):
    settings=load_settings(project_root=PROJECT,environ={})
    return BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},actions)


class ProfileOwnerRuntimeTests(unittest.TestCase):
    def check(self,source,target,actions):
        raw=evaluate(source,target,actions)
        for side in ('vue','san'):self.assertEqual(raw[side]['errors'],[],raw[side]['errors'])
        self.assertEqual(len(raw['vue']['snapshots']),len(raw['san']['snapshots']))
        for first,second in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(first['dom'],second['dom'])['raw_metric']['distance'],0,first['name'])
        return raw

    def test_actual_read_specs_are_automatic_for_fourteen_definitions_and_do_not_claim_writer_or_hook_proof(self):
        for sample,total in [('TaskManager',6),('MonitoringDashboard',8)]:
            with self.subTest(sample=sample):
                result=build(*actual(sample))
                self.assertTrue(result['eligible'],result.get('error'))
                self.assertEqual(len(result['owners']),total)
                self.assertFalse(result['production_admission'])
                self.assertFalse(result['source_mutation_contract_proven'])
                self.assertFalse(result['source_lifecycle_contract_proven'])

    def test_native_renderer_adds_hidden_record_reads_without_double_evaluating_callback(self):
        source,target=fixture(active=False)
        raw=self.check(source,target,[{'name':'hidden-record-dependency','type':'click','selector':'.change'},
            {'name':'second-hidden-change','type':'click','selector':'.change'}])
        warnings=raw['san']['warnings']
        self.assertEqual(sum('V100_RENDER_METHOD' in line for line in warnings),3,warnings)
        self.assertEqual(sum('V100_GETTER_SELECTED' in line for line in warnings),0,warnings)

    def test_hiding_branch_does_not_eagerly_refresh_previously_observed_getter_via_change_notice(self):
        source,target=fixture(active=True)
        raw=self.check(source,target,[{'name':'hide-computed-loop','type':'click','selector':'.flip'},
            {'name':'hidden-record-change','type':'click','selector':'.change'}])
        warnings=raw['san']['warnings']
        self.assertEqual(sum('V100_GETTER_SELECTED' in line for line in warnings),1,warnings)
        self.assertEqual(sum('V100_RENDER_METHOD' in line for line in warnings),3,warnings)

    def test_old_precommitted_frame_misses_the_same_real_hidden_dependency(self):
        source,target=fixture(new=False,active=False)
        raw=evaluate(source,target,[{'name':'hidden-record-change','type':'click','selector':'.change'}])
        self.assertEqual(raw['vue']['errors'],[])
        self.assertTrue(raw['san']['errors'] or compare_dom(raw['vue']['snapshots'][-1]['dom'],raw['san']['snapshots'][-1]['dom'])['raw_metric']['distance']>0)


if __name__=='__main__':unittest.main()
