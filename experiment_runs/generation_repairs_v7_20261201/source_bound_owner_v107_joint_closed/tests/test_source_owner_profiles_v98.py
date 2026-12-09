"""Automatic per-owner read plans retain complete fresh render/helper proofs."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_identity_readonly_cache_v95 import actual
from test_readonly_dependency_trace_v89 import propose
from card_migration_system.adapters.ssm import _environment
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile,browser_executable

MODULE=PROJECT.parent/'experiment_runs/v98_source_owner_profiles_stage.cjs'
RUNNER=PROJECT.parent/'experiment_runs/v98_compare_owner_profile_stage.mjs'


def compile_profile(source,target):
    proc=subprocess.run(['node',str(MODULE)],input=json.dumps(dict(source=source,code=target)).encode(),
        capture_output=True,cwd=PROJECT,env=_environment(),timeout=90)
    if proc.returncode:raise AssertionError(proc.stderr.decode('utf8','replace')[:800])
    return json.loads(proc.stdout)


def normalize_render(source,target):
    script="""const p=JSON.parse(require('fs').readFileSync(0,'utf8')),path=require('path'),
r=require('module').createRequire(path.join(process.argv[1],'engine/package.json'));
process.stdout.write(r('./migration_pipeline/utils/source_render_dependency_semantics.cjs').run({vue:p.source,code:p.code,repair:true}).code);"""
    return subprocess.run(['node','-e',script,str(PROJECT)],input=json.dumps(dict(source=source,code=target)),capture_output=True,
        text=True,encoding='utf8',check=True,timeout=30).stdout


def fixture():
    fields="rows:[],flag:false"
    getter="selected(){return this.flag?this.rows.filter(row=>row.done):this.rows}"
    method="count(kind){if(kind==='done')return this.rows.filter(row=>row.done).length;return this.rows.length}"
    body="<main><b>{{count('done')}}</b><ul v-if=\"flag\"><li v-for=\"row in selected\" :key=\"row.id\">{{label(row.title)}}</li></ul><p v-else>{{rows.length}}</p></main>"
    source='<template>'+body+'</template><script>module.exports={data(){return {'+fields+'}},computed:{'+getter+'},methods:{'+method+",label(title){return title.toUpperCase()}}}</script>"
    target_body=body.replace("count('done')","count('done')").replace('v-if','s-if').replace('v-else','s-else').replace('v-for="row in selected" :key="row.id"','s-for="row in selected trackby row.id"')
    target='<template>'+target_body+'</template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {'+fields+'}},'+method.replace('this.rows',"this.data.get('rows')")+",label(title){return title.toUpperCase()}})</script>"
    return source,normalize_render(source,propose(source,target))


def compare(source,target,state):
    settings=load_settings(project_root=PROJECT,environ={})
    request=dict(project=str(PROJECT),source=source,code=target,state=state,executable=browser_executable(profile(settings)['browser']))
    proc=subprocess.run(['node',str(RUNNER)],input=json.dumps(request).encode(),capture_output=True,cwd=PROJECT,
        env=_environment(),timeout=60)
    result=json.loads(proc.stdout)
    if proc.returncode:raise AssertionError(result)
    return result


class SourceOwnerProfilesTests(unittest.TestCase):
    def test_actual_all_fourteen_owner_read_plans_are_derived_without_component_name_configuration(self):
        for sample,total in [('TaskManager',6),('MonitoringDashboard',8)]:
            with self.subTest(sample=sample):
                source,target=actual(sample);result=compile_profile(source,target)
                self.assertTrue(result['eligible'],[(o['path'],o.get('reason')) for o in result['owners']])
                self.assertEqual(len(result['owners']),total)
                self.assertFalse(result['production_admission'])
                self.assertFalse(result['whole_artifact_proven'])
                self.assertFalse(result['source_or_target_rewritten'])
                for owner in result['owners']:
                    for method in owner['methods'].values():
                        self.assertTrue(method['fresh_target_render_graph_verified'])
                        self.assertTrue(method['target_methods'])

    def test_original_template_render_tracker_matches_profile_for_active_and_inactive_branches(self):
        source,target=fixture();rows=[{'id':1,'title':'alpha','done':False},{'id':2,'title':'beta','done':True}]
        for flag in (False,True):
            with self.subTest(flag=flag):
                result=compare(source,target,{'rows':rows,'flag':flag})
                self.assertTrue(result['tokens_equal'],result)
                self.assertTrue(result['computed_runs_equal'],result)
                self.assertFalse(result['target_renderer_composition_proven'])

    def test_empty_array_does_not_execute_loop_body_or_create_record_subscriptions(self):
        source,target=fixture();result=compare(source,target,{'rows':[],'flag':True})
        self.assertTrue(result['tokens_equal'],result)
        self.assertTrue(result['computed_runs_equal'],result)
        self.assertFalse(any(len(row['path'])>1 and row['path'][0]=='rows' for row in result['target_tokens']))

    def test_changed_private_render_body_cannot_keep_source_owned_method_binding(self):
        source,target=fixture();changed=target.replace('row.done','!row.done')
        self.assertTrue(changed!=target)
        result=compile_profile(source,changed)
        self.assertFalse(result['eligible'],result)

    def test_missing_computed_body_and_changed_input_only_formatter_are_not_waived(self):
        source,target=fixture()
        changed=target.replace('return title.toUpperCase()',"return 'changed'")
        result=compile_profile(source,changed)
        self.assertFalse(result['eligible'])
        self.assertIn('input_only_target_body_match_required',result['owners'][0]['reason'])
        source='<template><p>{{selected}}</p></template><script>module.exports={data(){return {value:1}},computed:{selected(){return this.value}}}</script>'
        target='<template><p>{{selected}}</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {value:1}}})</script>'
        self.assertFalse(compile_profile(source,target)['eligible'])

    def test_unknown_control_flow_method_value_is_not_replaced_by_dummy_truthiness(self):
        source,target=fixture()
        source=source.replace('v-if="flag"',"v-if=\"count('done')\"")
        target=target.replace('s-if="flag"',"s-if=\"count('done')\"")
        target=normalize_render(source,target)
        result=compile_profile(source,target)
        self.assertFalse(result['eligible'])
        self.assertIn('source_control_call_observer_unproven',result['owners'][0]['reason'])

    def test_shadowed_native_namespace_is_rejected_and_source_script_is_never_executed_in_node(self):
        source,target=fixture()
        result=compile_profile(source,target.replace('const san=',"const Math={};const san="))
        self.assertFalse(result['eligible']);self.assertIn('intrinsic_binding',result['error'])
        source='<template><p>{{value}}</p></template><script>throw new Error("SOURCE_MUST_NOT_EXECUTE_IN_NODE");module.exports={data(){return {value:1}}}</script>'
        target='<template><p>{{value}}</p></template><script>const san=require("san");module.exports=san.defineComponent({initData(){return {value:1}}})</script>'
        result=compile_profile(source,target)
        self.assertTrue(result['eligible'],result)
        self.assertFalse(result['production_admission'])

    def test_public_export_alias_or_after_export_mutation_cannot_borrow_an_initial_object_proof(self):
        source,target=fixture()
        for changed_source,changed_target in [
                (source.replace('</script>',';module.exports.methods.count=()=>123;</script>'),target),
                (source,target.replace('</script>',';const escaped=module.exports;</script>'))]:
            result=compile_profile(changed_source,changed_target)
            self.assertFalse(result['eligible'])
            self.assertIn('export_namespace_escape',result['error'])


if __name__=='__main__':unittest.main()
