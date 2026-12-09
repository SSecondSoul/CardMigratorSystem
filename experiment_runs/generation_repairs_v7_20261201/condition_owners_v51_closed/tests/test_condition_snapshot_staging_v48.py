"""Generic conditional scope compilation; no production admission yet."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT
from test_group_deferred_render_probe_v47 import fixture
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom

STAGE=PROJECT.parent/'experiment_runs/v48_condition_snapshot_stage.mjs'


def propose(template,fields,methods=(),data=None):
    program=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),plan=api.conditionSnapshotPlan(p.template,{field:'__viewFlags',fields:p.fields,methods:p.methods},require);
if(plan.eligible&&p.data!==null){const getter=eval('('+plan.getter+')');plan.value=getter({data:{get:key=>p.data[key]}})}
process.stdout.write(JSON.stringify(plan));})().catch(e=>{console.error(e);process.exitCode=1});'''
    p=subprocess.run(['node','-e',program],cwd=PROJECT/'engine',input=json.dumps(dict(stage=str(STAGE),template=template,fields=fields,methods=methods,data=data)),
        text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
    return json.loads(p.stdout)


class ConditionSnapshotStageTests(unittest.TestCase):
    def test_if_else_chain_and_nested_guards_keep_unselected_branches_unevaluated(self):
        template='''<main><section s-if="record"><b s-if="record.value > 0">positive</b><b s-else>zero</b></section><section s-elif="mode === 'empty'">empty</section><section s-else>other</section></main>'''
        plan=propose(template,['record','mode'],data={'record':None,'mode':'empty'})
        self.assertTrue(plan['eligible'],plan.get('reason'))
        self.assertFalse(plan['production_admission'])
        self.assertEqual(plan['value'],{'if0':False,'if2':True})
        self.assertIn('s-if="__viewFlags[\'if0\']"',plan['template'])
        self.assertNotIn('record.value > 0',plan['template'])

    def test_nested_loop_aliases_and_generated_indices_address_the_correct_item(self):
        template='''<main><section s-for="group in groups trackby group.id"><b s-if="group.enabled">group</b><i s-for="row in group.rows trackby row.id"><span s-if="row.active &amp;&amp; group.enabled">row</span></i></section></main>'''
        data={'groups':[{'id':1,'enabled':True,'rows':[{'id':3,'active':True},{'id':4,'active':False}]},
                        {'id':2,'enabled':False,'rows':[{'id':5,'active':True}]}]}
        plan=propose(template,['groups'],data=data)
        self.assertTrue(plan['eligible'],plan.get('reason'))
        self.assertEqual(plan['value']['for0']['0']['if1'],True)
        self.assertEqual(plan['value']['for0']['0']['for2']['0']['if3'],True)
        self.assertEqual(plan['value']['for0']['0']['for2']['1']['if3'],False)
        self.assertEqual(plan['value']['for0']['1']['for2']['0']['if3'],False)
        self.assertIn('group,__viewFlags_index',plan['template'])
        self.assertIn('row,__viewFlags_index',plan['template'])

    def test_same_named_nested_aliases_are_hygienically_shadowed(self):
        template='''<main><div s-for="row in rows"><section s-for="row in row.children"><b s-if="row.enabled">yes</b></section></div></main>'''
        plan=propose(template,['rows'],data={'rows':[{'children':[{'enabled':True}]}]})
        self.assertTrue(plan['eligible'],plan.get('reason'))
        self.assertTrue(plan['value']['for0']['0']['for1']['0']['if2'])

    def test_unknown_calls_writes_shadow_collision_and_ambiguous_loop_precedence_refuse(self):
        for template in ('<div s-if="unknown(value)">x</div>','<div s-if="value = 1">x</div>',
                         '<div s-if="value.constructor()">x</div>','<div s-if="__viewFlags">x</div>',
                         '<div s-for="row in rows" s-if="row.enabled">x</div>'):
            with self.subTest(template=template):self.assertFalse(propose(template,['value','rows'])['eligible'])

    def test_generic_emission_replaces_the_previous_handwritten_form_view_flag(self):
        source,target,_=fixture(False)
        original=target.split('<template>',1)[1].split('</template>',1)[0]
        plan=propose(original,['visible','saved','state','trace'])
        self.assertTrue(plan['eligible'],plan.get('reason'))
        target=target.replace(original,plan['template'],1)
        target=target.replace('const __createGroup=','const __snapshot=('+plan['getter']+');const __createGroup=',1)
        target=target.replace('visible:true,__viewVisible:true,','visible:true,__viewFlags:{if0:true},')
        target=target.replace("this.data.set('__viewVisible',this.data.get('visible'),{silent:true,force:true})",
                              "this.data.set('__viewFlags',__snapshot(this),{silent:true,force:true})")
        settings=load_settings(project_root=PROJECT,environ={})
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(source,target,{},[
            {'name':'edit-form','type':'input','selector':'.draft','value':'edited'},
            {'name':'failed-save','type':'click','selector':'.save'},
            {'name':'recovered','type':'click','selector':'.recover'},
        ])
        for side in ('vue','san'):self.assertEqual(len(raw[side]['errors']),1,raw[side]['errors'])
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            self.assertEqual(compare_dom(a['dom'],b['dom'])['raw_metric']['distance'],0,a['name'])
            self.assertEqual([r['value'] for r in a['styles'] if r['tag']=='input'],[r['value'] for r in b['styles'] if r['tag']=='input'])


if __name__=='__main__':unittest.main()
