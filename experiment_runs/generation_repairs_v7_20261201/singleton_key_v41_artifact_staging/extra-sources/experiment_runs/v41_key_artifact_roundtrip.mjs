// Development compiler-artifact proof. Never strip a merely similar helper.
import {singletonKeyPlan} from './v40_singleton_key_stage.mjs'

export function prepareSingletonKeyArtifact(source,code,require){
  const none={code,edits:[],applied:false,ownership_proven:false,production_admission:false}
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),dom=require('@vue/compiler-dom'),
    t=require('@babel/types'),generate=require('@babel/generator').default,
    {one,safe,sourceParent,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const print=n=>generate(clean(n),{compact:true,comments:false,jsescOption:{quotes:'single'}}).code
  const elements=n=>(n.children??[]).filter(c=>c.type===1)
  const shape=(a,b)=>a.tag===b.tag&&elements(a).length===elements(b).length&&elements(a).every((n,i)=>shape(n,elements(b)[i]))
  const apply=(text,edits)=>{for(const e of [...edits].sort((a,b)=>b.start-a.start))text=text.slice(0,e.start)+e.replacement+text.slice(e.end);return text}
  try{
    const a=parse(source),b=parse(code),s=a.descriptor,d=b.descriptor
    if(a.errors.length||b.errors.length||!s.script||!d.script||!s.template||!d.template)return none
    const sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.script.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta)
    if(!safe(sr)||!safe(tr)||ta.program.directives.length)return none
    const computed=one(tr,'computed'),props=computed?.value?.properties??[],owned=props.filter(p=>/^__sourceKey_[0-9a-f]{12}_slots$/.test(key(p)))
    if(owned.length!==1||!safe(computed.value))return none
    const slot=key(owned[0]),prefix=slot.slice(0,-6)
    if(source.includes(prefix))return none
    const header=ta.program.body.slice(0,3)
    if(header.length!==3||!t.isVariableDeclaration(header[0],{kind:'const'})||!t.isVariableDeclaration(header[1],{kind:'let'})
      ||!t.isFunctionDeclaration(header[2])||header[2].id?.name!==prefix+'_token')return none
    const errors=[],st=dom.parse(s.template.content,{onError:e=>errors.push(e)}),tt=dom.parse(d.template.content,{onError:e=>errors.push(e)})
    if(errors.length||!shape(st,tt))return none
    const matches=[],expectedFor=`${prefix}_item in ${slot} trackby ${prefix}_item.key`
    const walk=(x,y)=>{
      const f=y.props?.filter(p=>p.type===6&&p.name==='s-for'&&p.value?.content===expectedFor)??[]
      if(f.length===1){const binds=x.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content==='key'&&!p.modifiers.length)
        if(binds.length===1&&binds[0].exp)matches.push({source:x,target:y,for:f[0],expr:parser.parseExpression(binds[0].exp.content)})}
      elements(x).forEach((n,i)=>walk(n,elements(y)[i]))
    }
    walk(st,tt)
    if(matches.length!==1)return none
    const row=matches[0],expression=print(row.expr)
    if(/["&\\]/.test(expression))return none
    const edits=[{start:d.template.loc.start.offset+row.for.loc.start.offset,end:d.template.loc.start.offset+row.for.loc.end.offset,
      replacement:'key="{{'+expression+'}}"',rule:'prepare_source_single_keyed_child_artifact_v41'},
      {start:d.script.loc.start.offset+header[0].start,end:d.script.loc.start.offset+header[2].end,
        replacement:'',rule:'prepare_source_single_keyed_child_artifact_v41'},
      {start:d.script.loc.start.offset+computed.value.start,end:d.script.loc.start.offset+computed.value.end,
        replacement:'{'+props.filter(p=>p!==owned[0]).map(p=>d.script.content.slice(p.start,p.end)).join(',')+'}',
        rule:'prepare_source_single_keyed_child_artifact_v41'}]
    const analyzed=apply(code,edits),expected=singletonKeyPlan(source,analyzed,require)
    if(expected.proofs.length!==1||expected.proofs[0].names.slots!==slot)return none
    const rebuilt=apply(analyzed,expected.edits),rb=parse(rebuilt)
    if(rb.errors.length||rb.descriptor.template.content!==d.template.content
      ||print(parser.parse(rb.descriptor.script.content,{sourceType:'unambiguous'}))!==print(ta))return none
    return {code:analyzed,edits,applied:true,ownership_proven:true,production_admission:false,
      source_path:expected.proofs[0].source_path,source_key_expression:expression,names:expected.proofs[0].names,
      proof:'source_ast_owner_and_complete_regenerated_script_template_artifact_match',nan_key_epoch_supported:false}
  }catch{return none}
}
