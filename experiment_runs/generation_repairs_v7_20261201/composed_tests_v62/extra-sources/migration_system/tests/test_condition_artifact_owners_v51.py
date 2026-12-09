"""Apply the generic staged grammar to every actual remaining component owner."""
import json
import subprocess
import unittest
from test_modular_system import PROJECT


class ConditionArtifactOwnerTests(unittest.TestCase):
    def test_all_actual_parent_and_inline_templates_use_the_same_compiler(self):
        script=r'''const fs=require('fs'),{pathToFileURL}=require('url'),p=JSON.parse(fs.readFileSync(0,'utf8'));
(async()=>{const api=await import(pathToFileURL(p.stage)),parser=require('@babel/parser'),traverse=require('@babel/traverse').default,t=require('@babel/types'),{createHash}=require('crypto');
const results=[];
for(const sample of p.samples){
 const code=fs.readFileSync(p.root+'/'+sample+'/candidate.san','utf8'),parsed=require('@vue/compiler-sfc').parse(code).descriptor;
 const ast=parser.parse(parsed.script.content,{sourceType:'unambiguous'});let n=0;
 traverse(ast,{CallExpression(q){
  if(!t.isMemberExpression(q.node.callee)||q.node.callee.object.name!=='san'||q.node.callee.property.name!=='defineComponent'||!t.isObjectExpression(q.node.arguments[0]))return;
  const obj=q.node.arguments[0],key=r=>r.key?.name??r.key?.value,prop=name=>obj.properties.find(r=>key(r)===name);
  const owner=q.parentPath.isVariableDeclarator()?q.parentPath.node.id.name:'parent';let template=prop('template')?.value;
  if(t.isStringLiteral(template))template=template.value;
  else if(t.isTemplateLiteral(template)&&!template.expressions.length)template=template.quasis.map(r=>r.value.cooked).join('');
  else template=parsed.template?.content??'';
  const fields=new Set(),factory=prop('initData');
  for(const statement of factory?.body?.body??[])if(t.isReturnStatement(statement)&&t.isObjectExpression(statement.argument))
   for(const r of statement.argument.properties)if(key(r))fields.add(key(r));
  for(const name of ['computed','dataTypes'])for(const r of prop(name)?.value?.properties??[])if(key(r))fields.add(key(r));
  const plan=api.conditionSnapshotPlan(template,{field:'__ownerSnapshot_'+n++,fields:[...fields],methods:obj.properties.filter(t.isObjectMethod).map(key)},require);
  const {getter,template:compiled,...receipt}=plan;
  results.push({sample,owner,template_sha256:createHash('sha256').update(template).digest('hex'),...receipt});
 }});
}
process.stdout.write(JSON.stringify(results));})().catch(e=>{console.error(e);process.exitCode=1});'''
        root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201/frontend_v44_remaining_three'
        proc=subprocess.run(['node','-e',script],cwd=PROJECT/'engine',input=json.dumps({
            'stage':str(PROJECT.parent/'experiment_runs/v48_condition_snapshot_stage.mjs'),
            'root':str(root),'samples':['TaskManager','MonitoringDashboard','analytics_dashboard']}),
            text=True,encoding='utf8',capture_output=True,check=True,timeout=30)
        results=json.loads(proc.stdout)
        self.assertEqual(len(results),19)
        self.assertEqual(sum(len(r.get('conditions',[])) for r in results),15)
        self.assertEqual({sample:sum(r['sample']==sample for r in results) for sample in
                          ('TaskManager','MonitoringDashboard','analytics_dashboard')},
                         {'TaskManager':6,'MonitoringDashboard':8,'analytics_dashboard':5})
        for row in results:
            with self.subTest(sample=row['sample'],owner=row['owner']):
                self.assertTrue(row['eligible'],row.get('reason'))
                self.assertFalse(row['production_admission'])
                self.assertFalse(row['business_code_modified'])
                self.assertEqual(row['required_methods'],[])
                self.assertTrue(all(0<=e['start']<=e['end'] for e in row['edits']))


if __name__=='__main__':unittest.main()
