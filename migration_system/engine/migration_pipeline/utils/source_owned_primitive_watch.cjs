'use strict';
// Whole-artifact checked projection. Never mask an arbitrary helper/instance
// escape from the internal-store checker, nor accept historical proof metadata.
const {primitiveOwnerScope}=require('./source_primitive_watch_scope.cjs');
const {compilePrimitiveArtifact,inspectPrimitiveArtifact}=require('./source_primitive_watch_artifact.cjs');
const {createPrimitiveRenderQueue}=require('./source_primitive_watch_queue_legacy.cjs');

function createOwnedPrimitiveRenderQueue(component,watchers,renderFields,refreshView=null,ghostKey='__ownedPrimitiveRender_v64'){
  const ghost={type:4,paths:[{type:1,value:ghostKey}]},fields=new Set(renderFields)
  const queue=[],pending=[],buffer=new Map(),replay=new WeakMap(),previous=watchers.map(row=>component.data.get(row.field))
  let alive=true,started=false,waiting=false,cursor=0,renderRequested=false
  const reset=()=>{queue.length=0;pending.length=0;cursor=0;waiting=false}
  const publish=()=>{
    if(!renderRequested)return
    renderRequested=false
    if(refreshView)refreshView()
    const changes=[...buffer.values()];buffer.clear()
    for(const saved of changes){const change={...saved,expr:ghost};replay.set(change,saved.expr);component.data.fire(change)}
  }
  const flush=()=>{
    if(!alive){reset();buffer.clear();return}
    let success=false
    try{
      for(cursor=0;cursor<queue.length;cursor++){
        const index=queue[cursor],row=watchers[index];pending[index]=false
        if(!alive)break
        const current=component.data.get(row.field)
        if(!Object.is(current,previous[index])){const old=previous[index];previous[index]=current;row.run(current,old)}
      }
      success=alive
    }finally{reset();if(success)publish();else renderRequested=false}
  }
  const schedule=()=>{if(!waiting){waiting=true;Promise.resolve().then(flush)}}
  const observe=change=>{
    if(!alive)return
    if(replay.has(change)){change.expr=replay.get(change);replay.delete(change);return}
    // A Source/Target read-set proof is required before excluding a field.
    // Unobserved writes must not accumulate an unbounded parked render log.
    if(fields.has(change.expr.paths[0].value)){
      // This owner scope excludes programmatic mutators and native array
      // checkbox models. SET values coalesce like the Source render effect;
      // never silently discard a typed splice delta as if it were a SET.
      if(change.type!==1)throw Error('owned_primitive_non_set_change_unsupported')
      buffer.set(JSON.stringify(change.expr.paths),{...change,expr:change.expr});renderRequested=true
    }
    change.expr=ghost;schedule()
  }
  return {
    enqueue(index){if(!alive||pending[index])return;pending[index]=true;queue.push(index);schedule()},
    start(){if(alive&&!started){component.data.listen(observe);started=true}},
    dispose(){alive=false;reset();renderRequested=false;buffer.clear();if(started)component.data.unlisten(observe)},
  }
}

const oldRuntime=()=>createPrimitiveRenderQueue.toString(),ownedRuntime=()=>createOwnedPrimitiveRenderQueue.toString()
function replaceOne(code,from,to){if(code.split(from).length!==2)throw Error('owned_runtime_shape_or_count');return code.replace(from,to)}

function compileOwnedPrimitive(source,code,require){
  const none=reason=>({eligible:false,code,reason,production_admission:false})
  try{
    const scope=primitiveOwnerScope(source,code,require)
    if(!scope.eligible)return none(scope.reason)
    const base=compilePrimitiveArtifact(source,code,require)
    if(!base.eligible)return none(base.reason)
    return {...base,code:replaceOne(base.code,oldRuntime(),ownedRuntime()),scope,
      contract:'source_owned_primitive_render_artifact_v64',production_admission:false}
  }catch(e){return none(e.message)}
}

function inspectOwnedPrimitive(source,code,require){
  const none=reason=>({landed:false,reason,projection:code,internal_store_proofs:[],production_admission:false})
  try{
    const translated=replaceOne(code,ownedRuntime(),oldRuntime()),base=inspectPrimitiveArtifact(source,translated,require)
    if(!base.landed)return none(base.reason)
    const regenerated=compileOwnedPrimitive(source,base.projection,require)
    if(!regenerated.eligible||regenerated.code!==code)return none(regenerated.reason??'owned_runtime_regeneration_mismatch')
    const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
      {parentOf}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
      {one}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),{createHash}=require('crypto'),
      sha=s=>createHash('sha256').update(s).digest('hex')
    const original=parse(base.projection).descriptor.script.content,actual=parse(code).descriptor.script.content,
      before=parentOf(parser.parse(original,{sourceType:'unambiguous'})),after=parentOf(parser.parse(actual,{sourceType:'unambiguous'})),
      classified=require('./migration_pipeline/utils/source_internal_store_observation.cjs').internalStorePlan(source,base.projection)
    const proofs=[]
    for(const p of classified.proofs??[]){
      const left=one(before,p.name),right=one(after,p.name)
      if(!t.isObjectMethod(left)||!t.isObjectMethod(right))return none('owned_projection_method_owner_changed')
      const body=actual.slice(right.body.start+1,right.body.end-1),oldBody=original.slice(left.body.start+1,left.body.end-1)
      if(body!==oldBody||sha(body)!==p.target_body_sha256)return none('owned_projection_business_body_changed')
      proofs.push({...p,target_sha256:sha(code),target_body_utf8_offset:Buffer.byteLength(actual.slice(0,right.body.start+1)),
        target_body_sha256:sha(body),owned_runtime_projection_proven:true,
        owned_runtime_artifact_sha256:sha(code),owned_runtime_contract:'source_owned_primitive_render_artifact_v64'})
    }
    return {...base,landed:true,scope:regenerated.scope,projection:base.projection,
      artifact_sha256:sha(code),internal_store_proofs:proofs,raw_body_and_offset_rebound:true,
      ignored_unproven_instance_escapes:false,contract:'source_owned_primitive_render_artifact_v64',production_admission:false}
  }catch(e){return none(e.message)}
}

exports.createOwnedPrimitiveRenderQueue=createOwnedPrimitiveRenderQueue;
exports.compileOwnedPrimitive=compileOwnedPrimitive;
exports.inspectOwnedPrimitive=inspectOwnedPrimitive;

const {createRequire}=require('node:module'),path=require('node:path');
const engineRequire=createRequire(path.join(__dirname,'../../package.json'));
exports.run=function(input){
  const source=input.source,code=input.code;
  const result={code,changes:[],findings:[],proofs:[],reviews:[],production_admission:true};
  if(typeof source!=='string'||typeof code!=='string')return {...result,error:'invalid_primitive_watch_input'};
  const marker=code.includes('__sourcePrimitiveRenderArtifact_v58')||code.includes('__sourcePrimitiveWatch_')||code.includes('createOwnedPrimitiveRenderQueue');
  if(marker){
    const proof=inspectOwnedPrimitive(source,code,engineRequire);
    if(!proof.landed){
      result.findings.push({code:'source_native_primitive_watch_artifact_unproven',severity:'error',location:'script.parent.inited',
        message:'Source-owned native primitive watcher runtime no longer regenerates exactly: '+proof.reason});
      return result;
    }
    result.proofs.push({contract:'source_owned_primitive_render_artifact_v64',landed:true,artifact_sha256:proof.artifact_sha256,
      source_sha256:proof.source_sha256,source_callback_and_writer_bodies_preserved:true,
      source_target_render_dependency_shape_proven:proof.scope.source_target_render_dependency_shape_proven,
      condition_snapshot_totality_for_internal_writers_proven:proof.scope.condition_snapshot_totality_for_internal_writers_proven,
      arbitrary_external_public_values_proven:false,scope:proof.scope});
    result.internal_store_proofs=proof.internal_store_proofs;
    return result;
  }
  const candidate=compileOwnedPrimitive(source,code,engineRequire);
  if(!candidate.eligible){result.reviews.push({reason:candidate.reason});return result;}
  result.findings.push({code:'source_native_primitive_watch_not_landed',severity:'error',location:'script.parent.watch',
    message:'The Source-matched boolean/string default watcher group is in an ignored option; native registration, FIFO scheduling and committed render publication have not landed.'});
  if(input.repair){
    result.code=candidate.code;
    result.changes.push('source_owned_native_primitive_watch_render_v65');
  }
  return result;
};
if(require.main===module){try{process.stdout.write(JSON.stringify(exports.run(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));}
catch(e){process.stdout.write(JSON.stringify({error:e.message}));}}
