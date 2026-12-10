'use strict';
const {createRequire}=require('node:module'),path=require('node:path');
const engineRequire=createRequire(path.join(__dirname,'../../package.json'));
// Source Vue numeric v-for literals denote 1..N. A San numeric RHS does not.
// Repair only paired, registered owners and identical element/scope paths.
function literalRangePlan(source,code,require=engineRequire){
  const {parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),
    t=require('@babel/types'),generate=require('@babel/generator').default,traverse=require('@babel/traverse').default,
    {one,safe,sourceParent,registered}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const result={code,edits:[],proofs:[],findings:[],reviews:[],production_admission:true}
  const print=n=>generate(n,{compact:true,comments:false}).code,parseExpr=raw=>parser.parseExpression(raw)
  const normalizedTag=tag=>tag.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
  const elements=node=>(node.children??[]).filter(n=>n.type===1)
  const attribute=(node,name)=>{const rows=node.props.filter(p=>p.type===6&&p.name===name);return rows.length===1?rows[0]:null}
  const directive=(node,name)=>{const rows=node.props.filter(p=>p.type===7&&p.name===name);return rows.length===1?rows[0]:null}
  function loop(raw,vue){
    if(raw===undefined)return null
    const match=/^\s*(\()?\s*([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s*(\))?\s+in\s+([\s\S]+?)(\s+trackby\s+[\s\S]+)?\s*$/.exec(raw)
    if(!match||!!match[1]!==!!match[4]||match[2]===match[3])return null
    try{return {aliases:[match[2],match[3]].filter(Boolean),expression:parseExpr(match[5]),rawExpression:match[5],track:match[6]??'',tuple:!!match[1],raw}}
    catch{return null}
  }
  function template(c,owner,parent){
    if(parent&&c.descriptor.template)return {text:c.descriptor.template.content,site:'sfc',start:c.descriptor.template.loc.start.offset,end:c.descriptor.template.loc.end.offset}
    const p=one(owner,'template')?.value
    if(t.isStringLiteral(p))return {text:p.value,site:'literal',literal_kind:'string',start:c.base+p.start,end:c.base+p.end}
    if(t.isTemplateLiteral(p)&&!p.expressions.length)return {text:p.quasis.map(q=>q.value.cooked).join(''),site:'literal',literal_kind:'template',start:c.base+p.start,end:c.base+p.end}
    return null
  }
  function scope(node,vue,ignoreOwnLoop=false){
    const forProperty=vue?directive(node,'for'):attribute(node,'s-for'),
      value=vue?forProperty?.exp?.content:forProperty?.value?.content,
      parsed=value===undefined?null:loop(value,vue)
    if(forProperty&&!parsed)return null
    const conditions=[]
    for(const name of ['if','else-if','else']){
      const p=vue?directive(node,name):attribute(node,name==='else-if'?'s-elif':'s-'+name)
      if(!p)continue
      const raw=vue?p.exp?.content:p.value?.content
      if(name!=='else'&&!raw)return null
      conditions.push([name,raw?print(parseExpr(raw)):''])
    }
    return JSON.stringify({conditions,loop:parsed?{aliases:parsed.aliases,expression:ignoreOwnLoop?'literal-range-slot':print(parsed.expression)}:null})
  }
  try{
    const a=parse(source),b=parse(code)
    if(a.errors.length||b.errors.length||!a.descriptor.script||!b.descriptor.script||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return result
    const sa=parser.parse(a.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(b.descriptor.script.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta)
    if(!safe(sr)||!safe(tr)||['mixins','extends','setup'].some(name=>one(sr,name)||one(tr,name)))return result
    let binding;traverse(ta,{Program(p){binding=p.scope.getBinding('san');p.stop()}})
    const init=binding?.path.node.init
    if(!binding?.constant||binding.kind!=='const'||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})
      ||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'}))return result
    const s={descriptor:a.descriptor,base:a.descriptor.script.loc.start.offset},d={descriptor:b.descriptor,base:b.descriptor.script.loc.start.offset}
    const owners=[{source:sr,target:tr,path:'parent',parent:true}],seen=new Set(),localEdits=[]
    for(let index=0;index<owners.length;index++){
      const owner=owners[index]
      if(seen.has(owner.source))continue
      seen.add(owner.source)
      const left=template(s,owner.source,owner.parent),right=template(d,owner.target,owner.parent)
      const registry=one(owner.source,'components')?.value
      if(safe(registry))for(const p of registry.properties){
        const tag=normalizedTag(key(p)),x=registered(sa,owner.source,tag,false),y=registered(ta,owner.target,tag,true)
        if(x&&y)owners.push({source:x.object,target:y.object,path:owner.path+'.components.'+tag,parent:false})
      }
      if(!left||!right)continue
      const errors=[],x=dom.parse(left.text,{onError:e=>errors.push(e)}),y=dom.parse(right.text,{onError:e=>errors.push(e)})
      if(errors.length)continue
      const edits=[]
      function pair(a,b,path,inherited){
        const as=elements(a),bs=elements(b)
        if(as.length!==bs.length)return
        for(let i=0;i<as.length;i++){
          const sourceNode=as[i],targetNode=bs[i]
          if(normalizedTag(sourceNode.tag)!==normalizedTag(targetNode.tag))continue
          const sourceFor=directive(sourceNode,'for'),targetFor=attribute(targetNode,'s-for'),
            sourceLoop=sourceFor?.exp?loop(sourceFor.exp.content,true):null,targetLoop=targetFor?.value?loop(targetFor.value.content,false):null
          const sourceScope=scope(sourceNode,true),targetScope=scope(targetNode,false)
          let context=inherited&&sourceScope!==null&&targetScope!==null&&sourceScope===targetScope
          if(inherited&&sourceLoop&&targetLoop&&JSON.stringify(sourceLoop.aliases)===JSON.stringify(targetLoop.aliases)
            &&t.isNumericLiteral(sourceLoop.expression)&&Number.isInteger(sourceLoop.expression.value)
            &&sourceLoop.expression.value>=0&&sourceLoop.expression.value<=1000
            &&scope(sourceNode,true,true)===scope(targetNode,false,true)){
            const count=sourceLoop.expression.value,wanted=Array.from({length:count},(_,i)=>i+1),actual=targetLoop.expression
            const landed=t.isArrayExpression(actual)&&actual.elements.length===count&&actual.elements.every((n,j)=>t.isNumericLiteral(n,{value:j+1}))
            const rawTarget=t.isNumericLiteral(actual)||t.isArrayExpression(actual)&&actual.elements.every(t.isNumericLiteral)
            if(rawTarget){
              const keyBinding=sourceNode.props.find(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content==='key'&&!p.modifiers.length),
                bareTrack=attribute(targetNode,'trackby'),hasSourceTrack=sourceNode.props.some(p=>p.type===6&&p.name==='trackby'
                  ||p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content==='trackby')
              let track=targetLoop.track,moveTrack=false
              if(bareTrack?.value&&keyBinding?.exp&&!hasSourceTrack){
                const sourceKey=parseExpr(keyBinding.exp.content),targetKey=parseExpr(bareTrack.value.content)
                if(t.isIdentifier(sourceKey)&&sourceLoop.aliases.includes(sourceKey.name)&&print(sourceKey)===print(targetKey)
                  &&(!track||print(parseExpr(track.replace(/^\s+trackby\s+/,'')))===print(sourceKey))){
                  track=' trackby '+print(sourceKey);moveTrack=true
                }
              }
              const proof={owner:owner.path,path:path.concat(i),count,source_aliases:sourceLoop.aliases,landed,
                source_literal_range_proven:true,registered_owner_proven:true,ancestor_scope_proven:true,
                source_element_pair_proven:true,body_and_track_expression_changed:false,trackby_representation_normalized:moveTrack,
                proof:'source_literal_integer_range_and_same_owner_element_scope'}
              result.proofs.push(proof)
              if(!landed){
                result.findings.push({code:'source_literal_numeric_range_not_landed',severity:'error',location:owner.path+'.template.'+path.concat(i).join('.'),
                  message:'Vue numeric v-for requires values 1..'+count+'; the corresponding San loop does not provide that literal sequence.'})
              }
              if(moveTrack)result.findings.push({code:'source_literal_range_key_representation_not_landed',severity:'error',
                location:owner.path+'.template.'+path.concat(i).join('.'),message:'The Source literal-range key must be a San s-for trackby clause, not an extra rendered trackby attribute.'})
              if(!landed||moveTrack){
                const raw=targetFor.value.loc.source
                if(!['"',"'"].includes(raw[0])||raw.at(-1)!==raw[0]||raw.slice(1,-1)!==targetFor.value.content){result.reviews.push({...proof,reason:'quoted_loop_spelling_unproven'});continue}
                const aliases=targetLoop.aliases.join(', '),range='['+wanted.join(',')+']'
                const replacement='s-for='+raw[0]+aliases+' in '+range+track+raw[0]
                edits.push({start:targetFor.loc.start.offset,end:targetFor.loc.end.offset,replacement,rule:'source_literal_numeric_range_v60'})
                if(moveTrack)edits.push({start:bareTrack.loc.start.offset,end:bareTrack.loc.end.offset,replacement:'',rule:'source_literal_range_key_representation_v60'})
              }
              context=true
            }
          }
          if(context)pair(sourceNode,targetNode,path.concat(i),true)
        }
      }
      pair(x,y,[],true)
      if(edits.length){
        let repaired=apply(right.text,edits)
        require('san').parseTemplate(repaired)
        const literal=right.literal_kind==='template'
          ?'`'+repaired.replace(/\\/g,'\\\\').replace(/`/g,'\\`').replace(/\$\{/g,'\\${').replace(/<\/script/gi,'<\\/script')+'`'
          :JSON.stringify(repaired).replace(/<\/script/gi,'<\\/script')
        localEdits.push({start:right.start,end:right.end,replacement:right.site==='literal'?literal:repaired,rule:'source_literal_numeric_range_v60'})
      }
    }
    result.edits=localEdits;result.code=apply(code,localEdits)
    if(localEdits.length){const after=parse(result.code);if(after.errors.length)throw Error('range_repair_sfc_invalid');parser.parse(after.descriptor.script.content,{sourceType:'unambiguous'})}
    return result
  }catch(e){return {...result,code,edits:[],error:e.message}}
}

function apply(text,edits){
  const sorted=[...edits].sort((a,b)=>b.start-a.start)
  if(sorted.some((e,i)=>i&&e.end>sorted[i-1].start))throw Error('overlapping_range_edits')
  for(const e of sorted)text=text.slice(0,e.start)+e.replacement+text.slice(e.end)
  return text
}


exports.literalRangePlan=literalRangePlan;
exports.run=function(input){const result=literalRangePlan(input.source,input.code);return {...result,code:input.repair?result.code:input.code,changes:input.repair&&result.code!==input.code?['source_literal_numeric_ranges_v60']:[]};};
if(require.main===module){try{process.stdout.write(JSON.stringify(exports.run(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));}catch(e){process.stdout.write(JSON.stringify({error:e.message}));}}
