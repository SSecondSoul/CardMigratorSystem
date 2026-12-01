// Local native-property proofs. Callers establish source/target owner, path and
// all ancestor loop/conditional scopes. Never evaluate uploaded JavaScript.
const key=p=>!p.computed&&(p.key?.name??p.key?.value)
const one=(o,k)=>{const ps=o?.properties?.filter(p=>key(p)===k)??[];return ps.length===1?ps[0]:null}
const raw=(n,k)=>n.props.filter(p=>p.type===6&&p.name===k)
const bound=(n,k)=>n.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content===k)
const denied=new Set(['__proto__','prototype','constructor'])

function roots(owner,aliases){
  const names=new Set(aliases)
  if(!owner||owner.properties.some(p=>!key(p)||['mixins','extends','setup'].includes(key(p))))return null
  // Getters and namespace reflection can invalidate the ordinary data-read
  // assumption. Arbitrary externally supplied objects are not this contract.
  let opaque=false
  function visit(n){
    if(!n||typeof n!=='object')return
    if(n.type==='ObjectMethod'&&['get','set'].includes(n.kind))opaque=true
    if(n.type==='CallExpression'&&n.callee?.type==='MemberExpression'&&['defineProperty','defineProperties','setPrototypeOf'].includes(n.callee.property?.name))opaque=true
    for(const [k,v] of Object.entries(n))if(!['loc','extra'].includes(k)){
      if(Array.isArray(v))v.forEach(visit);else if(v&&typeof v==='object')visit(v)
    }
  }
  visit(owner);if(opaque)return null
  const props=one(owner,'props')?.value
  if(props?.type==='ArrayExpression')for(const p of props.elements){if(p?.type!=='StringLiteral')return null;names.add(p.value)}
  else if(props){if(props.type!=='ObjectExpression'||props.properties.some(p=>!key(p)))return null;props.properties.forEach(p=>names.add(key(p)))}
  const data=one(owner,'data'),fn=data?.type==='ObjectMethod'?data:data?.value
  if(fn?.body?.body)for(const statement of fn.body.body)if(statement.type==='ReturnStatement'&&statement.argument?.type==='ObjectExpression'){
    if(statement.argument.properties.some(p=>p.type!=='ObjectProperty'||!key(p)))return null
    statement.argument.properties.forEach(p=>names.add(key(p)))
  }
  for(const p of one(owner,'computed')?.value?.properties??[])names.delete(key(p))
  return names
}

function serialize(tree,t){return tree.text!==undefined?t.stringLiteral(tree.text.trim()):t.conditionalExpression(tree.test,serialize(tree.yes,t),serialize(tree.no,t))}
function whitespaceChanged(a){return a.text!==undefined?a.text!==a.text.trim():whitespaceChanged(a.yes)||whitespaceChanged(a.no)}
function canEmpty(a){return a.text!==undefined?!a.text.trim():canEmpty(a.yes)||canEmpty(a.no)}

export function nativePropertyEdits(src,node,owner,aliases,require,canonical){
  const edits=[],babel=require('@babel/parser'),t=require('@babel/types'),generate=require('@babel/generator').default
  const {finiteClass:finite,finiteLeaves:leaves,equivalentFiniteClass:equivalent,pureClassRead:pure}=require('./migration_pipeline/utils/class_binding_semantics.cjs')
  const names=roots(owner,aliases);if(!names)return edits
  const print=n=>generate(n,{compact:true,comments:false,jsescOption:{quotes:'single',minimal:true}}).code
  const add=(p,replacement,rule)=>edits.push({start:p.loc.start.offset,end:p.loc.end.offset,replacement,rule})
  const html=(name,expr,quote='"')=>{
    if(expr.includes(quote)||/[&<>]/.test(expr.replace(/(?:<=?|>=?)/g,'')))return null
    try{require('san').parseTemplate('<div '+name+'='+quote+'{{'+expr+'}}'+quote+'></div>')}catch{return null}
    return name+'='+quote+'{{'+expr+'}}'+quote
  }
  const dynamicType=bound(src,'type').length||src.props.some(p=>p.type===7&&p.name==='bind'&&!p.arg)
  // Preserve source event ordering: :value must NOT silently become v-model.
  for(const name of ['value','checked','style','class','disabled','selected']){
    const source=bound(src,name),actual=raw(node,name),models=src.props.filter(p=>p.type===7&&p.name==='model')
    if(source.length!==1||source[0].modifiers.length||actual.length!==1||!actual[0].value||models.length||dynamicType)continue
    const m=/^\s*{=([\s\S]+)=}\s*$/.exec(actual[0].value.content)
    if(!m)continue
    try{
      if(canonical(source[0].exp.content)!==canonical(m[1],true))continue
      const replacement=html(name,m[1].trim(),actual[0].value.loc.source[0])
      if(replacement)add(actual[0],replacement,'source_native_one_way_binding_mode_v19')
    }catch{/* Wrong operands are never a mode-only repair. */}
  }
  // Actual HTML attribute reflection; never ignore an observed DOM attribute.
  if(['input','select','textarea'].includes(node.tag)&&!dynamicType&&!src.props.some(p=>p.type===7&&p.name==='model')
      &&!node.props.some(p=>p.type===6&&['defaultvalue','value'].includes(p.name.toLowerCase())&&p.name!=='value')
      &&!raw(src,'multiple').length&&!bound(src,'multiple').length&&!raw(node,'multiple').length){
    const source=bound(src,'value'),actual=raw(node,'value'),type=raw(src,'type'),targetType=raw(node,'type')
    const goodType=node.tag!=='input'||['text','number','range','search','email','url','tel','password','hidden','date','datetime-local','time','month','week'].includes(type[0]?.value?.content??'text')
    if(source.length===1&&!source[0].modifiers.length&&actual.length===1&&type.length<=1&&targetType.length===type.length
        &&(type[0]?.value?.content??'text')===(targetType[0]?.value?.content??'text')&&goodType){
      const m=/^\s*{{([\s\S]+)}}\s*$/.exec(actual[0].value?.content??'')
      try{
        const expr=source[0].exp.content,ast=babel.parseExpression(expr)
        // v1/v2 retain their root-identifier cases. This extension is a proven
        // path (or a single select/time control), not arbitrary render calls.
        if(m&&canonical(expr)===canonical(m[1],true)&&pure(ast,names)
            &&(t.isMemberExpression(ast)||node.tag==='select'||type[0]?.value?.content==='time')){
          const alias=html('VALUE',print(ast),actual[0].value.loc.source[0])
          if(alias)edits.push({start:actual[0].loc.end.offset,end:actual[0].loc.end.offset,replacement:' '+alias,rule:'source_native_member_value_reflection_v19'})
        }
      }catch{/* Effectful or unproven paths retain their diagnostics. */}
    }
  }
  // Finite string class branches, including ordered object maps and literal
  // prefixes. Enumerate <=16 leaves without dropping/reordering a condition.
  const source=bound(src,'class'),actual=raw(node,'class'),fixed=raw(src,'class')
  if(source.length===1&&!source[0].modifiers.length&&actual.length===1&&actual[0].value&&fixed.length<=1
      &&!node.props.some(p=>p.type===6&&p.name.toLowerCase()==='classname'))try{
    let sourceAst=babel.parseExpression(source[0].exp.content)
    if(fixed.length)sourceAst=t.binaryExpression('+',t.stringLiteral(fixed[0].value.content+' '),sourceAst)
    // This finite grammar has no brace-bearing literals, objects or calls in
    // target chunks. Complete Babel parses below reject a premature boundary.
    const text=actual[0].value.loc.source.slice(1,-1),parts=[];let at=0
    for(const m of text.matchAll(/{{([\s\S]*?)}}/g)){
      parts.push({text:text.slice(at,m.index)},{expression:m[1]});at=m.index+m[0].length
    }
    parts.push({text:text.slice(at)})
    if(parts.some(p=>p.text!==undefined&&/[{}]/.test(p.text)))return edits
    const targetAst=parts.map(p=>p.text!==undefined?t.stringLiteral(p.text):babel.parseExpression(p.expression))
      .reduce((a,b)=>t.binaryExpression('+',a,b),t.stringLiteral(''))
    const a=finite(sourceAst,names),b=finite(targetAst,names)
    const canonicalAst=n=>canonical(print(n))
    if(a&&b&&leaves(a)<=16&&equivalent(a,b,canonicalAst)&&(whitespaceChanged(b)||canEmpty(a))){
      const expr=print(serialize(a,t)),classAttr=html('class',expr),alias=canEmpty(a)?html('className',expr):''
      if(classAttr&&alias!==null)add(actual[0],classAttr+(alias?' '+alias:''),'source_finite_class_serialization_v19')
    }
  }catch{/* Nonfinite values, wrong tokens/conditions and captures stay strict. */}
  return edits
}
