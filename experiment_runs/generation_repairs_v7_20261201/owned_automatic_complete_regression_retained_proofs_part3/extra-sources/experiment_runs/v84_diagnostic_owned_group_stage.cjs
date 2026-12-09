'use strict';
// Diagnostic assembly over existing model-produced San components. Broad root
// and computed dependencies are explicitly UNPROVEN. Never used by production
// dispatch or to clear diagnostics; it exposes integration defects before a
// future closed Source-owner proof. No full Source component/template compiler.
const path=require('node:path'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
const {compileProfiles}=require('./v80_source_template_dependencies_stage.cjs'),{ownerNoticePlan,createOwnerNotice}=require('./v73_owner_notice_routes_stage.cjs'),
  {plan:mutationPlan}=require('./v79_owned_mutation_planner_stage.cjs');
async function assemble(source,code){
  const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),generate=engine('@babel/generator').default,
    h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
    {conditionSnapshotPlan}=engine('./migration_pipeline/utils/source_committed_conditions.cjs');
  const result={eligible:false,production_admission:false,diagnostic_waiver_allowed:false,owners:[],code,
    unsafe_diagnostic_only:true,source_computed_invalidation_proven:false,source_target_template_equivalence_proven:false,
    callback_exception_and_lifecycle_composition_proven:false,whole_artifact_reentry_proven:false};
  try{
    const modules=await Promise.all(['v78_committed_dependency_group_stage.mjs','v71_owned_record_notices_stage.mjs',
      'v80_source_template_profile_runtime_stage.mjs'].map(name=>import(require('node:url').pathToFileURL(path.join(__dirname,name)))));
    const mutation=mutationPlan(source,code);if(mutation.error)throw Error(mutation.error);
    const candidate=mutation.code,profiles=compileProfiles(source),routes=ownerNoticePlan(source,candidate);
    if(profiles.error||!routes.eligible)throw Error(profiles.error??'notice_routes_not_eligible');
    const s=parse(source),d=parse(candidate);if(s.errors.length||d.errors.length||!s.descriptor.script||!d.descriptor.script)throw Error('ordinary_sfc_required');
    const sa=parser.parse(s.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),
      src=h.sourceParent(sa),tar=parentOf(ta),base=d.descriptor.script.loc.start.offset,edits=[],configs=[];
    const prefix='__sourceDiagnosticGroup_v84';if(source.includes(prefix)||candidate.includes(prefix)||h.one(tar,'messages'))throw Error('fresh_diagnostic_namespace_required');
    const queue=[{source:src,target:tar,path:'parent'}],seen=new Set();
    const print=n=>generate(n,{comments:false}).code;
    function callbacks(owner){
      const watch=h.one(owner.source,'watch')?.value;if(!watch)return [];
      // Existing child-native callbacks remain in place only for this diagnostic
      // probe. They are an explicit unproved integration obligation, not waived.
      if(owner.path!=='parent')return [];
      if(!h.safe(watch))throw Error('diagnostic_watch_shape');
      const fields=h.declared(owner.source,true),methods=h.one(owner.source,'methods')?.value;
      function lower(node){
        if(!node||typeof node!=='object')return node;if(Array.isArray(node))return node.map(lower);
        if(t.isCallExpression(node)&&t.isMemberExpression(node.callee)&&!node.callee.computed&&t.isThisExpression(node.callee.object)
          &&h.one(methods,node.callee.property.name))return {...node,arguments:node.arguments.map(lower)};
        if(t.isAssignmentExpression(node)&&t.isMemberExpression(node.left)&&!node.left.computed&&t.isThisExpression(node.left.object)&&fields.has(node.left.property.name))
          throw Error('watch_callback_writer_needs_separate_proof');
        if(t.isMemberExpression(node)&&!node.computed&&t.isThisExpression(node.object)&&fields.has(node.property.name))
          return parser.parseExpression('this.data.get('+JSON.stringify(node.property.name)+')');
        const out={...node};for(const k of t.VISITOR_KEYS[node.type]??[])out[k]=lower(node[k]);return out;
      }
      return watch.properties.map(prop=>{
        const field=key(prop),handler=h.one(prop.value,'handler');
        if(!fields.has(field)||!h.safe(prop.value)||prop.value.properties.some(p=>!['handler','deep'].includes(key(p)))
          ||!t.isBooleanLiteral(h.one(prop.value,'deep')?.value,{value:true})||!t.isObjectMethod(handler)||handler.async||handler.generator||handler.params.some(p=>!t.isIdentifier(p)))throw Error('diagnostic_default_deep_watch_required');
        return '{field:'+JSON.stringify(field)+',deep:true,run:'+print(t.functionExpression(null,handler.params.map(p=>t.cloneNode(p)),lower(handler.body)))+'}';
      });
    }
    function installHook(object,name,prefixCode,suffixCode){
      const hook=h.one(object,name);
      if(hook){if(!t.isObjectMethod(hook)||hook.async||hook.generator||hook.params.length)throw Error('diagnostic_existing_hook_shape');
        edits.push({start:base+hook.body.start+1,end:base+hook.body.start+1,text:prefixCode});
        if(suffixCode)edits.push({start:base+hook.body.end-1,end:base+hook.body.end-1,text:suffixCode});
      }else edits.push({start:base+object.start+1,end:base+object.start+1,text:name+'(){'+prefixCode+suffixCode+'},'});
    }
    for(const owner of queue){
      if(!h.safe(owner.source)||!h.safe(owner.target)||seen.has(owner.target))throw Error('diagnostic_owner_pair_unproven');seen.add(owner.target);
      const registry=h.one(owner.source,'components')?.value;
      if(h.safe(registry))for(const p of registry.properties){const tag=key(p).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),x=h.registered(sa,owner.source,tag,false),y=h.registered(ta,owner.target,tag,true);
        if(!x||!y)throw Error('diagnostic_registration_mismatch');queue.push({source:x.object,target:y.object,path:owner.path+'.components.'+tag});}
      const index=configs.length,profile=profiles.owners.find(p=>p.path===owner.path),route=routes.owners.find(p=>p.path===owner.path);
      if(!route)throw Error('diagnostic_owner_notice_missing');
      const field=prefix+'_view'+index,property=h.one(owner.target,'template')?.value,
        template=property?t.isStringLiteral(property)?property.value:t.isTemplateLiteral(property)&&!property.expressions.length?property.quasis[0].value.cooked:null:
          owner.path==='parent'?d.descriptor.template?.content:null;
      if(typeof template!=='string')throw Error('diagnostic_target_template_required');
      const targetFields=[...h.declared(owner.target,false),...(h.one(owner.target,'computed')?.value?.properties??[]).map(key)];
      const condition=conditionSnapshotPlan(template,{field,fields:targetFields,methods:owner.target.properties.filter(t.isObjectMethod).map(key)},engine);
      if(!condition.eligible||condition.required_methods.length)throw Error('diagnostic_condition_contract_required:'+condition.reason);
      if(condition.edits.length)edits.push(property?{start:base+property.start,end:base+property.end,text:JSON.stringify(condition.template)}:
        {start:d.descriptor.template.loc.start.offset,end:d.descriptor.template.loc.end.offset,text:condition.template});
      configs.push('{fields:'+JSON.stringify(route.fields)+',routes:'+JSON.stringify(route.routes)+',profile:'+JSON.stringify(profile?.eligible?profile.plan:null)
        +',broadFields:'+JSON.stringify(targetFields)+',snapshot:'+condition.getter+',view:'+JSON.stringify(field)+'}');
      result.owners.push({path:owner.path,source_profile_proven:profile?.eligible===true,
        unsafe_broad_dependency_fallback:profile?.eligible!==true,condition_count:condition.conditions.length,
        native_child_watch_or_hook_preserved_without_equivalence_claim:owner.path!=='parent'});
      if(owner.path==='parent'){
        if(h.one(owner.target,'watch'))throw Error('existing_parent_watch_requires_removal_proof');
        installHook(owner.target,'inited',
          'this.'+prefix+'=__v84MakeGroup();this.__sourceOwnedRecords_v79=__v84MakeRecords();const records=this.__sourceOwnedRecords_v79;this.__v84Register=(component,index,watchers)=>{const conf=__v84Configs[index];component.data.set(conf.view,conf.snapshot(component),{silent:true});const view=this.'+prefix+'.register(component,watchers,()=>component.data.set(conf.view,conf.snapshot(component),{silent:true}),()=>conf.profile?__v84Profile(component,conf.profile):conf.broadFields.flatMap(field=>[{path:[field],kind:"value"},{path:[field],kind:"iterate"},{path:[field],kind:"length"}]));const off=records.register(component,conf.fields,__v84Notice(component,conf.routes));component.__v84Off=()=>{off();view.dispose()}};this.__v84Register(this,0,['+callbacks(owner).join(',')+']);','');
        installHook(owner.target,'disposed','this.__v84Off();this.__sourceOwnedRecords_v79.dispose();this.'+prefix+'.dispose();','');
        edits.push({start:base+owner.target.start+1,end:base+owner.target.start+1,text:'messages:{__v84Register(event){this.__v84Register(event.value.component,event.value.index,[])}},'});
      }else{
        installHook(owner.target,'inited','', 'this.dispatch("__v84Register",{component:this,index:'+index+'});');
        installHook(owner.target,'disposed','if(this.__v84Off)this.__v84Off();','');
      }
    }
    // Mutation proposals have an explicit receiver binding; do not install a
    // module singleton registry shared by unrelated component instances.
    let transformed=candidate;
    // A source/target collision was rejected by the mutation planner; occurrences
    // below are exclusively its generated call receivers, not business strings.
    const mutationAst=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),traverse=engine('@babel/traverse').default;
    traverse(mutationAst,{CallExpression(p){const c=p.node.callee;if(t.isMemberExpression(c)&&!c.computed&&t.isIdentifier(c.object,{name:'__sourceOwnedRecords_v79'}))
      edits.push({start:base+c.object.start,end:base+c.object.end,text:'this.__sourceOwnedRecords_v79'});}});
    const header='\nconst __v84MakeGroup=('+modules[0].createDeferredRenderGroup.toString()+'),__v84MakeRecords=('+modules[1].createOwnedRecordNotices.toString()+'),__v84Profile=('+modules[2].evaluateSourceProfile.toString()+'),__v84Notice=('+createOwnerNotice.toString()+');const __v84Configs=['+configs.join(',')+'];\n';
    edits.push({start:base,end:base,text:header});edits.sort((a,b)=>b.start-a.start);
    for(let i=1;i<edits.length;i++)if(edits[i].end>edits[i-1].start)throw Error('diagnostic_edits_overlap');
    for(const e of edits)transformed=transformed.slice(0,e.start)+e.text+transformed.slice(e.end);
    const checked=parse(transformed);if(checked.errors.length)throw Error('diagnostic_emitted_sfc_invalid');parser.parse(checked.descriptor.script.content,{sourceType:'unambiguous'});
    return {...result,eligible:true,code:transformed,mutation_sites:mutation.edits.length,
      mutation_methods:mutation.methods.map(p=>p.method),no_full_source_component_conversion:true,
      no_external_runtime_imports_added:true,original_source_modified:false};
  }catch(error){return {...result,error:error.message};}
}
exports.assemble=assemble;
if(require.main===module){const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));assemble(p.source,p.code).then(r=>process.stdout.write(JSON.stringify(r))).catch(e=>process.stdout.write(JSON.stringify({error:e.message})));}
