'use strict';
// Instrument only a freshly verified, already landed v9 readonly getter. This
// is not a Source component compiler, render emitter, instance proxy or cache
// equivalence proof. Production diagnostics remain intact.
const path=require('node:path'),engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
function plan(source,code,name){
  const result={eligible:false,production_admission:false,computed_cache_equivalence_proven:false,
    source_component_generated:false,target_code_rewritten:false,name};
  try{
    const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),generate=engine('@babel/generator').default,
      h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{parentOf}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs');
    const inspected=engine('./migration_pipeline/utils/source_missing_computed_semantics.cjs')(
      require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/migration_pipeline/utils/source_missing_computed_semantics.cjs'))).run(source,code,false);
    const proof=inspected.proofs.find(p=>p.name===name&&p.landed&&p.contract==='source_owned_missing_readonly_getter_v9');
    if(!proof)throw Error('fresh_existing_v9_getter_proof_required');
    const a=parse(source),b=parse(code),sa=parser.parse(a.descriptor.script.content,{sourceType:'unambiguous'}),
      ta=parser.parse(b.descriptor.script.content,{sourceType:'unambiguous'}),src=h.sourceParent(sa),tar=parentOf(ta),
      getter=h.one(h.one(tar,'computed')?.value,name),fields=h.declared(src,true),sourceComputed=h.one(src,'computed')?.value;
    if(proof.reads.some(field=>!fields.has(field)||h.one(sourceComputed,field)))throw Error('nested_computed_cache_contract_required');
    if(!t.isObjectMethod(getter))throw Error('target_getter_required');
    let context='__sourceReadTrace_v89';while((source+code).includes(context))context+='_';
    const ctx=(method,args)=>t.callExpression(t.memberExpression(t.identifier(context),t.identifier(method)),args);
    function lower(n){
      if(!n||typeof n!=='object')return n;
      if(Array.isArray(n))return n.map(lower);
      if(t.isCallExpression(n)){
        const c=n.callee;
        if(n.optional)throw Error('optional_call_contract_required');
        if(t.isMemberExpression(c)&&!c.computed&&t.isIdentifier(c.property,{name:'get'})
          &&t.isMemberExpression(c.object)&&!c.object.computed&&t.isThisExpression(c.object.object)
          &&t.isIdentifier(c.object.property,{name:'data'})){
          if(n.arguments.length!==1||!t.isStringLiteral(n.arguments[0])||!proof.reads.includes(n.arguments[0].value))throw Error('closed_data_read_required');
          return ctx('root',[t.cloneNode(n.arguments[0])]);
        }
        if(t.isMemberExpression(c)){
          if(c.optional)throw Error('optional_member_contract_required');
          return ctx('invoke',[lower(c.object),c.computed?lower(c.property):t.stringLiteral(c.property.name),
            t.arrayExpression(n.arguments.map(lower))]);
        }
      }
      if(t.isMemberExpression(n)){
        if(n.optional)throw Error('optional_member_contract_required');
        return ctx('get',[lower(n.object),n.computed?lower(n.property):t.stringLiteral(n.property.name)]);
      }
      if(t.isSpreadElement(n))return t.spreadElement(ctx('iterate',[lower(n.argument)]));
      if(t.isThisExpression(n))throw Error('instance_escape_required');
      const copy={...n};for(const key of t.VISITOR_KEYS[n.type]??[])copy[key]=lower(n[key]);return copy;
    }
    const fn=t.functionExpression(null,[t.identifier(context)],lower(JSON.parse(JSON.stringify(getter.body))));
    return {...result,eligible:true,callback:generate(fn,{comments:false}).code,
      source_body_sha256:proof.source_body_sha256,roots:proof.reads,helpers:proof.helpers,
      contract:'source_landed_readonly_getter_dependency_trace_v89',
      limitations:['Normal evaluation reads only; not computed cache/scheduler equivalence.',
        'Runtime requires ordinary own-data records/arrays and native query methods.']};
  }catch(error){return {...result,reason:error.message};}
}
exports.plan=plan;
if(require.main===module){const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(plan(p.source,p.code,p.name)));}
