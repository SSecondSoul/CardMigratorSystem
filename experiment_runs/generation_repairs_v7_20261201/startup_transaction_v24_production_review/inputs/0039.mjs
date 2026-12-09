// Parser-only restoration of missing literal state on registered children.
// This is not component generation: keep templates, hooks and existing fields.
export function inlineInitialStateEdits(source, code, require) {
  const edits=[],t=require('@babel/types'),parser=require('@babel/parser'),generate=require('@babel/generator').default,
    traverse=require('@babel/traverse').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,sourceParent,registered}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {key,parentOf}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const reserved=new Set(['__proto__','prototype','constructor','data','watch','fire','initData','inited',
    'computed','components','template','attach','detach','dispose','el','owner','parentComponent'])
  const ordinary=s=>typeof s==='string'&&/^[A-Za-z_][\w]*$/.test(s)&&!reserved.has(s)
  const literal=n=>t.isNullLiteral(n)||t.isStringLiteral(n)||t.isBooleanLiteral(n)
    ||t.isNumericLiteral(n)&&Number.isFinite(n.value)
    ||t.isUnaryExpression(n,{operator:'!'})&&(t.isNumericLiteral(n.argument)&&Number.isFinite(n.argument.value)
      ||t.isBooleanLiteral(n.argument)||t.isStringLiteral(n.argument)||t.isNullLiteral(n.argument))
    ||t.isUnaryExpression(n,{operator:'-'})&&t.isNumericLiteral(n.argument)&&Number.isFinite(n.argument.value)
    ||t.isArrayExpression(n)&&n.elements.every(e=>e&&literal(e))
    ||safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&ordinary(key(p))&&literal(p.value))
  const names=(o,k)=>{
    const p=one(o,k)?.value
    if(!p)return []
    if(safe(p))return p.properties.map(key)
    if(t.isArrayExpression(p)&&p.elements.every(e=>t.isStringLiteral(e))
      &&new Set(p.elements.map(e=>e.value)).size===p.elements.length)return p.elements.map(e=>e.value)
    return null
  }
  const factory=(o,k)=>{
    const n=one(o,k)
    if(!t.isObjectMethod(n)||n.kind!=='method'||n.async||n.generator||n.params.length
      ||n.body.body.length!==1||!t.isReturnStatement(n.body.body[0])||!safe(n.body.body[0].argument))return null
    return {method:n,object:n.body.body[0].argument}
  }
  const spreadProp=(n,props)=>t.isObjectExpression(n)&&n.properties.length===1&&t.isSpreadElement(n.properties[0])
    &&t.isMemberExpression(n.properties[0].argument)&&!n.properties[0].argument.computed
    &&t.isThisExpression(n.properties[0].argument.object)&&props.includes(n.properties[0].argument.property.name)
      ?n.properties[0].argument.property.name:null
  const propRead=(n,name)=>t.isCallExpression(n)&&n.arguments.length===1&&t.isStringLiteral(n.arguments[0],{value:name})
    &&t.isMemberExpression(n.callee)&&!n.callee.computed&&t.isIdentifier(n.callee.property,{name:'get'})
    &&t.isMemberExpression(n.callee.object)&&!n.callee.object.computed&&t.isThisExpression(n.callee.object.object)
    &&t.isIdentifier(n.callee.object.property,{name:'data'})
  // A recursively inert plain-object default is still only a placeholder for
  // Source data(){ return {draft:{...this.prop}} }.  Keep all eager-hook,
  // watcher, computed and namespace guards below: never discard an effectful
  // initializer or turn the Source's one-time shallow copy into a live watch.
  const copyPlaceholder=(n,name)=>safe(n)&&literal(n)||t.isNullLiteral(n)||t.isObjectExpression(n)&&!n.properties.length||propRead(n,name)
    ||t.isObjectExpression(n)&&n.properties.length===1&&t.isSpreadElement(n.properties[0])&&propRead(n.properties[0].argument,name)
  try {
    const a=parse(source).descriptor,b=parse(code).descriptor
    if(!a.script||!b.script||a.scriptSetup||b.scriptSetup)return edits
    const sa=parser.parse(a.script.content,{sourceType:'unambiguous'}),ta=parser.parse(b.script.content,{sourceType:'unambiguous'}),
      sr=sourceParent(sa),tr=parentOf(ta),offset=b.script.loc.start.offset
    if(!safe(sr)||!safe(tr))return edits
    // The target namespace must really be the unshadowed San module.
    let scope,sourceScope;traverse(ta,{Program(p){scope=p.scope;p.stop()}})
    traverse(sa,{Program(p){sourceScope=p.scope;p.stop()}})
    if(scope.getBinding('module')||sourceScope.getBinding('module'))return edits
    const binding=scope.getBinding('san'),init=binding?.path?.node?.init
    if(binding?.kind!=='const'||!binding.constant||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})
      ||scope.getBinding('require')||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'}))return edits
    const queue=[[sr,tr]],seen=new Set()
    while(queue.length){
      const [src,dst]=queue.shift(),registry=one(src,'components')?.value
      if(!safe(registry))continue
      const tag=s=>s.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
      for(const k of new Set(registry.properties.map(p=>tag(key(p))))){
        const left=registered(sa,src,k,false),right=registered(ta,dst,k,true)
        if(!left||!right||seen.has(right.object))continue
        seen.add(right.object);queue.push([left.object,right.object])
        const s=left.object,d=right.object
        if(!one(s,'template')||!one(d,'template')||['mixins','extends','setup','beforeCreate','created'].some(k=>one(s,k))
          ||['mixins','extends','construct','beforeInit'].some(k=>one(d,k)))continue
        const data=factory(s,'data'),existing=one(d,'initData'),actual=existing&&factory(d,'initData'),
          props=names(s,'props'),types=names(d,'dataTypes'),methods=names(s,'methods'),computed=names(s,'computed')
        if(!data||existing&&!actual||[props,types,methods,computed].some(n=>n===null)
          ||!data.object.properties.every(p=>t.isObjectProperty(p)&&ordinary(key(p))
            &&(literal(p.value)||spreadProp(p.value,props))))continue
        // Every source state field must have an unambiguous business namespace.
        if(data.object.properties.some(p=>[...props,...types,...methods,...computed].includes(key(p))||one(d,key(p))))continue
        const derived=data.object.properties.filter(p=>spreadProp(p.value,props))
        if(derived.length){
          // San evaluates computed before inited. Do not substitute a shape for
          // a source value used by unknown eager getters or earlier hooks.
          const hook=one(d,'inited')
          if(one(s,'computed')||one(d,'computed')||one(s,'watch')||one(d,'watch')
            ||hook&&(!t.isObjectMethod(hook)||hook.params.length||hook.async||hook.generator||hook.body.body.length))continue
          if(actual&&!actual.object.properties.every(p=>t.isObjectProperty(p)&&ordinary(key(p))
            &&(derived.some(q=>key(q)===key(p))?copyPlaceholder(p.value,spreadProp(one(data.object,key(p)).value,props)):literal(p.value))))continue
          const restored=actual?t.cloneNode(actual.object,true):t.objectExpression([])
          for(const p of data.object.properties){
            const found=one(restored,key(p))
            if(derived.includes(p)){
              if(found)found.value=t.objectExpression([])
              else restored.properties.push(t.objectProperty(t.cloneNode(p.key),t.objectExpression([])))
            }else if(!found)restored.properties.push(t.cloneNode(p,true))
          }
          const body=derived.map(p=>t.expressionStatement(t.callExpression(
            parser.parseExpression('this.data.set'),[t.stringLiteral(key(p)),t.objectExpression([
              t.spreadElement(t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(spreadProp(p.value,props))]))])]))),
            inited=t.objectMethod('method',t.identifier('inited'),[],t.blockStatement(body))
          if(actual)edits.push({start:offset+actual.object.start,end:offset+actual.object.end,
            replacement:generate(restored).code,rule:'source_registered_child_shallow_prop_initialization_v1'})
          else{
            const initData=t.objectMethod('method',t.identifier('initData'),[],t.blockStatement([t.returnStatement(restored)]))
            edits.push({start:offset+d.start+1,end:offset+d.start+1,replacement:generate(initData).code+',',
              rule:'source_registered_child_shallow_prop_initialization_v1'})
          }
          edits.push(hook?{start:offset+hook.start,end:offset+hook.end,replacement:generate(inited).code,
              rule:'source_registered_child_shallow_prop_initialization_v1'}:
            {start:offset+d.properties.at(-1).end,end:offset+d.properties.at(-1).end,replacement:','+generate(inited).code,
              rule:'source_registered_child_shallow_prop_initialization_v1'})
          continue
        }
        // Declared props are data-store keys, not public-instance overrides.
        // Preserve their inert literal bootstrap while restoring missing state.
        const storeLiteral=p=>t.isObjectProperty(p)&&!p.computed&&typeof key(p)==='string'
          &&/^[A-Za-z_][\w]*$/.test(key(p))&&!['__proto__','prototype','constructor'].includes(key(p))
          &&(ordinary(key(p))||props.includes(key(p))&&types.includes(key(p)))&&literal(p.value)
        if(actual&&!actual.object.properties.every(storeLiteral))continue
        const missing=data.object.properties.filter(p=>!actual||!one(actual.object,key(p)))
        if(!missing.length)continue
        let start,end,replacement
        if(actual){
          const restored=t.cloneNode(actual.object,true)
          restored.properties.push(...missing.map(p=>t.cloneNode(p,true)))
          start=offset+actual.object.start;end=offset+actual.object.end;replacement=generate(restored).code
        }else{
          const method=t.objectMethod('method',t.identifier('initData'),[],t.blockStatement([
            t.returnStatement(t.objectExpression(missing.map(p=>t.cloneNode(p,true))))]))
          start=end=offset+d.start+1;replacement=generate(method).code+(d.properties.length?',':'')
        }
        edits.push({start,end,replacement,rule:'source_registered_child_literal_initial_state_v1'})
      }
    }
  }catch{return []}
  return edits
}
