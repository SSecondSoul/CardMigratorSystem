// Local option-shape normalization only, never source component generation.
export function duplicateRegistryEdits(code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),traverse=require('@babel/traverse').default,
    t=require('@babel/types'),{parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  try{
    const block=parse(code).descriptor.script;if(!block)return []
    const ast=parser.parse(block.content,{sourceType:'unambiguous',tokens:true}),parent=parentOf(ast)
    if(!parent)return []
    let scope;traverse(ast,{Program(p){scope=p.scope;p.stop()}})
    const san=scope.getBinding('san'),init=san?.path.node.init
    if(scope.getBinding('module')||scope.getBinding('require')||san?.kind!=='const'||!san.constant
      ||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1
      ||!t.isStringLiteral(init.arguments[0],{value:'san'}))return []
    const registries=parent.properties.filter(p=>key(p)==='components')
    if(registries.length<2)return []
    const pure=p=>t.isObjectProperty(p)&&t.isObjectExpression(p.value)
      &&p.value.properties.every(q=>t.isObjectProperty(q)&&typeof key(q)==='string'
        &&!['__proto__','prototype','constructor'].includes(key(q))&&t.isIdentifier(q.value)
        &&(()=>{const b=scope.getBinding(q.value.name);return b?.kind==='const'&&b.constant
          &&b.path.isVariableDeclarator()&&b.path.parentPath.parentPath.isProgram()&&b.path.node.end<parent.start})())
      &&new Set(p.value.properties.map(key)).size===p.value.properties.length
    if(!registries.every(pure))return []
    // Preserve BOTH last-value semantics and the first key insertion position.
    // Moving these pure literal/initialized-const reads cannot erase effects.
    const first=registries[0],last=registries.at(-1),base=block.loc.start.offset,
      edits=[{start:base+first.value.start,end:base+first.value.end,
        replacement:block.content.slice(last.value.start,last.value.end),rule:'pure_duplicate_component_registry_v16'}]
    for(const p of registries.slice(1)){
      const i=parent.properties.indexOf(p),previous=parent.properties[i-1],commas=ast.tokens.filter(tok=>
        tok.type.label===','&&tok.start>=previous.end&&tok.end<=p.start)
      if(commas.length!==1)return []
      edits.push({start:base+commas[0].start,end:base+p.end,replacement:'',rule:'pure_duplicate_component_registry_v16'})
    }
    return edits
  }catch{return []}
}

export function sourceOptionMethodEdits(source,code,require){
  const t=require('@babel/types'),parser=require('@babel/parser'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,sourceParent,registered}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),edits=[]
  try{
    const a=parse(source).descriptor.script,b=parse(code).descriptor.script;if(!a||!b)return edits
    const sa=parser.parse(a.content,{sourceType:'unambiguous'}),ta=parser.parse(b.content,{sourceType:'unambiguous'}),
      sr=sourceParent(sa),tr=parentOf(ta)
    if(!safe(sr)||!safe(tr))return edits
    let scope,srcScope;traverse(ta,{Program(p){scope=p.scope;p.stop()}});traverse(sa,{Program(p){srcScope=p.scope;p.stop()}})
    const binding=scope.getBinding('san'),init=binding?.path.node.init
    if(scope.getBinding('module')||srcScope.getBinding('module')||scope.getBinding('require')
      ||binding?.kind!=='const'||!binding.constant||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})
      ||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'}))return edits
    let mutated=false
    traverse(ta,{AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object
      if(t.isIdentifier(n,{name:'san'}))mutated=true}})
    if(mutated)return edits
    const queue=[[sr,tr]],seen=new Set(),reserved=new Set(['data','watch','fire','ref','dispose','attach','template','components','dataTypes','constructor','prototype','__proto__'])
    const add=(s,d)=>{
      const f=d?.value
      if(!t.isObjectMethod(s)||s.kind!=='method'||!t.isObjectProperty(d)||d.computed
        ||!t.isFunctionExpression(f)||f.id||f.async!==s.async||f.generator!==s.generator||f.params.length!==s.params.length)return
      const method=t.objectMethod('method',t.cloneNode(d.key),f.params.map(p=>t.cloneNode(p,true)),t.cloneNode(f.body,true),false,f.generator,f.async)
      edits.push({start:b.loc.start.offset+d.start,end:b.loc.start.offset+d.end,replacement:generate(method).code,
        rule:'source_owned_option_method_shape_v16'})
    }
    while(queue.length){
      const [s,d]=queue.shift();if(seen.has(d))continue;seen.add(d)
      const methods=one(s,'methods')?.value
      if(safe(methods))for(const m of methods.properties)if(!reserved.has(key(m))
        &&!['initData','inited','attached','disposed','computed','updated','compiled'].includes(key(m)))add(m,one(d,key(m)))
      add(one(s,'data'),one(d,'initData'))
      for(const [src,dst] of [['created','inited'],['mounted','attached'],['beforeDestroy','disposed']])add(one(s,src),one(d,dst))
      const sc=one(s,'computed')?.value,dc=one(d,'computed')?.value
      if(safe(sc)&&safe(dc))for(const p of sc.properties)add(p,one(dc,key(p)))
      const registry=one(s,'components')?.value;if(!safe(registry))continue
      const tag=n=>n.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
      for(const k of new Set(registry.properties.map(p=>tag(key(p))))){const a=registered(sa,s,k,false),b=registered(ta,d,k,true);if(a&&b)queue.push([a.object,b.object])}
    }
    return edits
  }catch{return []}
}
