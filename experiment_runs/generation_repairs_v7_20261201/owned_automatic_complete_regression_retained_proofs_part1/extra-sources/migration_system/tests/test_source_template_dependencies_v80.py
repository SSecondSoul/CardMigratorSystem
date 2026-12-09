"""Automatic Source-owned conditional, array and member subscriptions."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_committed_dependency_group_v78 import fixture as previous_fixture
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

COMPILER=PROJECT.parent/'experiment_runs/v80_source_template_dependencies_stage.cjs'
RUNTIME=PROJECT.parent/'experiment_runs/v80_source_template_profile_runtime_stage.mjs'


def compile_profiles(source):
    proc=subprocess.run(['node',str(COMPILER)],input=json.dumps({'source':source}),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=35)
    return json.loads(proc.stdout)


def runtime_helper():
    script="(async()=>{const m=await import(require('url').pathToFileURL(process.argv[1]));process.stdout.write(JSON.stringify(m.evaluateSourceProfile.toString()))})()"
    return json.loads(subprocess.run(['node','-e',script,str(RUNTIME)],capture_output=True,text=True,encoding='utf8',check=True,timeout=20).stdout)


def profile_plan(plan,state):
    script="const p=JSON.parse(require('fs').readFileSync(0,'utf8'));(async()=>{const m=await import(require('url').pathToFileURL(process.argv[1]));try{process.stdout.write(JSON.stringify({tokens:m.evaluateSourceProfile({data:{get:k=>p.state[k]}},p.plan)}))}catch(e){process.stdout.write(JSON.stringify({error:e.message}))}})()"
    return json.loads(subprocess.run(['node','-e',script,str(RUNTIME)],input=json.dumps(dict(plan=plan,state=state)),
        capture_output=True,text=True,encoding='utf8',check=True,timeout=20).stdout)


def source(template,fields,methods='',computed=''):
    return '<template>'+template+'</template><script>module.exports={data(){return '+json.dumps(fields)+'},methods:{'+methods+'}'+(',computed:{'+computed+'}' if computed else '')+'}</script>'


class SourceTemplateDependencyTests(unittest.TestCase):
    def test_branch_profile_observes_only_the_evaluated_branch_and_loop_records(self):
        src=source('<main><p v-if="flag">{{left}}</p><p v-else>{{right}}</p><i v-for="(row,index) in rows" :key="index">{{row.name}}</i></main>',
            {'flag':False,'left':'one','right':'two','rows':[{'name':'a'}]})
        owner=compile_profiles(src)['owners'][0]
        self.assertTrue(owner['eligible'],owner)
        tokens=profile_plan(owner['plan'],{'flag':False,'left':'one','right':'two','rows':[{'name':'a'}]})['tokens']
        self.assertIn({'path':['flag'],'kind':'value'},tokens)
        self.assertIn({'path':['right'],'kind':'value'},tokens)
        self.assertNotIn({'path':['left'],'kind':'value'},tokens)
        self.assertIn({'path':['rows'],'kind':'iterate'},tokens)
        self.assertIn({'path':['rows',0,'name'],'kind':'value'},tokens)

    def test_missing_array_has_no_iteration_subscription_until_a_successful_profile(self):
        src=source('<main><p>{{record.notes?record.notes.length:0}}</p><i v-for="note in record.notes">{{note}}</i></main>',{'record':{'id':1}})
        plan=compile_profiles(src)['owners'][0]['plan']
        before=profile_plan(plan,{'record':{'id':1}})['tokens']
        self.assertNotIn({'path':['record','notes'],'kind':'iterate'},before)
        self.assertNotIn({'path':['record','notes'],'kind':'length'},before)
        after=profile_plan(plan,{'record':{'id':1,'notes':[]}})['tokens']
        self.assertIn({'path':['record','notes'],'kind':'iterate'},after)
        self.assertIn({'path':['record','notes'],'kind':'length'},after)

    def test_helper_arguments_are_not_mistaken_for_hidden_object_reads_or_guard_values(self):
        src=source('<main>{{format(value)}}</main>',{'value':'a'},'format(value){return value.toUpperCase()}')
        owner=compile_profiles(src)['owners'][0];self.assertTrue(owner['eligible'])
        self.assertEqual(profile_plan(owner['plan'],{'value':'a'})['tokens'],[{'path':['value'],'kind':'value'}])
        self.assertIn('scalar_arguments_required',profile_plan(owner['plan'],{'value':{'name':'a'}})['error'])
        guarded=src.replace('{{format(value)}}','<b v-if="format(value)">{{value}}</b>')
        self.assertFalse(compile_profiles(guarded)['owners'][0]['eligible'])
        hidden=src.replace('return value.toUpperCase()','return this.secret')
        self.assertFalse(compile_profiles(hidden)['owners'][0]['eligible'])
        slice_src=source('<main><i v-for="x in rows.slice(0,1)">{{x}}</i></main>',{'rows':[1,2]})
        self.assertFalse(compile_profiles(slice_src)['owners'][0]['eligible'])

    def test_unknown_computed_dependency_does_not_borrow_a_direct_field_proof(self):
        src=source('<main>{{selected}}</main>',{'flag':True,'a':1,'b':2},computed='selected(){return this.flag?this.a:this.b}')
        owner=compile_profiles(src)['owners'][0]
        self.assertFalse(owner['eligible'])
        self.assertIn('computed_invalidation_contract_required',owner['reason'])

    def test_actual_source_children_compile_without_component_name_branches(self):
        base=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201';rows=json.loads((base/'before/corpus.json').read_bytes())
        counts={}
        for sample in ['TaskManager','MonitoringDashboard']:
            row=next(r for r in rows if r['sample']['id']==sample)
            src=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
            result=compile_profiles(src);self.assertNotIn('error',result)
            counts[sample]=sum(r['eligible'] for r in result['owners'])
            self.assertFalse(result['owners'][0]['eligible'])
            self.assertFalse(result['production_admission'])
        self.assertEqual(counts,{'TaskManager':5,'MonitoringDashboard':5})

    def test_generated_profiles_compose_with_failed_render_recovery_in_the_real_browser(self):
        for preset in (False,True):
            with self.subTest(preset=preset):
                src,target=previous_fixture(preset);owners=compile_profiles(src)['owners']
                self.assertTrue(all(owner['eligible'] for owner in owners),owners)
                root=next(owner for owner in owners if owner['path']=='parent')['plan']
                child=next(owner for owner in owners if owner['path']!='parent')['plan']
                target=target.replace("()=>[{path:['record'],kind:'value'}]",'()=>__sourceProfile(this,'+json.dumps(root)+')')
                target=target.replace("()=>[{path:['record','notes'],kind:'value'},...(Array.isArray(child.data.get('record').notes)?[{path:['record','notes'],kind:'iterate'},{path:['record','notes'],kind:'length'}]:[])]",
                    '()=>__sourceProfile(child,'+json.dumps(child)+')')
                target=target.replace("const san=require('san'),",'const __sourceProfile=('+runtime_helper()+");const san=require('san'),")
                self.assertIn('()=>__sourceProfile(child,',target)
                settings=load_settings(project_root=PROJECT,environ={})
                raw=BrowserEvaluator(settings,profile(settings)).evaluate(src,target,{},[
                    {'name':'fail','type':'click','selector':'.append'}, {'name':'append','type':'click','selector':'.append'},
                    {'name':'replace','type':'click','selector':'.reset'}, {'name':'append-again','type':'click','selector':'.append'}])
                for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
                for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
                    self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])


if __name__=='__main__':unittest.main()
