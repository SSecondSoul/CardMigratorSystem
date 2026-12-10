// Preserve Source SFC CSS ownership in physical standalone San output.
// No changes to Vue rendering, CSS metrics, thresholds or Source files.
export function sourceScopedStylePlan(source,code,require){
  const result=analyzeScopedStyle(source,code,require)
  return Array.isArray(result)?{edits:[],ownership_proven:false,applied:false}:result
}
export function sourceScopedStyleEdits(source,code,require){return sourceScopedStylePlan(source,code,require).edits}
export function sourceScopedStyleAnalysisEdits(source,code,require){
  const plan=sourceScopedStylePlan(source,code,require)
  return plan.ownership_proven&&plan.applied?plan.analysis_edits:[]
}
function analyzeScopedStyle(source,code,require){
  const {parse,compileStyle}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),
    parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    postcss=require('postcss'),{createHash}=require('crypto'),{isHTMLTag,isSVGTag}=require('@vue/shared'),
    {one,safe,sourceParent,registered}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const native=tag=>isHTMLTag(tag)||isSVGTag(tag)
  const elements=n=>(n.children??[]).filter(c=>c.type===1)
  const live=n=>(n.children??[]).filter(c=>c.type!==3&&(c.type!==2||c.content.trim()))
  const tag=s=>s.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
  // Ignore formatting only outside quoted/escaped CSS. Comma whitespace is
  // insignificant; spaces between value tokens (e.g. calc operators) remain.
  const cssText=(s,colon=false)=>{let out='',quote=null,space=false
    for(let i=0;i<s.length;i++){const c=s[i]
      if(c==='\\'){if(space){out+=' ';space=false}out+=c+(s[++i]??'');continue}
      if(quote){out+=c;if(c===quote)quote=null;continue}
      if(c==='"'||c==="'"){if(space&&!out.endsWith(',')&&!(colon&&out.endsWith(':')))out+=' ';space=false;out+=c;quote=c;continue}
      if(/\s/.test(c)){space=true;continue}
      if(c===','||colon&&c===':'){out=out.trimEnd()+c;space=false;continue}
      if(space&&!out.endsWith(',')&&!(colon&&out.endsWith(':'))){out+=' '}space=false
      if(c==='0'&&s[i+1]==='.'&&/\d/.test(s[i+2]??'')&&(i===0||/[\s,(+\-]/.test(s[i-1])))continue
      out+=c
    }return out.trim()}
  const cssTree=n=>n.type==='comment'?null:n.type==='root'?n.nodes.map(cssTree).filter(Boolean):
    n.type==='rule'?['rule',cssText(n.selector),n.nodes.map(cssTree).filter(Boolean)]:
    n.type==='decl'?['decl',n.prop,cssText(n.value),!!n.important]:
    n.type==='atrule'?['at',n.name,cssText(n.params,true),(n.nodes??[]).map(cssTree).filter(Boolean)]:null
  try{
    const a=parse(source),b=parse(code),s=a.descriptor,d=b.descriptor
    if(a.errors.length||b.errors.length||!s.template||!d.template||!s.script||!d.script||s.scriptSetup||d.scriptSetup
      ||!s.styles.some(p=>p.scoped)||s.styles.length!==d.styles.length||s.styles.some(p=>p.lang||p.module||p.src)
      ||d.styles.some(p=>p.lang||p.module||p.src||p.scoped)||s.cssVars.length||d.cssVars.length)return []
    if(s.styles.some(p=>/:deep\(|:global\(|:slotted\(|>>>|\/deep\//.test(p.content)))return []
    const id='data-v-cm'+createHash('sha256').update(source).digest('hex').slice(0,12)
    if(source.includes(id))return []
    const applied=code.includes(id)
    for(let i=0;i<s.styles.length;i++){
      const expected=applied&&s.styles[i].scoped?compileStyle({source:s.styles[i].content,id,scoped:true}):{code:s.styles[i].content,errors:[]}
      if(expected.errors.length||JSON.stringify(cssTree(postcss.parse(expected.code)))!==
        JSON.stringify(cssTree(postcss.parse(d.styles[i].content))))return []
    }
    const sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.script.content,{sourceType:'unambiguous'}),
      sr=sourceParent(sa),tr=parentOf(ta)
    if(!safe(sr)||!safe(tr)||['mixins','extends','render','functional'].some(k=>one(sr,k)||one(tr,k)))return []
    // Native San definition binding must not be shadowed/rebound.
    let binding,valid=true
    traverse(ta,{Program(p){binding=p.scope.getBinding('san');if(p.scope.getBinding('require')||p.scope.getBinding('module'))valid=false}})
    if(!valid||!binding?.constant||!binding.path.isVariableDeclarator()||binding.path.parent.kind!=='const')return []
    const init=binding.path.node.init
    if(!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'}))return []
    // Only a complete regenerated owned artifact can pass the native San
    // capability to its fixed runtime factories. A prefix/name alone never
    // authorizes namespace escapes or suppresses the CSS/element-owner audit.
    const artifact=code.includes('__sourceOwners_')?require('./migration_pipeline/utils/owners/artifact.cjs').inspect(source,code):null
    const safeNativeRefs=new Set(artifact?.landed?artifact.safe_native_san_reference_offsets:[])
    for(const ref of binding.referencePaths){
      if(safeNativeRefs.has(ref.node.start))continue
      const p=ref.parentPath
      if(!p.isMemberExpression()||ref.key!=='object'||p.node.computed||!['defineComponent','DataTypes','nextTick'].includes(p.node.property.name))return []
      if(p.node.property.name==='defineComponent'&&(!p.parentPath.isCallExpression()||p.key!=='callee'))return []
      if(p.parentPath.isAssignmentExpression()&&p.key==='left'||p.parentPath.isUpdateExpression()||p.parentPath.isUnaryExpression({operator:'delete'}))return []
    }
    const errors=[],parseTemplate=text=>dom.parse(text,{onError:e=>errors.push(e)}),sm=parseTemplate(s.template.content),tm=parseTemplate(d.template.content)
    const sp=one(sr,'components')?.value,tp=one(tr,'components')?.value
    if((sp&&!safe(sp))||(tp&&!safe(tp)))return []
    const pairs=new Map(),sourceTags=new Set((sp?.properties??[]).map(p=>tag(key(p))))
    if(JSON.stringify([...sourceTags].sort())!==JSON.stringify([...new Set((tp?.properties??[]).map(p=>tag(key(p))))].sort()))return []
    const inlineTemplate=(o,block)=>{
      if(!safe(o)||one(o,'mixins')||one(o,'extends')||one(o,'render')||one(o,'components'))throw Error('opaque_child_template')
      const n=one(o,'template')?.value
      if(!t.isTemplateLiteral(n)||n.expressions.length||n.quasis[0].value.raw!==n.quasis[0].value.cooked)throw Error('encoded_child_template')
      return {ast:parseTemplate(n.quasis[0].value.raw),offset:block.loc.start.offset+n.start+1}
    }
    for(const name of sourceTags){
      const x=registered(sa,sr,name,false),y=registered(ta,tr,name,true)
      if(!x||!y)return []
      const u=inlineTemplate(x.object,s.script),v=inlineTemplate(y.object,d.script),sx=live(u.ast),tx=live(v.ast)
      if(sx.length!==1||tx.length!==1||sx[0].type!==1||tx[0].type!==1||!native(sx[0].tag)||sx[0].tag!==tx[0].tag)return []
      const nested=n=>elements(n).some(c=>!native(c.tag)&&c.tag!=='template'||nested(c))
      if(nested(u.ast)||nested(v.ast))return []
      pairs.set(name,{source:u,target:v,root:tx[0]})
    }
    const edits=[],analysis_edits=[],seen=new Set(),add=(n,offset)=>{
      const at=offset+n.loc.start.offset+1+n.tag.length
      const attrs=n.props.filter(p=>p.type===6&&p.name.startsWith('data-v-'))
      if(applied?attrs.length!==1||attrs[0].name!==id||attrs[0].value:attrs.length)throw Error('existing_scope_owner')
      if(!code.slice(at-n.tag.length-1,at).startsWith('<'+n.tag))throw Error('template_offset_unproven')
      if(applied&&(offset+attrs[0].loc.start.offset!==at+1||code.slice(at,at+id.length+1)!==' '+id))throw Error('unknown_compiler_attribute_serialization')
      if(!seen.has(at)){seen.add(at)
        if(!applied)edits.push({start:at,end:at,replacement:' '+id,rule:'source_sfc_scoped_css_ownership_v34'})
        else analysis_edits.push({start:at,end:at+id.length+1,replacement:'',rule:'source_scoped_style_analysis_preparation_v34'})
      }
    }
    const used=new Set(),visit=(n,sourceSide,offset)=>{
      if(n.type===1){
        if(['slot','component','transition','transition-group','keep-alive','teleport','suspense'].includes(n.tag))throw Error('dynamic_scope_owner')
        if(native(n.tag)){if(!sourceSide)add(n,offset)}
        else if(n.tag!=='template'){
          const pair=pairs.get(tag(n.tag));if(!pair)throw Error('unregistered_scope_owner')
          used.add(tag(n.tag))
        }
      }
      for(const c of elements(n))visit(c,sourceSide,offset)
    }
    visit(sm,true,0);visit(tm,false,d.template.loc.start.offset)
    for(const name of used){const p=pairs.get(name);add(p.root,p.target.offset)}
    if(errors.length)return []
    const audit=(n,offset)=>{
      if(n.type===1&&n.props.some(p=>p.type===6&&p.name===id)&&!seen.has(offset+n.loc.start.offset+1+n.tag.length))throw Error('scope_attribute_outside_owner')
      for(const c of elements(n))audit(c,offset)
    }
    audit(tm,d.template.loc.start.offset);for(const p of pairs.values())audit(p.target.ast,p.target.offset)
    for(let i=0;i<d.styles.length;i++)if(s.styles[i].scoped&&!applied){
      // The full ordered declaration/selector tree was matched above. Use its
      // Source spelling as one stable compiler input on every re-normalization.
      const css=compileStyle({source:s.styles[i].content,id,scoped:true})
      if(css.errors.length)return []
      edits.push({start:d.styles[i].loc.start.offset,end:d.styles[i].loc.end.offset,replacement:css.code,rule:'source_sfc_scoped_css_ownership_v34'})
    }
    if(applied)for(let i=0;i<d.styles.length;i++)if(s.styles[i].scoped)analysis_edits.push({
      start:d.styles[i].loc.start.offset,end:d.styles[i].loc.end.offset,replacement:s.styles[i].content,
      rule:'source_scoped_style_analysis_preparation_v34'})
    return {edits:edits.sort((a,b)=>a.start-b.start),analysis_edits:analysis_edits.sort((a,b)=>a.start-b.start),scope_id:id,ownership_proven:true,applied,
      boundary:'Source-matching CSS, static SFC-owned native elements and direct registered single native child roots only; no dynamic/deep/slot scope inference.'}
  }catch{return []}
}


