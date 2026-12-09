// Syntax-only repair of a lost close on a source-owned array initialization.
// No source execution, payload replacement, bootstrap-guard removal or quality waiver.
export function sourceCreatedCallClose(source,code,require){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,sourceParent}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return []
    let at
    try{parser.parse(y.content,{sourceType:'unambiguous'});return []}catch(e){at=e.pos}
    if(!Number.isInteger(at)||y.content[at]!=='}')return []
    const fixed=y.content.slice(0,at)+')'+y.content.slice(at),
      sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(fixed,{sourceType:'unambiguous'}),
      s=sourceParent(sa),d=parentOf(ta)
    if(!safe(s)||!safe(d)||['mixins','extends'].some(k=>one(s,k)||one(d,k)))return []
    let sp,tp
    traverse(sa,{Program(p){sp=p.scope;p.stop()}});traverse(ta,{Program(p){tp=p.scope;p.stop()}})
    const bind=tp.getBinding('san'),init=bind?.path.node.init
    if(sp.getBinding('module')||tp.getBinding('module')||tp.getBinding('require')||bind?.kind!=='const'||!bind.constant
      ||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1
      ||!t.isStringLiteral(init.arguments[0],{value:'san'}))return []
    const fn=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator&&!n.params.length&&!n.body.directives?.length
    const created=one(s,'created'),inited=one(d,'inited'),data=one(s,'data'),methods=one(s,'methods')?.value
    if(![created,inited,data].every(fn)||created.body.body.length!==1||!safe(methods)||data.body.body.length!==1
      ||!t.isReturnStatement(data.body.body[0])||!safe(data.body.body[0].argument))return []
    const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&t.isIdentifier(n.property,{name})
    const plainKey=k=>typeof k==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(k)
      &&!['data','watch','fire','initData','inited','attached','disposed','constructor','prototype','__proto__'].includes(k)
    const arrayProps=new Set((one(s,'props')?.value?.properties??[]).filter(p=>
      t.isIdentifier(p.value,{name:'Array'})||t.isIdentifier(one(p.value,'type')?.value,{name:'Array'})).map(key).filter(plainKey))
    if(!arrayProps.size||sp.getBinding('Array'))return []
    const statement=created.body.body[0],c=t.isExpressionStatement(statement)&&statement.expression
    if(!t.isCallExpression(c)||c.optional||c.arguments.length!==2||!t.isStringLiteral(c.arguments[0])
      ||!t.isMemberExpression(c.callee)||c.callee.computed||!t.isThisExpression(c.callee.object))return []
    const root=c.arguments[0].value,setter=one(methods,c.callee.property.name),e=setter?.body?.body?.[0]?.expression
    if(!plainKey(root)||!t.isArrayExpression(one(data.body.body[0].argument,root)?.value)||one(methods,root)
      ||one(one(s,'props')?.value,root)||one(one(s,'computed')?.value,root)
      ||!t.isObjectMethod(setter)||setter.kind!=='method'||setter.async||setter.generator||setter.params.length!==2
      ||setter.params.some(p=>!t.isIdentifier(p))||setter.params[0].name===setter.params[1].name
      ||setter.body.directives?.length||setter.body.body.length!==1||!t.isAssignmentExpression(e,{operator:'='})
      ||!t.isMemberExpression(e.left)||!e.left.computed||!t.isThisExpression(e.left.object)
      ||!t.isIdentifier(e.left.property,{name:setter.params[0].name})||!t.isIdentifier(e.right,{name:setter.params[1].name}))return []
    const payload=c.arguments[1]
    if(!t.isCallExpression(payload)||!t.isMemberExpression(payload.callee)||payload.callee.computed
      ||!t.isIdentifier(payload.callee.property,{name:'map'})||!t.isMemberExpression(payload.callee.object)
      ||payload.callee.object.computed||!t.isThisExpression(payload.callee.object.object)
      ||!arrayProps.has(payload.callee.object.property.name))return []
    const native=new Set(['Object','Array','Math','Number','String','Boolean','JSON','undefined','NaN','Infinity'])
    let bad=false
    const closed=(ast,hook)=>traverse(ast,{
      ReferencedIdentifier(p){if(p.node.start<hook.start||p.node.end>hook.end)return
        const binding=p.scope.getBinding(p.node.name)
        if(binding?(binding.path.node.start<hook.start||binding.path.node.end>hook.end):!native.has(p.node.name))bad=true},
      AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object
        if(t.isIdentifier(n)&&(['san',...native].includes(n.name)))bad=true},
      UpdateExpression(p){let n=p.node.argument;while(t.isMemberExpression(n))n=n.object
        if(t.isIdentifier(n)&&(['san',...native].includes(n.name)))bad=true}
    })
    closed(sa,created);closed(ta,inited)
    if(bad)return []
    // Each const is exactly a current prop read (optionally || []), not an
    // opaque captured value. Alias substitutions follow lexical bindings so
    // a same-spelled callback parameter cannot borrow a prop-read witness.
    const aliases=new Map(),statements=inited.body.body,last=statements.at(-1),target=t.isExpressionStatement(last)&&last.expression
    if(!t.isCallExpression(target)||!t.isMemberExpression(target.callee)||target.callee.computed
      ||!own(target.callee.object,'data')||!t.isIdentifier(target.callee.property,{name:'set'})||target.arguments.length!==2
      ||!t.isStringLiteral(target.arguments[0],{value:root})||target.end!==at+1)return []
    const dataRead=n=>t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed
      &&own(n.callee.object,'data')&&t.isIdentifier(n.callee.property,{name:'get'})&&n.arguments.length===1
      &&t.isStringLiteral(n.arguments[0])&&arrayProps.has(n.arguments[0].value)
    for(const st of statements.slice(0,-1)){
      if(!t.isVariableDeclaration(st,{kind:'const'})||st.declarations.length!==1)return []
      const decl=st.declarations[0],value=decl.init,read=dataRead(value)?value
        :t.isLogicalExpression(value,{operator:'||'})&&t.isArrayExpression(value.right)&&!value.right.elements.length&&dataRead(value.left)?value.left:null
      if(!t.isIdentifier(decl.id)||!read)return []
      let binding
      traverse(ta,{VariableDeclarator(p){if(p.node===decl){binding=p.scope.getBinding(decl.id.name);p.stop()}}})
      if(!binding?.constant||!binding.referencePaths.length)return []
      for(const ref of binding.referencePaths){if(ref.node.start<target.start||ref.node.end>target.end)return []
        aliases.set(ref.node.start,read)}
    }
    function lower(n,sourceSide){
      if(!n||typeof n!=='object')return n
      if(Array.isArray(n))return n.map(v=>lower(v,sourceSide))
      if(sourceSide&&t.isFunction(n)&&!t.isArrowFunctionExpression(n))throw Error('unknown_receiver')
      if(sourceSide&&t.isMemberExpression(n)&&t.isThisExpression(n.object)){
        if(n.computed||!arrayProps.has(n.property.name))throw Error('unknown_source_read')
        return parser.parseExpression('this.data.get('+JSON.stringify(n.property.name)+')')
      }
      if(sourceSide&&t.isThisExpression(n))throw Error('escaped_source_instance')
      if(!sourceSide&&t.isIdentifier(n)&&aliases.has(n.start))return t.cloneNode(aliases.get(n.start),true)
      const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=lower(v,sourceSide)
      return out
    }
    const clean=n=>Array.isArray(n)?n.map(clean):n&&typeof n==='object'?Object.fromEntries(Object.entries(n)
      .filter(([k])=>!['loc','start','end','extra','leadingComments','trailingComments','innerComments'].includes(k))
      .map(([k,v])=>[k,clean(v)])):n
    const compact=n=>generate(clean(n),{compact:true,comments:false}).code
    if(compact(lower(payload,true))!==compact(lower(target.arguments[1],false)))return []
    const offset=y.loc.start.offset+at
    return [{start:offset,end:offset,replacement:')',rule:'source_owned_created_call_closing_parenthesis_v7'}]
  }catch{return []}
}
