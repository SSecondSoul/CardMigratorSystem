'use strict';
// Compose existing Target condition snapshots with automatically derived Source
// subscriptions. This does not install hooks, admit lifecycle effects or waive
// any production diagnostic, nor synthesize a Source component.
const path=require('node:path'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
const {compileProfiles}=require('./v80_source_template_dependencies_stage.cjs');
function plan(source,code){
  const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
    {conditionSnapshotPlan}=engine('./migration_pipeline/utils/source_committed_conditions.cjs');
  const result={production_admission:false,owners:[],code,edits:[],hook_installation_proven:false};
  try{
    const profiles=compileProfiles(source);if(profiles.error)throw Error(profiles.error);
    const d=parse(code);if(d.errors.length||!d.descriptor.script)throw Error('target_sfc_shape');
    const script=d.descriptor.script,ast=parser.parse(script.content,{sourceType:'unambiguous'}),root=parentOf(ast);
    const queue=[{object:root,path:'parent'}],seen=new Set();
    for(const owner of queue){
      if(!h.safe(owner.object)||seen.has(owner.object))throw Error('target_owner_occurrence_unproven');seen.add(owner.object);
      const registry=h.one(owner.object,'components')?.value;
      if(h.safe(registry))for(const reg of registry.properties){
        const tag=key(reg).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),child=h.registered(ast,owner.object,tag,true);
        if(!child)throw Error('target_child_registration_unproven');queue.push({object:child.object,path:owner.path+'.components.'+tag});
      }
      const profile=profiles.owners.find(p=>p.path===owner.path),row={path:owner.path,eligible:false};result.owners.push(row);
      if(!profile?.eligible){row.reason=profile?.reason??'source_owner_profile_missing';continue;}
      const property=h.one(owner.object,'template')?.value,template=property?
        t.isStringLiteral(property)?property.value:t.isTemplateLiteral(property)&&!property.expressions.length?property.quasis[0].value.cooked:null:
        owner.path==='parent'?d.descriptor.template?.content:null;
      if(typeof template!=='string'){row.reason='target_template_literal_required';continue;}
      const fields=[...h.declared(owner.object,false),...(h.one(owner.object,'computed')?.value?.properties??[]).map(key)];
      const field='__sourceCommittedView_'+engine('crypto').createHash('sha256').update(source+'\0'+owner.path).digest('hex').slice(0,12);
      if(code.includes(field)||source.includes(field)){row.reason='source_view_field_collision';continue;}
      const conditions=conditionSnapshotPlan(template,{field,fields,methods:owner.object.properties.filter(t.isObjectMethod).map(key)},engine);
      if(!conditions.eligible||conditions.required_methods.length){row.reason=conditions.reason??'condition_callback_proof_required';continue;}
      Object.assign(row,{eligible:true,profile:profile.plan,field,condition_getter:conditions.getter,
        condition_count:conditions.conditions.length,source_target_template_equivalence_proven:false,
        ordinary_state_and_intrinsic_binding_proven:false});
      if(conditions.edits.length){
        result.edits.push(property?{start:script.loc.start.offset+property.start,end:script.loc.start.offset+property.end,replacement:JSON.stringify(conditions.template)}:
          {start:d.descriptor.template.loc.start.offset,end:d.descriptor.template.loc.end.offset,replacement:conditions.template});
      }
    }
    result.edits.sort((a,b)=>b.start-a.start);let candidate=code;
    for(const edit of result.edits)candidate=candidate.slice(0,edit.start)+edit.replacement+candidate.slice(edit.end);
    const check=parse(candidate);if(check.errors.length)throw Error('emitted_target_parse_failed');
    parser.parse(check.descriptor.script.content,{sourceType:'unambiguous'});result.code=candidate;return result;
  }catch(error){return {...result,edits:[],code,error:error.message};}
}
exports.plan=plan;
if(require.main===module){const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(plan(p.source,p.code)));}
