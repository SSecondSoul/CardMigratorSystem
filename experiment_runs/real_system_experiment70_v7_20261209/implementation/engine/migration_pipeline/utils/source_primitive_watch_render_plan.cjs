'use strict';
// Compose proven existing Target callbacks with native watch scheduling and
// committed conditions. Capability only: full render-dependency, computed and
// artifact re-entry/ownership proofs remain prerequisites for production.
const {primitiveWatchPlan}=require('./source_primitive_watch_plan.cjs');
const {conditionSnapshotPlan}=require('./source_committed_conditions.cjs');
const {createPrimitiveRenderQueue}=require('./source_primitive_watch_queue_legacy.cjs');

function primitiveRenderPlan(source,code,options,require){
  const none=reason=>({eligible:false,edits:[],reason,production_admission:false})
  const proof=primitiveWatchPlan(source,code,require)
  if(!proof.eligible)return none(proof.reason)
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    {one,sourceParent}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),{createHash}=require('crypto')
  try{
    const s=parse(source).descriptor,d=parse(code).descriptor,
      sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.script.content,{sourceType:'unambiguous'}),
      sr=sourceParent(sa),tr=parentOf(ta),sourceFactory=one(sr,'data'),factory=one(tr,'initData'),ignored=one(tr,'watch'),init=one(tr,'inited')
    const initial=sourceFactory.body.body[0].argument,values=factory?.body.body?.[0]?.argument
    if(!t.isObjectExpression(values))return none('target_factory_shape')
    const fields=proof.proofs[0].fields,domains=new Map(fields.map(field=>[field,one(initial,field)?.value]))
    if([...domains.values()].some(value=>!t.isBooleanLiteral(value)&&!t.isStringLiteral(value)))return none('native_primitive_domain_unproven')
    const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)
    let writerRefusal=false
    const valueInDomain=(n,field)=>{
      const domain=domains.get(field)
      if(t.isBooleanLiteral(domain))return t.isBooleanLiteral(n)||t.isUnaryExpression(n,{operator:'!'})
        ||own(n)&&domains.has(n.property.name)&&t.isBooleanLiteral(domains.get(n.property.name))
      return t.isStringLiteral(n)||own(n)&&domains.has(n.property.name)&&t.isStringLiteral(domains.get(n.property.name))
    }
    traverse(sa,{AssignmentExpression(p){if(p.node.start<sr.start||p.node.end>sr.end)return
      if(own(p.node.left)&&domains.has(p.node.left.property.name)
        &&(p.node.operator!=='='||!valueInDomain(p.node.right,p.node.left.property.name)))writerRefusal=true
    }})
    if(writerRefusal)return none('watched_writer_domain_unproven')
    const callbacks=new Map(ignored.body.body.map(st=>[st.expression.arguments[0].value,st.expression.arguments[1]]))
    const sourceSha=createHash('sha256').update(source).digest('hex'),mark='__sourcePrimitiveWatch_'+sourceSha.slice(0,12),view=mark+'_view'
    const rootFields=values.properties.map(key),computed=one(tr,'computed')?.value?.properties.map(key)??[]
    if(!Array.isArray(options.renderFields)||options.renderFields.some(name=>![...rootFields,...computed].includes(name)))return none('render_fields_unproven')
    const templateProperty=one(tr,'template'),literal=templateProperty?.value
    let template,templateStart,templateEnd,inline=false
    if(t.isStringLiteral(literal)){template=literal.value;inline=true}
    else if(t.isTemplateLiteral(literal)&&literal.expressions.length===0){template=literal.quasis.map(q=>q.value.cooked).join('');inline=true}
    else if(!templateProperty&&d.template){template=d.template.content;templateStart=d.template.loc.start.offset;templateEnd=d.template.loc.end.offset}
    else return none('owned_template_not_literal')
    const conditions=conditionSnapshotPlan(template,{field:view,fields:[...rootFields,...computed],
      methods:tr.properties.filter(t.isObjectMethod).map(key)},require)
    if(!conditions.eligible||conditions.required_methods.length)return none(conditions.reason??'condition_method_purity_unproven')
    const base=d.script.loc.start.offset,body=`{
const snapshot=(${conditions.getter});this.data.set(${JSON.stringify(view)},snapshot(this),{silent:true});
const handlers=[${fields.map(field=>{const f=callbacks.get(field);return d.script.content.slice(f.start,f.end)}).join(',')}];
const q=(${createPrimitiveRenderQueue.toString()})(this,[${fields.map((field,i)=>`{field:${JSON.stringify(field)},run:handlers[${i}]}`).join(',')}],${JSON.stringify(options.renderFields)},()=>this.data.set(${JSON.stringify(view)},snapshot(this),{silent:true}),${JSON.stringify(mark+'_ghost')});
this.${mark}=()=>q.dispose();${fields.map((field,i)=>`this.watch(${JSON.stringify(field)},()=>q.enqueue(${i}));`).join('')}q.start();}`
    const edits=proof.edits.map(e=>{
      if(e.replacement.startsWith('inited()'))return {...e,replacement:'inited()'+body+',',rule:'native_primitive_watch_render_v55'}
      if(init&&e.start===base+init.body.start&&e.end===base+init.body.end)return {...e,replacement:body,rule:'native_primitive_watch_render_v55'}
      return e
    })
    edits.push({start:base+values.start+1,end:base+values.start+1,replacement:JSON.stringify(view)+':{},',rule:'native_primitive_watch_render_v55'})
    if(inline)edits.push({start:base+literal.start,end:base+literal.end,replacement:JSON.stringify(conditions.template),rule:'native_primitive_watch_render_v55'})
    else edits.push({start:templateStart,end:templateEnd,replacement:conditions.template,rule:'native_primitive_watch_render_v55'})
    let emitted=code
    for(const e of [...edits].sort((a,b)=>b.start-a.start))emitted=emitted.slice(0,e.start)+e.replacement+emitted.slice(e.end)
    const fresh=parse(emitted)
    if(fresh.errors.length)return none('emitted_sfc_parse_failed')
    parser.parse(fresh.descriptor.script.content,{sourceType:'unambiguous'})
    return {eligible:true,edits,code:emitted,fields,condition_count:conditions.conditions.length,
      original_business_methods_changed:false,production_admission:false,
      full_source_render_dependency_proven:false,full_computed_totality_proven:false,artifact_reentry_proven:false,
      source_callback_and_writer_proofs:proof.proofs}
  }catch(e){return none(e.message)}
}

exports.primitiveRenderPlan=primitiveRenderPlan;
