'use strict';
// Match the complete Source mounted callback before moving the EXISTING native
// San attached body to its owner post-render queue. Cleanup is not certified.
const path=require('node:path'),crypto=require('node:crypto'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json')),
  {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),traverse=engine('@babel/traverse').default,
  h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
  {normalize}=engine('./migration_pipeline/utils/source_parent_watch_semantics.cjs'),{inspection}=require('./v101_owned_writer_plan_stage.cjs'),
  captureGuard=require('./v107_mounted_capture_guard_stage.cjs');
function compile(source,code){
  const result={eligible:false,production_admission:false,owners:[],cleanup_order_and_errors_proven:false,source_or_target_rewritten:false};
  try{
    const s=parse(source),d=parse(code);
    if(s.errors.length||d.errors.length||!s.descriptor.script||!d.descriptor.script)throw Error('source_mounted_ordinary_sfc_pair_required');
    const sa=parser.parse(s.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),
      queue=[{source:h.sourceParent(sa),target:parentOf(ta),path:'parent'}];
    for(const owner of queue){
      const sourceHook=h.one(owner.source,'mounted'),targetHook=h.one(owner.target,'attached'),fields=h.declared(owner.source,true),
        row={path:owner.path,mounted:!!sourceHook,complete_body_bound:false,eligible:false};result.owners.push(row);
      for(const getter of h.one(owner.source,'computed')?.value?.properties??[])fields.add(key(getter));
      if(sourceHook){
        if(!t.isObjectMethod(sourceHook)||!t.isObjectMethod(targetHook)||sourceHook.async||targetHook.async||sourceHook.generator||targetHook.generator
          ||sourceHook.params.length||targetHook.params.length)throw Error('source_mounted_default_sync_shape_required');
        captureGuard.verify(sa,sourceHook);
        captureGuard.verify(ta,targetHook);
        const clone=t.cloneNode(targetHook,true),file=t.file(t.program([t.expressionStatement(t.objectExpression([clone]))]));
        if(h.one(h.one(owner.source,'methods')?.value,'initData')&&h.one(owner.target,'initDataImpl'))
          traverse(file,{CallExpression(p){if(t.isMemberExpression(p.node.callee)&&!p.node.callee.computed&&t.isThisExpression(p.node.callee.object)
            &&t.isIdentifier(p.node.callee.property,{name:'initDataImpl'}))p.node.callee.property=t.identifier('initData')}});
        if(inspection.canonical(normalize(sourceHook,fields))!==inspection.canonical(inspection.restored(clone,fields,sourceHook)))
          throw Error('source_mounted_complete_body_mismatch');
        row.complete_body_bound=true;row.eligible=true;
      }else{
        if(targetHook&&(!t.isObjectMethod(targetHook)||targetHook.body.body.length))throw Error('source_mounted_unmatched_target_hook');
        row.eligible=true;
      }
      const registry=h.one(owner.source,'components')?.value;
      if(h.safe(registry))for(const item of registry.properties){const tag=key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,owner.source,tag,false),b=h.registered(ta,owner.target,tag,true);
        if(!a||!b)throw Error('source_mounted_registered_pair_missing');queue.push({source:a.object,target:b.object,path:owner.path+'.components.'+tag});}
    }
    return {...result,eligible:true,source_sha256:crypto.createHash('sha256').update(source).digest('hex'),target_sha256:crypto.createHash('sha256').update(code).digest('hex')};
  }catch(error){return {...result,error:error.message};}
}
exports.compile=compile;
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(compile(input.source,input.code)));}
