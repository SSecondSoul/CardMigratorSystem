'use strict';
// Vue Options methods carry stable instance receivers. Establish complete
// method/capture witnesses before binding the corresponding native San methods.
const path=require('node:path'),crypto=require('node:crypto'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json')),
  {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),traverse=engine('@babel/traverse').default,
  h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
  {normalize}=engine('./migration_pipeline/utils/source_parent_watch_semantics.cjs'),{inspection}=require('./v101_owned_writer_plan_stage.cjs');
function compile(source,code){
  const result={eligible:false,production_admission:false,owners:[],source_or_target_rewritten:false,
    source_lifecycle_order_or_cleanup_proven:false,whole_artifact_reentry_proven:false};
  try{
    const s=parse(source),d=parse(code);
    if(s.errors.length||d.errors.length||!s.descriptor.script||!d.descriptor.script)throw Error('source_method_ordinary_sfc_pair_required');
    const sa=parser.parse(s.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),
      queue=[{source:h.sourceParent(sa),target:parentOf(ta),path:'parent'}],globals=new Set([
        'undefined','NaN','Infinity','Math','Date','Number','String','Boolean','Object','Array','JSON','Promise',
        'setTimeout','clearTimeout','setInterval','clearInterval','console','localStorage','window','document','Blob','URL','Notification','Event','confirm','alert','prompt'
      ]),reserved=new Set(['data','watch','fire','un','on','ref','dispatch','_update','_toPhase','compiled','inited','attached','detached','disposed','constructor','__proto__','prototype']);
    for(const ast of [sa,ta])traverse(ast,{Program(p){if([...globals].some(name=>p.scope.hasOwnBinding(name)))throw Error('source_method_global_namespace_shadowed')}});
    function audit(method){const file=t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(method,true)]))]));
      traverse(file,{ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)&&!globals.has(p.node.name))throw Error('source_method_external_capture_unproven:'+p.node.name)}});
    }
    for(const owner of queue){
      const fields=h.declared(owner.source,true),methods=h.one(owner.source,'methods')?.value,
        row={path:owner.path,methods:[],eligible:true,reviews:[]};result.owners.push(row);
      for(const getter of h.one(owner.source,'computed')?.value?.properties??[])fields.add(key(getter));
      if(methods&&!h.safe(methods))throw Error('source_method_plain_registry_required');
      for(const method of methods?.properties??[]){const name=key(method),targetName=name==='initData'?'initDataImpl':name,target=h.one(owner.target,targetName);
        try{
          if(reserved.has(targetName)||!t.isObjectMethod(method)||!t.isObjectMethod(target)||method.generator||target.generator)
            throw Error('source_method_native_namespace_or_shape_unproven');
          audit(method);audit(target);
          if(inspection.canonical(normalize(method,fields))!==inspection.canonical(inspection.restored(target,fields,method)))
            throw Error('source_method_complete_body_mismatch');
          row.methods.push({source_method:name,target_method:targetName,complete_body_and_lexical_capture_bound:true});
        }catch(error){row.eligible=false;row.reviews.push({method:name,reason:error.message});}
      }
      const registry=h.one(owner.source,'components')?.value;
      if(h.safe(registry))for(const item of registry.properties){const tag=key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,owner.source,tag,false),b=h.registered(ta,owner.target,tag,true);
        if(!a||!b)throw Error('source_method_registered_owner_pair_missing');queue.push({source:a.object,target:b.object,path:owner.path+'.components.'+tag});}
    }
    return {...result,eligible:result.owners.every(row=>row.eligible),source_sha256:crypto.createHash('sha256').update(source).digest('hex'),
      target_sha256:crypto.createHash('sha256').update(code).digest('hex')};
  }catch(error){return {...result,error:error.message};}
}
exports.compile=compile;
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(compile(input.source,input.code)));}
