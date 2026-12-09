'use strict';
// Compose proven READ/WRITE capabilities into existing model-produced native
// San constructors. This is a staged integration, NOT production admission:
// source watches/hooks/model bindings and whole-artifact reentry remain open.
const path=require('node:path'),url=require('node:url'),crypto=require('node:crypto'),
  engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
async function assemble(source,code){
  const result={eligible:false,production_admission:false,diagnostic_waiver_allowed:false,code,
    source_watch_lifecycle_and_model_binding_proven:false,whole_artifact_reentry_proven:false,owners:[]};
  try{
    const specs=require('./v100_profile_specs_stage.cjs').build(source,code),writers=require('./v101_owned_writer_plan_stage.cjs').plan(source,code),
      watches=require('./v103_source_watch_callbacks_stage.cjs').compile(source,code),models=require('./v104_source_model_paths_stage.cjs').compile(source,code),
      bindings=require('./v106_source_method_bindings_stage.cjs').compile(source,code),mounted=require('./v107_source_mounted_stage.cjs').compile(source,code);
    if(!specs.eligible||!writers.eligible)throw Error(specs.error??writers.error??'closed_read_and_writer_plans_required');
    if(!watches.eligible)throw Error(watches.error??'closed_watch_callback_and_effect_graph_required');
    if(!models.eligible)throw Error(models.error??'closed_source_model_write_paths_required');
    if(!bindings.eligible)throw Error(bindings.error??bindings.owners.find(owner=>!owner.eligible)?.reviews?.[0]?.reason??'closed_source_method_bindings_required');
    if(!mounted.eligible)throw Error(mounted.error??'closed_source_mounted_callback_required');
    if(watches.source_sha256!==specs.source_sha256||watches.target_sha256!==specs.target_sha256||watches.runtime_name!==writers.runtime_name
      ||models.source_sha256!==specs.source_sha256||models.target_sha256!==specs.target_sha256
      ||bindings.source_sha256!==specs.source_sha256||bindings.target_sha256!==specs.target_sha256
      ||mounted.source_sha256!==specs.source_sha256||mounted.target_sha256!==specs.target_sha256)
      throw Error('source_watch_plan_input_or_runtime_binding_changed');
    const [{createIdentityDependencies},{createIdentityReadonlyCache},{createSourceOwnerJobs},
      {evaluateIdentityProfile},{installNativeOwnedLists},{createOwnedWriterBridge},{coerceNativeNumberModel},{bindSourceMethods}]=await Promise.all([
      'v94_identity_dependencies_stage.mjs','v95_identity_readonly_cache_stage.mjs','v96_identity_owner_runtime_stage.mjs',
      'v98_identity_profile_runtime_stage.mjs','v99_native_owned_lists_stage.mjs','v101_owned_writer_runtime_stage.mjs','v105_native_number_model_stage.mjs',
      'v106_source_method_bindings_runtime_stage.mjs'
    ].map(name=>import(url.pathToFileURL(path.join(__dirname,name)))));
    const {createProfileOwnerRuntime}=require('./v100_profile_owner_runtime_stage.cjs'),
      {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),
      h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
      d=parse(writers.code),ast=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),
      sa=parser.parse(parse(source).descriptor.script.content,{sourceType:'unambiguous'}),base=d.descriptor.script.loc.start.offset,
      queue=[{source:h.sourceParent(sa),target:parentOf(ast),path:'parent'}],edits=[],configs=[];
    let name='__sourceOwners_'+crypto.createHash('sha256').update(source).digest('hex').slice(0,14);
    while((source+code).includes(name))name+='_';
    function hook(owner,label,start,end=''){
      const existing=h.one(owner,label);
      if(existing){if(!t.isObjectMethod(existing)||existing.async||existing.generator||existing.params.length)throw Error('source_bound_native_hook_shape_required');
        edits.push({start:base+existing.body.start+1,end:base+existing.body.start+1,text:start});
        if(end)edits.push({start:base+existing.body.end-1,end:base+existing.body.end-1,text:';'+end});
      }else edits.push({start:base+owner.start+1,end:base+owner.start+1,text:label+'(){'+start+end+'},'});
    }
    for(const owner of queue){
      const spec=specs.owners.find(row=>row.path===owner.path);if(!spec)throw Error('source_bound_owner_read_spec_missing');
      const watcher=watches.owners.find(row=>row.path===owner.path);if(!watcher?.eligible)throw Error('source_bound_owner_watch_spec_missing');
      const model=models.owners.find(row=>row.path===owner.path);if(!model?.eligible)throw Error('source_bound_owner_model_paths_missing');
      const methods=bindings.owners.find(row=>row.path===owner.path);if(!methods?.eligible)throw Error('source_bound_owner_method_bindings_missing');
      const mount=mounted.owners.find(row=>row.path===owner.path);if(!mount?.eligible)throw Error('source_bound_owner_mounted_spec_missing');
      if(mount.mounted){const attached=h.one(owner.target,'attached');
        edits.push({start:base+attached.body.start+1,end:base+attached.body.start+1,text:'this.'+name+'.mounted(this,()=>{'});
        edits.push({start:base+attached.body.end-1,end:base+attached.body.end-1,text:';});'+(owner.path==='parent'?'this.'+name+'.flushMounted();':'')});
      }else if(owner.path==='parent')hook(owner.target,'attached','this.'+name+'.flushMounted();');
      if(model.template_repairs.length){
        const value=h.one(owner.target,'template')?.value,
          text=value?t.isStringLiteral(value)?value.value:t.isTemplateLiteral(value)&&!value.expressions.length?value.quasis[0].value.cooked:null:d.descriptor.template.content;
        if(crypto.createHash('sha256').update(text).digest('hex')!==model.template_before_sha256)throw Error('source_bound_model_template_witness_changed');
        const literal=t.isTemplateLiteral(value)&&!value.expressions.length?
          '`'+model.repaired_template.replace(/\\/g,'\\\\').replace(/`/g,'\\`').replace(/\$\{/g,'\\${')+'`':JSON.stringify(model.repaired_template);
        edits.push(value?{start:base+value.start,end:base+value.end,text:literal}:
          {start:d.descriptor.template.loc.start.offset,end:d.descriptor.template.loc.end.offset,text:model.repaired_template});
      }
      const config=parser.parseExpression(spec.spec),index=configs.length;
      config.properties.push(t.objectProperty(t.identifier('nested_paths'),t.valueToNode(model.nested_paths)));
      config.properties.push(t.objectProperty(t.identifier('numeric_paths'),t.valueToNode(model.numeric_paths)),
        t.objectProperty(t.identifier('number_model'),t.identifier(name+'Number')));
      config.properties.push(t.objectProperty(t.identifier('watchers'),t.arrayExpression(watcher.watchers.map(item=>t.objectExpression([
        t.objectProperty(t.identifier('field'),t.stringLiteral(item.field)),t.objectProperty(t.identifier('deep'),t.booleanLiteral(item.deep)),
        t.objectProperty(t.identifier('run'),parser.parseExpression('('+item.callback+')'))
      ])))));
      configs.push(engine('@babel/generator').default(config,{comments:false}).code);
      for(const removal of watches.removable_registrations.filter(row=>row.path===owner.path)){
        const original=parser.parse(code.slice(removal.start,removal.end),{sourceType:'unambiguous'}).program.body[0],
          matches=(h.one(owner.target,'inited')?.body.body??[]).filter(statement=>h.same(statement,original));
        if(matches.length!==1||!removal.source_payload_body_match)throw Error('source_bound_native_watch_removal_witness_changed');
        edits.push({start:base+matches[0].start,end:base+matches[0].end,text:''});
      }
      const group=owner.path==='parent'?name+'Make()':'this.parentComponent.'+name;
      hook(owner.target,'compiled','this.'+name+'='+group+';this.'+writers.runtime_name+'='+name+'Bridge(this.'+name+');this.'+name+'Methods='+name+'Bind(this,'+JSON.stringify(methods.methods.map(item=>item.target_method))+');this.'+name+'.prepare(this,'+name+'Specs['+index+']);');
      // Keep existing model bootstrap statements before install. The controller
      // clears pending bootstrap changes before the first actual native render.
      hook(owner.target,'inited','','this.'+name+'Lists='+name+'Lists(this,san);this.'+name+'Off=this.'+name+'.install(this);');
      hook(owner.target,'disposed','','this.'+name+'Off.dispose();this.'+name+'Lists.dispose();this.'+name+'Methods.dispose();'+(owner.path==='parent'?'this.'+name+'.dispose();':''));
      result.owners.push({path:owner.path,fields:spec.fields,owned_fields:spec.owned_fields,
        default_watch_fields:watcher.watchers.map(item=>item.field),complete_watch_effect_methods:watcher.effect_methods,
        source_model_owned_paths:model.nested_paths,source_model_value_semantics_proven:false,
        source_numeric_model_paths:model.numeric_paths,
        source_bound_methods:methods.methods.map(item=>item.target_method),
        source_mounted_post_render:mount.mounted,
        model_attribute_repairs:model.template_repairs,
        source_watch_preserved_without_equivalence_claim:!!h.one(owner.source,'watch'),
        source_lifecycle_preserved_without_equivalence_claim:['mounted','beforeDestroy'].some(label=>h.one(owner.source,label))});
      const registry=h.one(owner.source,'components')?.value;
      if(h.safe(registry))for(const item of registry.properties){const tag=key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,owner.source,tag,false),b=h.registered(ast,owner.target,tag,true);
        if(!a||!b)throw Error('source_bound_registered_owner_pair_missing');queue.push({source:a.object,target:b.object,path:owner.path+'.components.'+tag});}
    }
    const header='\nconst '+name+'Deps=('+createIdentityDependencies.toString()+'),'+name+'Cache=('+createIdentityReadonlyCache.toString()+'),'
      +name+'Jobs=('+createSourceOwnerJobs.toString()+'),'+name+'Runtime=('+createProfileOwnerRuntime.toString()+'),'
      +specs.evaluate_name+'=('+evaluateIdentityProfile.toString()+'),'+name+'Lists=('+installNativeOwnedLists.toString()+'),'
      +name+'Bridge=('+createOwnedWriterBridge.toString()+'),'+name+'Number=('+coerceNativeNumberModel.toString()+'),'+name+'Bind=('+bindSourceMethods.toString()+');const '+name+'Make=()=>'+name+'Runtime(san,'+name+'Deps,'+name+'Cache,'+name+'Jobs),'
      +name+'Specs=['+configs.join(',')+'];\n';
    edits.push({start:base,end:base,text:header});edits.sort((a,b)=>b.start-a.start);
    if(edits.some((edit,index)=>index&&edit.end>edits[index-1].start))throw Error('source_bound_assembly_overlapping_edits');
    let candidate=writers.code;for(const edit of edits)candidate=candidate.slice(0,edit.start)+edit.text+candidate.slice(edit.end);
    const checked=parse(candidate);if(checked.errors.length)throw Error('source_bound_assembly_sfc_parse_failed');
    parser.parse(checked.descriptor.script.content,{sourceType:'unambiguous'});
    return {...result,eligible:true,code:candidate,namespace:name,writer_methods:writers.methods,writer_reviews:writers.reviews,
      source_watch_callbacks_and_effect_graph_bound:true,
      source_sha256:specs.source_sha256,target_input_sha256:specs.target_sha256,
      target_body_lowering_not_full_component_generation:true,source_template_rewritten:false,
      source_or_target_template_rewritten:models.owners.some(owner=>owner.template_repairs.length)};
  }catch(error){return {...result,error:error.message,code};}
}
exports.assemble=assemble;
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));assemble(input.source,input.code).then(result=>process.stdout.write(JSON.stringify(result))).catch(error=>{process.stdout.write(JSON.stringify({eligible:false,error:error.message}));process.exitCode=1})}
