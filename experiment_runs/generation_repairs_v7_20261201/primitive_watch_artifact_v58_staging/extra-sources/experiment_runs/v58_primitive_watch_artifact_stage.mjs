// Read-only, whole-artifact re-entry proof for the staged primitive watcher.
// Metadata stores only lost option/attribute spelling, never a second component
// or complete template. A projection is accepted only after exact regeneration.
import {automaticPrimitivePlan} from './v57_automatic_primitive_watch_stage.mjs'
import {conditionSnapshotPlan} from './v48_condition_snapshot_stage.mjs'

const META='__sourcePrimitiveRenderArtifact_v58'
const CONTRACT='source_native_primitive_watch_render_v58'

function context(code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
    {one}=require('./migration_pipeline/utils/source_render_call_semantics.cjs')
  const parsed=parse(code),d=parsed.descriptor
  if(parsed.errors.length||!d.script||d.scriptSetup)throw Error('artifact_sfc_shape')
  const ast=parser.parse(d.script.content,{sourceType:'unambiguous'}),root=parentOf(ast),base=d.script.loc.start.offset
  if(!root)throw Error('artifact_parent_missing')
  return {d,ast,root,base,t,key,one,parser}
}

function readTemplate(c){
  const p=c.one(c.root,'template')?.value
  if(p){
    const text=c.t.isStringLiteral(p)?p.value:c.t.isTemplateLiteral(p)&&!p.expressions.length?p.quasis.map(q=>q.value.cooked).join(''):null
    if(text===null)throw Error('artifact_nonliteral_template')
    return {text,site:'option',node:p}
  }
  if(!c.d.template)throw Error('artifact_template_missing')
  return {text:c.d.template.content,site:'sfc'}
}

const apply=(code,edits)=>{
  const sorted=[...edits].sort((a,b)=>b.start-a.start)
  if(sorted.some((e,i)=>i&&e.end>sorted[i-1].start))throw Error('artifact_overlapping_edits')
  for(const e of sorted)code=code.slice(0,e.start)+e.replacement+code.slice(e.end)
  return code
}

export function compilePrimitiveArtifact(source,code,require){
  const none=reason=>({eligible:false,code,reason,production_admission:false})
  try{
    if(source.includes(META)||code.includes(META))return none('artifact_marker_collision')
    const plan=automaticPrimitivePlan(source,code,require)
    if(!plan.eligible)return {...plan,code}
    const c=context(code,require),template=readTemplate(c),watch=c.one(c.root,'watch'),init=c.one(c.root,'inited'),disposed=c.one(c.root,'disposed')
    const view='__sourcePrimitiveWatch_'+require('crypto').createHash('sha256').update(source).digest('hex').slice(0,12)+'_view'
    const factory=c.one(c.root,'initData').body.body[0].argument
    const fields=factory.properties.map(c.key),computed=c.one(c.root,'computed')?.value?.properties.map(c.key)??[]
    const conditions=conditionSnapshotPlan(template.text,{field:view,fields:[...fields,...computed],methods:c.root.properties.filter(c.t.isObjectMethod).map(c.key)},require)
    if(!conditions.eligible)return none(conditions.reason)
    const after=c.root.properties[c.root.properties.indexOf(watch)+1],before=c.root.properties[c.root.properties.indexOf(watch)-1]
    const tail=after?c.d.script.content.slice(watch.end,after.start):null,
      prefix=!after&&before?c.d.script.content.slice(before.end,watch.start):null
    if(after?!/^\s*,\s*$/.test(tail):!/^\s*,\s*$/.test(prefix??''))return none('artifact_watch_separator')
    const meta={contract:CONTRACT,source_sha256:require('crypto').createHash('sha256').update(source).digest('hex'),
      original_watch:c.d.script.content.slice(watch.start,watch.end),
      watch_anchor:after?c.key(after):null,watch_separator:after?tail:prefix,
      original_inited:init?c.d.script.content.slice(init.start,init.end):null,
      original_disposed:disposed?c.d.script.content.slice(disposed.start,disposed.end):null,
      template_site:template.site,original_template_literal:template.site==='option'?c.d.script.content.slice(template.node.start,template.node.end):null,
      conditions:conditions.edits.map(e=>({compiled:e.replacement,original:template.text.slice(e.start,e.end)}))}
    const emitted=context(plan.code,require),value=JSON.stringify(meta).replace(/</g,'\\u003c')
    const candidate=apply(plan.code,[{start:emitted.base+emitted.root.start+1,end:emitted.base+emitted.root.start+1,replacement:META+':'+value+','}])
    context(candidate,require)
    return {...plan,code:candidate,contract:CONTRACT,metadata:meta,
      full_template_or_component_stored:false,artifact_reentry_proven:false,production_admission:false}
  }catch(e){return none(e.message)}
}

export function inspectPrimitiveArtifact(source,code,require){
  const none=reason=>({landed:false,reason,projection:code,production_admission:false})
  try{
    const c=context(code,require),p=c.one(c.root,META)
    if(!p)return none(code.includes('__sourcePrimitiveWatch_')?'artifact_provenance_missing':'artifact_absent')
    function json(n){
      if(c.t.isStringLiteral(n)||c.t.isNumericLiteral(n)||c.t.isBooleanLiteral(n))return n.value
      if(c.t.isNullLiteral(n))return null
      if(c.t.isArrayExpression(n))return n.elements.map(json)
      if(!c.t.isObjectExpression(n)||n.properties.some(p=>!c.t.isObjectProperty(p)||p.computed))throw Error('artifact_metadata_not_json')
      const result=Object.create(null)
      for(const p of n.properties){const name=c.key(p);if(typeof name!=='string'||['__proto__','constructor','prototype'].includes(name)||Object.hasOwn(result,name))throw Error('artifact_metadata_key')
        result[name]=json(p.value)}
      return result
    }
    const meta=json(p.value),keys=['contract','source_sha256','original_watch','watch_anchor','watch_separator','original_inited','original_disposed','template_site','original_template_literal','conditions']
    if(Object.keys(meta).length!==keys.length||keys.some(k=>!Object.hasOwn(meta,k))||meta.contract!==CONTRACT
      ||meta.source_sha256!==require('crypto').createHash('sha256').update(source).digest('hex'))return none('artifact_source_or_contract_mismatch')
    if(typeof meta.original_watch!=='string'||typeof meta.watch_separator!=='string'||!/^\s*,\s*$/.test(meta.watch_separator)
      ||![null,'string'].includes(meta.original_inited===null?null:typeof meta.original_inited)
      ||![null,'string'].includes(meta.original_disposed===null?null:typeof meta.original_disposed)
      ||!Array.isArray(meta.conditions))return none('artifact_metadata_shape')
    const mark='__sourcePrimitiveWatch_'+meta.source_sha256.slice(0,12),view=mark+'_view',template=readTemplate(c)
    if(template.site!==meta.template_site)return none('artifact_template_owner_changed')
    const edits=[],remove=p=>{
      if(c.d.script.content[p.end]!==',')throw Error('artifact_owned_separator_changed')
      edits.push({start:c.base+p.start,end:c.base+p.end+1,replacement:''})
    }
    remove(p)
    const values=c.one(c.root,'initData')?.body.body?.[0]?.argument,privateField=c.one(values,view)
    if(!c.t.isObjectProperty(privateField)||!c.t.isObjectExpression(privateField.value)||privateField.value.properties.length)return none('artifact_view_bootstrap_changed')
    remove(privateField)
    for(const [name,original] of [['inited',meta.original_inited],['disposed',meta.original_disposed]]){
      const actual=c.one(c.root,name)
      if(!c.t.isObjectMethod(actual))return none('artifact_lifecycle_missing')
      if(original===null)remove(actual)
      else edits.push({start:c.base+actual.start,end:c.base+actual.end,replacement:original})
    }
    let restoredTemplate=template.text
    for(const row of meta.conditions){
      if(!row||Object.keys(row).sort().join(',')!=='compiled,original'||typeof row.compiled!=='string'||typeof row.original!=='string'
        ||!row.compiled.includes(view)||restoredTemplate.split(row.compiled).length!==2)return none('artifact_condition_changed_or_duplicated')
      restoredTemplate=restoredTemplate.replace(row.compiled,row.original)
    }
    if(template.site==='option'){
      if(typeof meta.original_template_literal!=='string')return none('artifact_original_literal_missing')
      const node=c.parser.parseExpression(meta.original_template_literal)
      const text=c.t.isStringLiteral(node)?node.value:c.t.isTemplateLiteral(node)&&!node.expressions.length?node.quasis.map(q=>q.value.cooked).join(''):null
      if(text!==restoredTemplate)return none('artifact_original_literal_changed')
      edits.push({start:c.base+template.node.start,end:c.base+template.node.end,replacement:meta.original_template_literal})
    }else{
      if(meta.original_template_literal!==null)return none('artifact_unexpected_literal')
      edits.push({start:c.d.template.loc.start.offset,end:c.d.template.loc.end.offset,replacement:restoredTemplate})
    }
    let projection=apply(code,edits),projected=context(projection,require)
    if(projected.one(projected.root,'watch'))return none('artifact_duplicate_watch')
    const suffix=meta.watch_anchor
    if(suffix!==null){
      if(typeof suffix!=='string')return none('artifact_anchor_shape')
      const anchor=projected.one(projected.root,suffix)
      if(!anchor)return none('artifact_watch_anchor_missing')
      projection=apply(projection,[{start:projected.base+anchor.start,end:projected.base+anchor.start,replacement:meta.original_watch+meta.watch_separator}])
    }else{
      const last=projected.root.properties.at(-1)
      if(!last)return none('artifact_watch_anchor_missing')
      projection=apply(projection,[{start:projected.base+last.end,end:projected.base+last.end,replacement:meta.watch_separator+meta.original_watch}])
    }
    const fresh=compilePrimitiveArtifact(source,projection,require)
    if(!fresh.eligible||fresh.code!==code)return none(fresh.reason??'artifact_regeneration_mismatch')
    return {landed:true,projection,source_sha256:meta.source_sha256,contract:CONTRACT,
      artifact_sha256:require('crypto').createHash('sha256').update(code).digest('hex'),
      callback_and_writer_proofs:fresh.source_callback_and_writer_proofs,dependencies:fresh.dependencies,
      full_template_or_component_stored:false,artifact_reentry_proven:true,production_admission:false}
  }catch(e){return none(e.message)}
}
