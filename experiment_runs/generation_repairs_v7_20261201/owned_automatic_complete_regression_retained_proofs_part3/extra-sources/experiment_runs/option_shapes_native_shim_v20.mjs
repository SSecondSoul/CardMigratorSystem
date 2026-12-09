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
      const wrapper=one(d,'methods'),wrapped=wrapper?.value
      // Regex line anchors miss a methods wrapper in minified model output.
      // Flatten only a source-paired owner's declared, callable methods. Keep
      // the target's actual parameters/bodies; other semantic gates still run.
      const blocked=new Set([...reserved,'initData','inited','attached','disposed','computed','updated','compiled'])
      const lifecycle={inited:'created',attached:'mounted',disposed:'beforeDestroy',updated:'updated'}
      const forwardingShim=p=>{
        const f=t.isObjectMethod(p)?p:p?.value;
        if(key(p)!=='fire'||one(methods,'fire')||one(s,'fire')||one(d,'fire')
          ||!(t.isObjectMethod(f)&&f.kind==='method'||t.isFunctionExpression(f)&&!f.id)
          ||f.async||f.generator||f.body.directives?.length||f.body.body.length!==1
          ||!f.params.every(t.isIdentifier)||new Set(f.params.map(p=>p.name)).size!==f.params.length)return false;
        const stmt=f.body.body[0],call=t.isExpressionStatement(stmt)?stmt.expression:null;
        return t.isCallExpression(call)&&!call.optional&&t.isMemberExpression(call.callee)&&!call.callee.computed
          &&t.isThisExpression(call.callee.object)&&t.isIdentifier(call.callee.property,{name:'fire'})
          &&call.arguments.length===f.params.length&&call.arguments.every((a,i)=>t.isIdentifier(a,{name:f.params[i].name}));
      };
      const discarded=safe(wrapped)?wrapped.properties.filter(forwardingShim):[];
      const retained=safe(wrapped)?wrapped.properties.filter(p=>!discarded.includes(p)):[];
      const wrappersOwned=(safe(methods)||!methods&&!retained.length)&&t.isObjectProperty(wrapper)&&safe(wrapped)&&wrapped.properties.length
        &&!one(s,'mixins')&&!one(s,'extends')&&!one(d,'mixins')&&!one(d,'extends')
        &&retained.every(p=>{
          const name=key(p),business=one(methods,name),original=blocked.has(name)
            ?!business&&lifecycle[name]&&one(s,lifecycle[name]):business,fn=t.isObjectMethod(p)?p:p.value
          return typeof name==='string'&&(!blocked.has(name)||lifecycle[name])&&!one(d,name)
            &&t.isObjectMethod(original)&&original.kind==='method'
            &&(t.isObjectMethod(p)&&p.kind==='method'||t.isObjectProperty(p)&&t.isFunctionExpression(fn)&&!fn.id)
            &&fn.params.length===original.params.length&&fn.async===original.async&&fn.generator===original.generator
        })
      if(wrappersOwned){
        let start=wrapper.start,end=wrapper.end;
        const content=retained.map(p=>{
          const f=p.value;
          if(!t.isObjectProperty(p)||!t.isFunctionExpression(f))return b.content.slice(p.start,p.end);
          return generate(t.objectMethod('method',t.cloneNode(p.key),f.params.map(n=>t.cloneNode(n,true)),
            t.cloneNode(f.body,true),false,f.generator,f.async)).code;
        }).join(',\n');
        if(!retained.length){
          const at=d.properties.indexOf(wrapper),next=d.properties[at+1],previous=d.properties[at-1];
          if(next&&/^\s*,\s*$/.test(b.content.slice(wrapper.end,next.start)))end=next.start;
          else if(previous&&/^\s*,\s*$/.test(b.content.slice(previous.end,wrapper.start)))start=previous.end;
          else if(d.properties.length!==1)continue;
        }
        edits.push({start:b.loc.start.offset+start,end:b.loc.start.offset+end,
          replacement:content,rule:discarded.length?'source_owned_methods_without_recursive_native_shim_v20':'source_owned_vue_methods_wrapper_v17'});
      }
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

// A source business initData may be a closed sequence of existing method calls.
// Restore only that wrapper and its fully source-matched mounted references;
// never rename or replace San's state factory or a child's initData.
export function sourceReservedStartupEdits(source,code,require){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,sourceParent}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return []
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),s=sourceParent(sa),raw=parentOf(ta)
    const fn=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator&&!n.params.length&&!n.body.directives?.length
    // Duplicate definitions are not accepted as equivalent options. Separate
    // only an inert, literal state factory from a source-owned business wrapper;
    // the latter is renamed in the actual output after whole-body proof below.
    const duplicates=raw?.properties?.filter(p=>key(p)==='initData')??[]
    const factories=duplicates.filter(p=>fn(p)&&p.body.body.length===1
      &&t.isReturnStatement(p.body.body[0])&&safe(p.body.body[0].argument))
    const collision=duplicates.length===2&&factories.length===1&&duplicates.every(fn)
      ?duplicates.find(p=>p!==factories[0]):null
    const d=collision?{...raw,properties:raw.properties.filter(p=>p!==collision)}:raw
    if(!safe(s)||!safe(d)||['mixins','extends'].some(k=>one(s,k)||one(d,k)))return []
    let sp,tp;traverse(sa,{Program(p){sp=p.scope;p.stop()}});traverse(ta,{Program(p){tp=p.scope;p.stop()}})
    const bind=tp.getBinding('san'),call=bind?.path.node.init
    if(sp.getBinding('module')||tp.getBinding('module')||tp.getBinding('require')||bind?.kind!=='const'||!bind.constant
      ||!t.isCallExpression(call)||!t.isIdentifier(call.callee,{name:'require'})||call.arguments.length!==1
      ||!t.isStringLiteral(call.arguments[0],{value:'san'}))return []
    const methods=one(s,'methods')?.value,original=one(methods,'initData'),factory=one(d,'initData'),mounted=one(s,'mounted'),attached=one(d,'attached')
    if(!safe(methods)||![original,factory,mounted,attached].every(fn)||factory.body.body.length!==1
      ||!t.isReturnStatement(factory.body.body[0])||!safe(factory.body.body[0].argument))return []
    const literal=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
      ||t.isUnaryExpression(n)&&['+','-'].includes(n.operator)&&t.isNumericLiteral(n.argument)
      ||t.isArrayExpression(n)&&n.elements.every(v=>v&&literal(v))
      ||safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&literal(p.value))
    if(!literal(factory.body.body[0].argument))return []
    const alias='initDataImpl',data=one(s,'data'),initial=fn(data)&&data.body.body.length===1&&data.body.body[0].argument
    const fields=new Set(safe(initial)?initial.properties.map(key):[])
    for(const k of ['props','computed'])for(const p of one(s,k)?.value?.properties??[])fields.add(key(p))
    for(const p of one(s,'props')?.value?.elements??[])if(t.isStringLiteral(p))fields.add(p.value)
    if(fields.has('initData')||fields.has(alias)||one(methods,alias)||one(d,alias)
      ||one(factory.body.body[0].argument,alias)||one(one(d,'dataTypes')?.value,alias)||one(one(d,'computed')?.value,alias))return []
    const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||t.isIdentifier(n.property,{name}))
    const callable=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator
    const runtimeNames=new Set(['data','watch','fire','ref','attach','detach','dispose','initData','inited','attached','disposed','template','components','computed','constructor','prototype','__proto__'])
    const names=new Set(methods.properties.filter(p=>callable(p)&&callable(one(d,key(p)))
      &&p.params.length===one(d,key(p)).params.length&&!runtimeNames.has(key(p))).map(key))
    if(!original.body.body.length||!original.body.body.every(p=>t.isExpressionStatement(p)&&t.isCallExpression(p.expression)
      &&!p.expression.optional&&!p.expression.arguments.length&&own(p.expression.callee)
      &&p.expression.callee.property.name!=='initData'&&names.has(p.expression.callee.property.name)
      &&fn(one(methods,p.expression.callee.property.name))&&fn(one(d,p.expression.callee.property.name))))return []
    function lower(n,parent=null){
      if(!n||typeof n!=='object')return n
      if(Array.isArray(n))return n.map(v=>lower(v,parent))
      if(t.isFunction(n))throw Error('unknown_nested_receiver')
      if(own(n)){
        const name=n.property.name
        if(t.isCallExpression(parent)&&parent.callee===n){
          if(name==='initData'&&!parent.arguments.length)return parser.parseExpression('this.'+alias)
          if(!names.has(name))throw Error('unknown_method')
          return t.cloneNode(n,true)
        }
        if(!fields.has(name)||t.isAssignmentExpression(parent)||t.isUpdateExpression(parent))throw Error('unknown_state')
        return t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(name)])
      }
      if(t.isThisExpression(n)||t.isAssignmentExpression(n)||t.isUpdateExpression(n))throw Error('unsupported_effect')
      const out={...n};for(const [k,v] of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=lower(v,n)
      return out
    }
    const clean=n=>Array.isArray(n)?n.map(clean):n&&typeof n==='object'
      ?Object.fromEntries(Object.entries(n).filter(([k])=>!['loc','start','end','extra','leadingComments','trailingComments','innerComments'].includes(k)).map(([k,v])=>[k,clean(v)])):n
    const compact=n=>generate(clean(n),{compact:true,comments:false}).code
    const expected=lower(mounted.body),edits=[],base=y.loc.start.offset
    if(collision&&compact(lower(original.body))!==compact(collision.body))return []
    let bad=false,sourceCalls=0
    traverse(ta,{AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n,{name:'san'}))bad=true},
      UpdateExpression(p){let n=p.node.argument;while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n,{name:'san'}))bad=true}})
    traverse(sa,{ReferencedIdentifier(p){if(p.node.start<mounted.start||p.node.end>mounted.end)return
      const binding=p.scope.getBinding(p.node.name)
      if(!binding||binding.path.node.start<mounted.start||binding.path.node.end>mounted.end)bad=true
    }})
    traverse(sa,{MemberExpression(p){if(!t.isThisExpression(p.node.object))return
      if(p.node.computed){bad=true;return}if(p.node.property.name!=='initData')return
      const c=p.parentPath
      if(p.node.start<mounted.start||p.node.end>mounted.end||!c.isCallExpression()||c.node.callee!==p.node
        ||c.node.arguments.length||!c.parentPath.isExpressionStatement())bad=true
      else sourceCalls++
    }})
    if(bad||!sourceCalls||/\binitData\b/.test(a.descriptor.template?.content??''))return []
    const attachedCopy=t.cloneNode(attached.body,true);let targetCalls=0
    const targetWalk=(n,parent=null)=>{if(!n||typeof n!=='object')return
      if(Array.isArray(n)){n.forEach(v=>targetWalk(v,parent));return}
      if(own(n,'initData')){
        if(!t.isCallExpression(parent)||parent.callee!==n||parent.arguments.length)bad=true
        n.property.name=alias;targetCalls++
      }
      for(const [k,v] of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))targetWalk(v,n)
    };targetWalk(attachedCopy)
    // With a physical factory/business collision, first restore the distinct
    // namespaces. Do not overwrite a differing target hook or invent its lost
    // startup calls: lifecycle validation/repair must still diagnose that body.
    // The no-collision wrapper reconstruction keeps its stronger hook proof.
    if(bad||targetCalls>sourceCalls||!collision&&(targetCalls!==sourceCalls||compact(expected)!==compact(attachedCopy)))return []
    traverse(ta,{MemberExpression(p){if(!own(p.node,'initData')||p.node.start<d.start||p.node.end>d.end)return
      if(p.node.start<attached.start||p.node.end>attached.end){bad=true;return}
      edits.push({start:base+p.node.property.start,end:base+p.node.property.end,replacement:alias,rule:'source_owned_reserved_startup_wrapper_v17'})
    }})
    if(bad||edits.length!==(collision?targetCalls:sourceCalls))return []
    if(collision)edits.push({start:base+collision.key.start,end:base+collision.key.end,replacement:alias,
      rule:'source_owned_reserved_startup_wrapper_v17'})
    else{
      const wrapper=t.cloneNode(original,true);wrapper.key=t.identifier(alias)
      edits.push({start:base+d.start+1,end:base+d.start+1,replacement:generate(wrapper,{comments:false}).code+',',rule:'source_owned_reserved_startup_wrapper_v17'})
    }
    return edits
  }catch{return []}
}


