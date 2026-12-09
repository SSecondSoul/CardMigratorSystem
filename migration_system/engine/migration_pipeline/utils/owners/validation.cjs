'use strict';
// A new, explicit contract for the native identity queue, not a blanket list
// of diagnostic codes to ignore. Factory initialization remains independently
// checked by the existing pure-factory analyzer on an analysis-only projection.
const path=require('node:path'),cp=require('node:child_process'),engine=require('node:module').createRequire(path.join(__dirname,'../../../package.json')),
  {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),
  h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
  {normalize}=engine('./migration_pipeline/utils/source_parent_watch_semantics.cjs'),
  {inspection}=engine('./migration_pipeline/utils/owners/plans/writer-plan.cjs'),artifact=engine('./migration_pipeline/utils/owners/artifact.cjs'),
  initialization=require('./initialization-analysis.cjs');
function run(source,code){
  const result={eligible:false,production_admission:false,findings:[],watch_contracts:[],transaction_contracts:[],initialization_contracts:[],source_rewritten:false};
  const owned=artifact.inspect(source,code);if(!owned.landed)return {...result,reason:owned.reason};
  Object.assign(result,{runtime_verified:true,source_sha256:owned.source_sha256,artifact_sha256:owned.artifact_sha256,
    trusted_header_utf8_spans:owned.trusted_header_utf8_spans});
  try{
    const init=initialization.run(source,code);
    if(!init.eligible)throw Error('owned_factory_analysis_projection_unavailable:'+init.reason);
    const checked=cp.spawnSync(process.execPath,[path.join(__dirname,'../source_child_initialization_semantics.cjs')],
      {input:JSON.stringify({vue:source,code:init.projection,repair:false}),encoding:'utf8',timeout:20000,maxBuffer:12*1024*1024});
    if(checked.status!==0)throw Error('owned_factory_independent_analyzer_failed');
    const factories=JSON.parse(checked.stdout);if(factories.error)throw Error('owned_factory_independent_analyzer_unavailable');
    result.initialization_contracts=factories.proofs.filter(row=>row.factory_landed).map(row=>({...row,
      callback_proof_source:'complete_owned_runtime_regeneration',analysis_representation_not_runtime: true}));
    const sa=parser.parse(parse(source).descriptor.script.content,{sourceType:'unambiguous'}),
      ta=parser.parse(parse(owned.projection).descriptor.script.content,{sourceType:'unambiguous'}),
      queue=[[h.sourceParent(sa),parentOf(ta),'parent']];
    for(const [s,o,route]of queue){
      const proof=owned.owner_contracts.find(row=>row.path===route),fields=h.declared(s,true),compiled=h.one(o,'compiled'),initHook=h.one(o,'inited');
      if(!proof)throw Error('owned_validation_owner_witness_missing');
      if(['beforeCreate','created','beforeMount','beforeUpdate','updated','errorCaptured','activated','deactivated',
        'serverPrefetch','render','setup','mixins','extends'].some(name=>h.one(s,name)))throw Error('owned_validation_lifecycle_scope_unproven:'+route);
      if(compiled){
        if(!t.isObjectMethod(compiled)||compiled.async||compiled.generator||compiled.params.length)throw Error('owned_validation_compiled_shape_unproven');
        for(const statement of compiled.body.body){
          const n=statement.expression,c=n?.right?.callee,left=n?.left;
          if(!t.isExpressionStatement(statement)||!t.isAssignmentExpression(n,{operator:'='})||!t.isMemberExpression(left)
            ||left.computed||!t.isThisExpression(left.object)||!proof.source_bound_methods.includes(left.property.name)
            ||!t.isCallExpression(n.right)||!t.isMemberExpression(c)||c.computed||c.property.name!=='bind'
            ||!h.same(c.object,left)||n.right.arguments.length!==1||!t.isThisExpression(n.right.arguments[0]))
            throw Error('owned_validation_unknown_pre_data_effect:'+route);
        }
      }
      const props=h.one(s,'props')?.value,propNames=new Set(t.isArrayExpression(props)?props.elements.filter(t.isStringLiteral).map(p=>p.value):props?.properties?.map(key)??[]),
        data=h.one(s,'data')?.body?.body?.[0]?.argument,tag=route.split('.components.').at(-1),
        factory=result.initialization_contracts.find(row=>row.registered_tag===tag),initialFields=new Map(),matched=new Set();
      const propRead=node=>{
        const parts=[];let current=node;
        while(t.isMemberExpression(current)&&!current.optional){
          if(current.computed&&!t.isStringLiteral(current.property)&&!t.isNumericLiteral(current.property))return false;
          parts.unshift(current.computed?String(current.property.value):current.property.name);current=current.object;
        }
        return t.isThisExpression(current)&&parts.length&&propNames.has(parts[0])
          &&parts.every(part=>!['__proto__','prototype','constructor'].includes(part));
      };
      const jsonClone=node=>t.isCallExpression(node)&&node.arguments.length===1&&t.isMemberExpression(node.callee)&&!node.callee.computed
        &&t.isIdentifier(node.callee.object,{name:'JSON'})&&t.isIdentifier(node.callee.property,{name:'parse'})
        &&t.isCallExpression(node.arguments[0])&&node.arguments[0].arguments.length===1
        &&t.isMemberExpression(node.arguments[0].callee)&&!node.arguments[0].callee.computed
        &&t.isIdentifier(node.arguments[0].callee.object,{name:'JSON'})&&t.isIdentifier(node.arguments[0].callee.property,{name:'stringify'})
        &&propRead(node.arguments[0].arguments[0]);
      const safeInitial=node=>t.isLiteral(node)&&!t.isRegExpLiteral(node)||propRead(node)||jsonClone(node)
        ||t.isObjectExpression(node)&&node.properties.every(p=>t.isSpreadElement(p)?propRead(p.argument):
          t.isObjectProperty(p)&&!p.computed&&!['__proto__','prototype','constructor'].includes(key(p))&&safeInitial(p.value))
        ||t.isArrayExpression(node)&&node.elements.every(p=>p&&(t.isSpreadElement(p)?propRead(p.argument):safeInitial(p)))
        ||t.isUnaryExpression(node)&&['!','+','-'].includes(node.operator)&&safeInitial(node.argument)
        ||(t.isBinaryExpression(node)||t.isLogicalExpression(node))&&safeInitial(node.left)&&safeInitial(node.right)
        ||t.isConditionalExpression(node)&&safeInitial(node.test)&&safeInitial(node.consequent)&&safeInitial(node.alternate);
      for(const entry of data?.properties??[]){
        let dependent=false;h.walk(entry.value,node=>{if(t.isThisExpression(node))dependent=true});
        if(dependent){
          const name=key(entry);
          if(factory?.field===name)continue;
          if(!safeInitial(entry.value))throw Error('owned_validation_prop_initializer_expression_unproven:'+route+'.'+name);
          initialFields.set(name,entry.value);
        }
      }
      for(const statement of initHook?.body?.body??[]){
        if(factory&&initHook.body.body.length===1){matched.add(factory.field);continue;}
        let found=false;
        for(const [field,value]of initialFields){
          const expected=t.objectMethod('method',t.identifier('initialize'),[],t.blockStatement([
            t.expressionStatement(t.assignmentExpression('=',t.memberExpression(t.thisExpression(),t.identifier(field)),t.cloneNode(value,true)))])),
            candidate=t.objectMethod('method',t.identifier('initialize'),[],t.blockStatement([t.cloneNode(statement,true)]));
          if(inspection.canonical(normalize(expected,fields))===inspection.canonical(inspection.restored(candidate,fields,expected))){
            if(matched.has(field))throw Error('owned_validation_duplicate_prop_initializer:'+route+'.'+field);
            matched.add(field);found=true;break;
          }
        }
        if(!found)throw Error('owned_validation_first_prop_initialization_unproven:'+route);
      }
      if([...initialFields.keys()].some(field=>!matched.has(field)))throw Error('owned_validation_missing_prop_initializer:'+route);
      for(const field of initialFields.keys())result.initialization_contracts.push({owner:route,field,
        contract:'source_prop_snapshot_exact_native_expression_v1',landed:true,
        source_expression:h.print(initialFields.get(field)),arbitrary_external_getters_proven:false,
        no_clone_strategy_substitution:true});
      const cleanup=['beforeDestroy','destroyed','beforeUnmount','unmounted'].map(label=>h.one(s,label)).filter(Boolean),target=h.one(o,'disposed');
      for(const getter of h.one(s,'computed')?.value?.properties??[])fields.add(key(getter));
      if(cleanup.length>1)throw Error('owned_validation_multiple_cleanup_phases_unproven:'+route);
      if(cleanup.length){
        if(!t.isObjectMethod(cleanup[0])||!t.isObjectMethod(target)||cleanup[0].async||target.async||cleanup[0].params.length||target.params.length
          ||inspection.canonical(normalize(cleanup[0],fields))!==inspection.canonical(inspection.restored(target,fields,cleanup[0])))
          throw Error('owned_validation_complete_cleanup_body_unproven:'+route);
      }else if(target?.body?.body?.length)throw Error('owned_validation_unmatched_cleanup_effect:'+route);
      if(proof.default_watch_fields.length)result.watch_contracts.push({owner:route,fields:proof.default_watch_fields,
        contract:'source_default_async_native_identity_owner_v1',landed:true,source_sha256:owned.source_sha256,
        artifact_sha256:owned.artifact_sha256,complete_callback_and_effect_bodies_bound:true,
        native_identity_invalidation_and_owner_order:true,cleanup_body_and_job_cancellation_bound:true,
        error_scope:'standalone_browser_no_ancestor_capture_default_global_reporting_v1',arbitrary_external_observers_proven:false});
      const registry=h.one(s,'components')?.value;
      for(const entry of registry?.properties??[]){const tag=key(entry).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,s,tag,false),b=h.registered(ta,o,tag,true);
        if(!a||!b)throw Error('owned_validation_registered_pair_missing');queue.push([a.object,b.object,route+'.components.'+tag]);}
    }
    result.transaction_contracts=owned.compiler_methods.filter(row=>row.path==='parent'
      &&row.operations.filter(operation=>operation.kind==='owned_array_splice').length>=2).map(row=>({
        owner:row.path,name:row.method,contract:'source_complete_body_native_identity_transaction_v1',landed:true,
        owned_fields:owned.owner_contracts.find(owner=>owner.path===row.path).owned_fields,
        source_sha256:owned.source_sha256,artifact_sha256:owned.artifact_sha256,
        operations:row.operations,complete_source_target_body_match:row.complete_source_target_body_match,
        detached_copy_equivalence_claim:false}));
    return {...result,eligible:true,source_sha256:owned.source_sha256,artifact_sha256:owned.artifact_sha256,
      initialization_findings:factories.findings.filter(row=>row.code==='source_child_factory_not_landed'),
      code_unchanged:true,scope:'configured_standalone_browser_ordinary_internal_state_not_arbitrary_public_api'};
  }catch(error){return {...result,watch_contracts:[],transaction_contracts:[],initialization_contracts:[],reason:error.message};}
}
exports.run=run;
function propose(source,code){
  // Repairs only an existing model-generated San component. No source component
  // renderer, export replacement or acceptance decision is produced here.
  const unchanged={code,changed:false,changes:[],model_calls:0,production_admission:false};
  try{
    const candidate=artifact.repair(source,code);
    if(!candidate.landed)return {...unchanged,reason:candidate.reason};
    const proof=run(source,candidate.code);
    if(!proof.eligible)return {...unchanged,reason:proof.reason};
    if(!proof.watch_contracts.length&&!proof.transaction_contracts.length
      &&!candidate.owner_contracts.some(owner=>owner.native_select_values?.length))
      return {...unchanged,reason:'no_owned_watch_transaction_or_native_select_obligation'};
    if(candidate.code!==code&&!proof.watch_contracts.length
      &&!candidate.owner_contracts.some(owner=>owner.native_select_values?.length)){
      // A new compatible representation is not a reason to replace an
      // already closed transaction. Keep the established scoped proof and
      // its ordinary native San code when it covers every proposed method.
      const checked=cp.spawnSync(process.execPath,[path.join(__dirname,'../source_array_transaction_semantics.cjs')],
        {input:JSON.stringify({vue:source,code,repair:false}),encoding:'utf8',timeout:20000,maxBuffer:12*1024*1024});
      if(checked.status!==0)return {...unchanged,reason:'existing_transaction_contract_check_unavailable'};
      const previous=JSON.parse(checked.stdout);
      if(previous.error)return {...unchanged,reason:'existing_transaction_contract_check_unavailable'};
      if(!previous.findings.length&&proof.transaction_contracts.every(next=>previous.proofs.some(row=>
        row.landed&&row.name===next.name&&row.target_scope==='script.exported_parent'
        &&row.full_source_projection_proven&&row.array_elements_not_mutated)))
        return {...unchanged,reason:'existing_complete_source_transaction_proof_retained'};
    }
    return {...unchanged,code:candidate.code,changed:candidate.code!==code,
      changes:candidate.code===code?[]:['restored_source_bound_native_identity_owners'],
      proof:{source_sha256:proof.source_sha256,artifact_sha256:proof.artifact_sha256,
        scope:proof.scope,watch_contracts:proof.watch_contracts,
        transaction_contracts:proof.transaction_contracts,
        initialization_contracts:proof.initialization_contracts}};
  }catch(error){return {...unchanged,reason:error.message};}
}
exports.propose=propose;
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify((input.action==='propose'?propose:run)(input.source,input.code)));}

