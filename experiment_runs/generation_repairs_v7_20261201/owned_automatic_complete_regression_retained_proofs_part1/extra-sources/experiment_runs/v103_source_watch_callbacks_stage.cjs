'use strict';
// Source-derived default-async watcher callbacks + transitive method witnesses.
// This plans callback/registration repairs only. Native scheduling, hooks and a
// complete regenerated San artifact must still be admitted together.
const path=require('node:path'),crypto=require('node:crypto'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json')),
  {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),traverse=engine('@babel/traverse').default,generate=engine('@babel/generator').default,
  h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
  {normalize}=engine('./migration_pipeline/utils/source_parent_watch_semantics.cjs'),{inspection}=require('./v101_owned_writer_plan_stage.cjs');
const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object),
  print=node=>generate(h.clean(node),{compact:true,comments:false}).code;
function compile(source,code){
  const result={eligible:false,production_admission:false,code_unchanged:true,owners:[],removable_registrations:[],
    source_scheduler_and_lifecycle_proven:false,whole_artifact_reentry_proven:false};
  try{
    const s=parse(source),d=parse(code);
    if(s.errors.length||d.errors.length||!s.descriptor.script||!d.descriptor.script)throw Error('source_watch_ordinary_sfc_pair_required');
    const sa=parser.parse(s.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),
      base=d.descriptor.script.loc.start.offset,queue=[{source:h.sourceParent(sa),target:parentOf(ta),path:'parent'}];
    const globals=new Set(['undefined','NaN','Infinity','Date','Math','Object','Array','Number','String','Boolean','JSON','Promise',
      'localStorage','console','setTimeout','clearTimeout','setInterval','clearInterval','Notification']);
    for(const ast of [sa,ta])traverse(ast,{Program(p){
      if([...globals].some(name=>p.scope.hasOwnBinding(name)))throw Error('source_watch_global_namespace_shadowed');
    }});
    function audit(fn){
      const file=t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(fn,true)]))]));
      traverse(file,{ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)&&!globals.has(p.node.name))
        throw Error('source_watch_external_lexical_capture_unproven:'+p.node.name);
      },ThisExpression(p){if(!p.parentPath.isMemberExpression()||p.key!=='object')throw Error('source_watch_instance_escape_unproven')},
        AssignmentExpression(p){check(p.node.left)},UpdateExpression(p){check(p.node.argument)},UnaryExpression(p){if(p.node.operator==='delete')check(p.node.argument)}});
      function check(node){while(t.isMemberExpression(node))node=node.object;
        if(t.isIdentifier(node)&&globals.has(node.name))throw Error('source_watch_native_namespace_mutation_unproven');}
    }
    let runtimeName='__sourceOwnedWriter_'+crypto.createHash('sha256').update(source).digest('hex').slice(0,14);
    while((source+code).includes(runtimeName))runtimeName+='_';
    for(const owner of queue){
      const fields=h.declared(owner.source,true),watchFields=new Set(fields),data=h.one(owner.source,'data'),owned=(data?.body?.body?.[0]?.argument?.properties??[]).map(key),
        methods=h.one(owner.source,'methods')?.value,watch=h.one(owner.source,'watch')?.value,row={path:owner.path,eligible:true,watchers:[],effect_methods:[],reviews:[]};
      result.owners.push(row);
      for(const getter of h.one(owner.source,'computed')?.value?.properties??[])fields.add(key(getter));
      const visiting=new Set(),visited=new Set();
      function effect(name){
        if(visited.has(name))return;if(visiting.has(name))throw Error('source_watch_recursive_effect_graph_unproven');
        const method=h.one(methods,name),target=h.one(owner.target,name==='initData'?'initDataImpl':name);
        if(!t.isObjectMethod(method)||!t.isObjectMethod(target)||method.generator)throw Error('source_watch_effect_method_required:'+name);
        audit(method);audit(target);
        if(inspection.canonical(normalize(method,fields))!==inspection.canonical(inspection.restored(target,fields,method)))
          throw Error('source_watch_complete_effect_method_mismatch:'+name);
        visiting.add(name);calls(method.body);visiting.delete(name);visited.add(name);
      }
      function calls(node){h.walk(node,n=>{
        if(t.isCallExpression(n)&&own(n.callee)){
          if(n.callee.property.name==='$emit')return;
          effect(n.callee.property.name);
        }
      });}
      if(watch){
        if(!h.safe(watch))throw Error('source_watch_plain_registry_required');
        for(const item of watch.properties){
          const field=key(item),value=t.isObjectMethod(item)?null:item.value,
            handler=t.isObjectMethod(item)?item:h.one(value,'handler'),deep=value&&h.one(value,'deep')?.value;
          if(!watchFields.has(field)||!/^[A-Za-z_$][\w$]*$/.test(field)||['__proto__','constructor','prototype'].includes(field)
            ||!t.isObjectMethod(handler)||handler.async||handler.generator||handler.params.length>2
            ||handler.params.some(param=>!t.isIdentifier(param))
            ||value&&(!h.safe(value)||value.properties.some(prop=>!['handler','deep'].includes(key(prop))))
            ||deep&&!t.isBooleanLiteral(deep))throw Error('source_watch_default_async_callback_shape_required');
          try{
            audit(handler);
            calls(handler.body);
            const lowered=inspection.lower(handler,fields,owned,runtimeName),fn=t.functionExpression(null,lowered.method.params,lowered.method.body);
            row.watchers.push({field,deep:!!deep?.value,callback:generate(fn,{comments:false}).code,
              source_parameter_count:handler.params.length,callback_owned_operations:lowered.operations,
              complete_source_callback_body_bound:true,source_handler:handler});
          }catch(error){row.eligible=false;row.reviews.push({field,reason:error.message});}
        }
      }
      row.effect_methods=[...visited].sort();
      // A legacy registration can only be removed when its entire callback is
      // the matching Source payload (or the exact prior root-only San guard).
      const init=h.one(owner.target,'inited');
      for(const statement of init?.body?.body??[]){
        const call=statement.expression;
        if(!t.isExpressionStatement(statement)||!t.isCallExpression(call)||!own(call.callee)||call.callee.property.name!=='watch')continue;
        const watcher=row.watchers.find(item=>t.isStringLiteral(call.arguments[0],{value:item.field})),fn=call.arguments[1];
        if(!watcher||call.arguments.length!==2||!t.isArrowFunctionExpression(fn)||!t.isBlockStatement(fn.body)){
          row.eligible=false;row.reviews.push({reason:'source_watch_unmatched_native_registration'});continue;
        }
        let body=fn.body;
        if(fn.params.length===watcher.source_parameter_count+1&&t.isIdentifier(fn.params.at(-1))&&fn.body.body.length===1){
          const guard=fn.body.body[0],name=fn.params.at(-1).name,
            expected=parser.parseExpression(name+'.change.expr.paths.length===1');
          if(t.isIfStatement(guard)&&!guard.alternate&&t.isBlockStatement(guard.consequent)&&h.same(guard.test,expected))body=guard.consequent;
        }
        const payload=t.objectMethod('method',t.identifier('handler'),fn.params.slice(0,watcher.source_parameter_count).map(param=>t.cloneNode(param)),t.cloneNode(body,true));
        if(inspection.canonical(normalize(watcher.source_handler,fields))!==inspection.canonical(inspection.restored(payload,fields,watcher.source_handler))){
          row.eligible=false;row.reviews.push({field:watcher.field,reason:'source_watch_native_payload_body_mismatch'});continue;
        }
        result.removable_registrations.push({path:owner.path,field:watcher.field,start:base+statement.start,end:base+statement.end,
          source_payload_body_match:true,default_async_replacement_still_required:true});
      }
      for(const watcher of row.watchers)delete watcher.source_handler;
      const registry=h.one(owner.source,'components')?.value;
      if(h.safe(registry))for(const item of registry.properties){const tag=key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,owner.source,tag,false),b=h.registered(ta,owner.target,tag,true);
        if(!a||!b)throw Error('source_watch_registered_owner_pair_required');queue.push({source:a.object,target:b.object,path:owner.path+'.components.'+tag});}
    }
    return {...result,eligible:result.owners.every(row=>row.eligible),runtime_name:runtimeName,
      source_sha256:crypto.createHash('sha256').update(source).digest('hex'),target_sha256:crypto.createHash('sha256').update(code).digest('hex')};
  }catch(error){return {...result,error:error.message};}
}
exports.compile=compile;
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(compile(input.source,input.code)));}
