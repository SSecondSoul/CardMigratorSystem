// Local native-property proofs. Callers establish source/target owner, path and
// all ancestor loop/conditional scopes. Never evaluate uploaded JavaScript.
const key=p=>!p.computed&&(p.key?.name??p.key?.value)
const one=(o,k)=>{const ps=o?.properties?.filter(p=>key(p)===k)??[];return ps.length===1?ps[0]:null}
const raw=(n,k)=>n.props.filter(p=>p.type===6&&p.name===k)
const bound=(n,k)=>n.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content===k)
const denied=new Set(['__proto__','prototype','constructor'])

// Candidate-only ordinary JSON-data reflection. Custom coercion, native
// rebinding, imported helpers and accessor/proxy graphs remain outside scope.
export function nativeGraphContext(source,target,require){
  const babel=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    parse=require('@vue/compiler-sfc').parse;
  const native=new Set(['Object','Array','Math','Number','String','Boolean','JSON','Date','Promise','Symbol','Reflect']);
  try{for(const [side,code]of [['source',source],['target',target]]){
    const part=parse(code);if(part.errors.length||!part.descriptor.script||part.descriptor.scriptSetup)return {eligible:false};
    const ast=babel.parse(part.descriptor.script.content,{sourceType:'unambiguous'});let bad=false;
    if(side==='source'&&ast.program.body.length!==1)return {eligible:false};
    traverse(ast,{Program(p){if([...native].some(name=>p.scope.getBinding(name)))bad=true;},
      AssignmentExpression(p){mutated(p.node.left)},UpdateExpression(p){mutated(p.node.argument)},
      UnaryExpression(p){if(p.node.operator==='delete')mutated(p.node.argument)},
      ImportDeclaration(){bad=true;},NewExpression(p){if(!t.isIdentifier(p.node.callee)||!['Date','Array','Object'].includes(p.node.callee.name))bad=true;}});
    function mutated(n){while(t.isMemberExpression(n))n=n.object;
      if(t.isIdentifier(n)&&(native.has(n.name)||['window','globalThis','self','global'].includes(n.name)))bad=true;}
    if(bad)return {eligible:false};
  }}catch{return {eligible:false};}
  return {eligible:true,scope:'source_internal_ordinary_JSON_data_not_arbitrary_getters_proxies_or_external_public_calls'};
}
function ordinaryNativeGraph(owner,require){
  const t=require('@babel/types'),traverse=require('@babel/traverse').default;
  if(!owner)return false;
  const copy=t.cloneNode(owner,true);copy.properties=copy.properties.filter(p=>key(p)!=='dataTypes');
  let bad=false;
  const blocked=new Set(['__proto__','prototype','constructor','toString','valueOf','toPrimitive',
    'defineProperty','defineProperties','setPrototypeOf','getOwnPropertyDescriptor','__defineGetter__','__defineSetter__','create']);
  const globals=new Set(['Object','Array','Math','Number','String','Boolean','JSON','Date','Promise','undefined','NaN','Infinity',
    'setInterval','clearInterval','setTimeout','clearTimeout','console']);
  traverse(t.file(t.program([t.expressionStatement(copy)])),{
    ObjectMethod(p){if(p.node.kind!=='method'||p.node.computed||blocked.has(key(p.node)))bad=true;},
    ObjectProperty(p){if(blocked.has(key(p.node))||p.node.computed&&t.isFunction(p.node.value))bad=true;},
    MemberExpression(p){const n=p.node,name=n.computed?n.property.value:n.property.name;
      if(blocked.has(name)||['call','apply','bind'].includes(name))bad=true;},
    ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)&&!globals.has(p.node.name))bad=true;},
    NewExpression(p){if(!t.isIdentifier(p.node.callee)||!['Date','Array','Object'].includes(p.node.callee.name))bad=true;},
    CallExpression(p){if(t.isIdentifier(p.node.callee)&&['eval','Function'].includes(p.node.callee.name))bad=true;}
  });
  return !bad;
}
function ordinaryNativePath(n,names,require,pure){
  if(pure(n,names))return true;
  const t=require('@babel/types');
  if(!t.isMemberExpression(n)||n.optional)return false;
  return ordinaryNativePath(n.object,names,require,pure)&&(n.computed
    ?!denied.has(String(n.property.value))&&ordinaryNativePath(n.property,names,require,pure)
    :t.isIdentifier(n.property)&&!denied.has(n.property.name));
}
function normalizedStringHelper(call,source,target,names,require,finite,pure,read){
  const t=require('@babel/types'),generate=require('@babel/generator').default;
  if(!t.isCallExpression(call)||call.optional||!t.isIdentifier(call.callee)||names.has(call.callee.name)
    ||!call.arguments.every(a=>read(a)))return false;
  // Identifier-only operands already have the older full finite-branch
  // serializer. Do not add a second alias alongside its attribute replacement.
  if(call.arguments.every(a=>t.isIdentifier(a)))return false;
  const name=call.callee.name,a=one(one(source,'methods')?.value,name),b=one(target,name);
  const fn=p=>t.isObjectMethod(p)&&p.kind==='method'&&!p.async&&!p.generator&&!p.body.directives?.length
    &&p.params.length===call.arguments.length&&p.params.every(v=>t.isIdentifier(v))
    &&new Set(p.params.map(v=>v.name)).size===p.params.length&&p.body.body.length===1&&t.isReturnStatement(p.body.body[0]);
  if(!fn(a)||!fn(b))return false;
  const locals=new Set(a.params.map(p=>p.name)),tree=finite(a.body.body[0].argument,locals);
  const normalized=n=>n.text!==undefined?n.text===n.text.trim():normalized(n.yes)&&normalized(n.no);
  if(!tree||!normalized(tree)||!pure(a.body.body[0].argument,locals)
    ||!pure(b.body.body[0].argument,new Set(b.params.map(p=>p.name))))return false;
  function rename(n,map){if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(v=>rename(v,map));
    if(t.isIdentifier(n)&&map.has(n.name))return t.identifier(map.get(n.name));
    if(t.isMemberExpression(n)&&!n.computed)return {...n,object:rename(n.object,map)};
    const out={...n};delete out.extra;for(const [k,v]of Object.entries(out))if(v&&typeof v==='object'&&!['loc','extra'].includes(k))out[k]=rename(v,map);return out;}
  const print=n=>generate(n,{compact:true,comments:false}).code;
  if(print(rename(a.body.body[0].argument,new Map()))!==print(rename(b.body.body[0].argument,new Map(b.params.map((p,i)=>[p.name,a.params[i].name])))))return false;
  let changed=false;
  function scan(n){if(!n||typeof n!=='object')return;
    const left=t.isAssignmentExpression(n)?n.left:t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})?n.argument:null;
    if(t.isMemberExpression(left)&&t.isThisExpression(left.object)&&(!left.computed&&left.property.name===name||left.computed&&t.isStringLiteral(left.property,{value:name})))changed=true;
    for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra'].includes(k)){if(Array.isArray(v))v.forEach(scan);else scan(v);}}
  scan(source);scan(target);
  const factory=one(target,'initData');
  if(factory?.body?.body.some(s=>t.isReturnStatement(s)&&t.isObjectExpression(s.argument)&&s.argument.properties.some(p=>key(p)===name)))changed=true;
  return !changed;
}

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

// Inline only a source-owned finite string helper with a completely equal,
// parameter-only target body. Identifier operands cannot lose evaluation
// effects when substituted. The original public methods are left untouched.
function finiteMethodValues(expression,sourceOwner,targetOwner,names,require,finite,pure){
  const t=require('@babel/types'),generate=require('@babel/generator').default
  const clean=n=>Array.isArray(n)?n.map(clean):n&&typeof n==='object'?Object.fromEntries(Object.entries(n)
    .filter(([k])=>!['start','end','loc','extra','leadingComments','trailingComments','innerComments'].includes(k))
    .map(([k,v])=>[k,clean(v)])):n
  const print=n=>generate(clean(n),{compact:true,comments:false}).code
  const method=(o,name)=>{const p=one(o,name);return t.isObjectMethod(p)&&p.kind==='method'&&!p.async&&!p.generator
    &&p.params.every(v=>t.isIdentifier(v))&&new Set(p.params.map(v=>v.name)).size===p.params.length
    &&!p.body.directives?.length&&p.body.body.length===1&&t.isReturnStatement(p.body.body[0])?p:null}
  const sourceMethods=one(sourceOwner,'methods')?.value
  const changed=name=>{
    let bad=false
    function visit(n){if(!n||typeof n!=='object')return
      const lhs=t.isAssignmentExpression(n)?n.left:t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})?n.argument:null
      if(t.isMemberExpression(lhs)&&t.isThisExpression(lhs.object)&&(!lhs.computed&&lhs.property.name===name
        ||lhs.computed&&t.isStringLiteral(lhs.property,{value:name})))bad=true
      for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k)){
        if(Array.isArray(v))v.forEach(visit);else visit(v)}
    }
    visit(sourceOwner);visit(targetOwner);return bad
  }
  function substitute(n,values){
    if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(v=>substitute(v,values))
    if(t.isIdentifier(n)&&values.has(n.name))return t.cloneNode(values.get(n.name),true)
    if(t.isMemberExpression(n)&&!n.computed)return {...n,object:substitute(n.object,values)}
    const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=substitute(v,values)
    return out
  }
  function expand(n){
    if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(expand)
    if(t.isCallExpression(n)&&!n.optional&&t.isIdentifier(n.callee)&&n.arguments.every(v=>t.isIdentifier(v)&&names.has(v.name))){
      const name=n.callee.name,a=method(sourceMethods,name),b=method(targetOwner,name)
      if(a&&b&&a.params.length===n.arguments.length&&a.params.length===b.params.length&&!changed(name)){
        const left=a.body.body[0].argument,right=b.body.body[0].argument,local=new Set(a.params.map(v=>v.name)),other=new Set(b.params.map(v=>v.name))
        const mapped=substitute(right,new Map(b.params.map((p,i)=>[p.name,a.params[i]])))
        if(finite(left,local)&&pure(left,local)&&pure(right,other)&&print(left)===print(mapped))
          return substitute(left,new Map(a.params.map((p,i)=>[p.name,n.arguments[i]])))
      }
    }
    const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=expand(v)
    return out
  }
  return expand(expression)
}

// Source computed reads are cached component fields, not arbitrary template
// calls. Add a field only when both one-return bodies are readonly and exactly
// equal after this.field / this.data.get('field') lowering. Native array queries
// require a source array declaration, not an arbitrary object method name.
function computedClassNames(owner,targetOwner,names,require,pure){
  const allowed=new Set(names),state=roots(owner,[]),t=require('@babel/types'),generate=require('@babel/generator').default
  if(!state)return allowed
  // An abstract namespace that occurs in neither program keeps this.field
  // distinct from globals and from callback parameters named "field".
  const used=new Set()
  function identifiers(n){
    if(!n||typeof n!=='object')return
    if(t.isIdentifier(n))used.add(n.name)
    for(const [k,v] of Object.entries(n))if(!['loc','extra'].includes(k)){
      if(Array.isArray(v))v.forEach(identifiers);else if(v&&typeof v==='object')identifiers(v)
    }
  }
  identifiers(owner);identifiers(targetOwner)
  let namespace='__nativeProofState'
  while(used.has(namespace)){namespace+='_'}
  const field=name=>state.has(name)&&/^[A-Za-z_$][\w$]*$/.test(name)&&!denied.has(name)
  const reference=name=>t.memberExpression(t.identifier(namespace),t.stringLiteral(name),true)
  const arrays=new Set(),data=one(owner,'data'),fn=data?.type==='ObjectMethod'?data:data?.value
  for(const s of fn?.body?.body??[])if(t.isReturnStatement(s)&&t.isObjectExpression(s.argument))
    for(const p of s.argument.properties)if(t.isObjectProperty(p)&&key(p)&&t.isArrayExpression(p.value))arrays.add(key(p))
  const queries=new Set(['includes','indexOf','lastIndexOf','slice','join','find','filter','map','some','every'])
  const isArray=n=>t.isMemberExpression(n)&&n.computed&&t.isIdentifier(n.object,{name:namespace})&&t.isStringLiteral(n.property)&&arrays.has(n.property.value)
    ||t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed
    &&['filter','map','slice'].includes(n.callee.property.name)&&isArray(n.callee.object)
  function lower(n,target){
    if(!n||typeof n!=='object')return n
    if(Array.isArray(n))return n.map(x=>lower(x,target))
    if(t.isMemberExpression(n)&&t.isThisExpression(n.object)){
      const name=n.computed?t.isStringLiteral(n.property)&&n.property.value:n.property.name
      if(!target&&field(name))return reference(name)
      throw Error('unproven_computed_this_namespace')
    }
    if(target&&t.isCallExpression(n)&&!n.optional&&n.arguments.length===1&&t.isStringLiteral(n.arguments[0])
        &&t.isMemberExpression(n.callee)&&!n.callee.computed&&n.callee.property.name==='get'
        &&t.isMemberExpression(n.callee.object)&&!n.callee.object.computed&&n.callee.object.property.name==='data'
        &&t.isThisExpression(n.callee.object.object)&&field(n.arguments[0].value))return reference(n.arguments[0].value)
    if(t.isThisExpression(n))throw Error('unproven_computed_this_escape')
    const result={...n};delete result.extra
    for(const [k,v] of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra'].includes(k))result[k]=lower(v,target)
    return result
  }
  function readonly(n,local=new Set([namespace])){
    if(pure(n,local))return true
    if(t.isMemberExpression(n)&&!n.optional&&!n.computed&&!denied.has(n.property.name))return readonly(n.object,local)
    if(t.isUnaryExpression(n)&&['!','+','-'].includes(n.operator))return readonly(n.argument,local)
    if(t.isBinaryExpression(n)&&['+','-','*','/','%','==','!=','===','!==','<','>','<=','>='].includes(n.operator)
        ||t.isLogicalExpression(n)&&['&&','||'].includes(n.operator))return readonly(n.left,local)&&readonly(n.right,local)
    if(t.isConditionalExpression(n))return readonly(n.test,local)&&readonly(n.consequent,local)&&readonly(n.alternate,local)
    if(!t.isCallExpression(n)||n.optional||!t.isMemberExpression(n.callee)||n.callee.computed||n.callee.optional
        ||!queries.has(n.callee.property.name)||!isArray(n.callee.object)||!readonly(n.callee.object,local))return false
    const method=n.callee.property.name
    if(['find','filter','map','some','every'].includes(method)){
      const callback=n.arguments[0]
      return n.arguments.length===1&&t.isArrowFunctionExpression(callback)&&!callback.async&&callback.params.length>0&&callback.params.length<=2
        &&callback.params.every(p=>t.isIdentifier(p))&&new Set(callback.params.map(p=>p.name)).size===callback.params.length
        &&!t.isBlockStatement(callback.body)&&readonly(callback.body,new Set([...local,...callback.params.map(p=>p.name)]))
    }
    return n.arguments.length<=(method==='join'?1:2)&&n.arguments.every(a=>readonly(a,local))
  }
  const print=n=>generate(n,{compact:true,comments:false,jsescOption:{quotes:'single',minimal:true}}).code
  function body(method,target){
    if(!t.isObjectMethod(method)||method.async||method.generator||method.params.length||method.body.body.length!==1
        ||!t.isReturnStatement(method.body.body[0]))return null
    const lowered=lower(method.body.body[0].argument,target)
    return readonly(lowered)?lowered:null
  }
  // Reject explicit native query replacement. Source methods may update data,
  // but cannot turn the declaration's array query into a business callback.
  let overridden=false
  function inspect(n){
    if(!n||typeof n!=='object')return
    if(t.isAssignmentExpression(n)&&t.isMemberExpression(n.left)){
      const name=n.left.computed?n.left.property.value:n.left.property.name
      if(queries.has(name)||['__proto__','prototype'].includes(name))overridden=true
    }
    for(const [k,v] of Object.entries(n))if(!['loc','extra'].includes(k)){
      if(Array.isArray(v))v.forEach(inspect);else if(v&&typeof v==='object')inspect(v)
    }
  }
  inspect(owner);inspect(targetOwner);if(overridden)return allowed
  const entries=one(owner,'computed')?.value?.properties??[],actual=one(targetOwner,'computed')?.value
  for(let pass=0;pass<entries.length;pass++){
    let changed=false
    for(const item of entries){const name=key(item);if(!name||state.has(name))continue
      try{const a=body(item,false),b=body(one(actual,name),true)
        if(a&&b&&print(a)===print(b)){state.add(name);allowed.add(name);if(isArray(a))arrays.add(name);changed=true}
      }catch{/* Unknown helpers, mutation, namespaces or different bodies stay unproven. */}
    }
    if(!changed)break
  }
  return allowed
}

export function nativePropertyEdits(src,node,owner,aliases,require,canonical,targetOwner,context={}){
  const edits=[],babel=require('@babel/parser'),t=require('@babel/types'),generate=require('@babel/generator').default
  const {finiteClass:finite,finiteLeaves:leaves,equivalentFiniteClass:equivalent,pureClassRead:pure}=require('./migration_pipeline/utils/class_binding_semantics.cjs')
  const names=roots(owner,aliases);if(!names)return edits
  const ordinary=context.eligible===true&&ordinaryNativeGraph(owner,require)&&ordinaryNativeGraph(targetOwner,require)
  const nativeRead=n=>pure(n,names)||(ordinary&&ordinaryNativePath(n,names,require,pure))
  const print=n=>generate(n,{compact:true,comments:false,jsescOption:{quotes:'single',minimal:true}}).code
  const add=(p,replacement,rule)=>edits.push({start:p.loc.start.offset,end:p.loc.end.offset,replacement,rule})
  const html=(name,expr,quote='"')=>{
    if(expr.includes(quote)||/[&<>]/.test(expr.replace(/(?:<=?|>=?)/g,'')))return null
    try{require('san').parseTemplate('<div '+name+'='+quote+'{{'+expr+'}}'+quote+'></div>')}catch{return null}
    return name+'='+quote+'{{'+expr+'}}'+quote
  }
  const dynamicType=bound(src,'type').length||src.props.some(p=>p.type===7&&p.name==='bind'&&!p.arg)
  // Checked expressions may repeat only side-effect-free reads or an owned
  // one-return predicate in BOTH components. Never duplicate arbitrary calls.
  function readonlyPredicate(n){
    if(pure(n,names))return true
    if(!t.isCallExpression(n)||n.optional||!t.isIdentifier(n.callee)||names.has(n.callee.name)||n.arguments.some(a=>!pure(a,names)))return false
    const name=n.callee.name,source=one(one(owner,'methods')?.value,name),target=one(targetOwner,name)
    const fn=p=>t.isObjectMethod(p)?p:t.isObjectProperty(p)&&t.isFunctionExpression(p.value)?p.value:null
    function proven(p){
      const f=fn(p)
      if(!f||f.async||f.generator||f.params.length!==n.arguments.length||f.params.some(p=>!t.isIdentifier(p))
          ||new Set(f.params.map(p=>p.name)).size!==f.params.length||f.body.body.length!==1||!t.isReturnStatement(f.body.body[0]))return false
      const local=new Set(f.params.map(p=>p.name))
      function read(v){
        if(pure(v,local))return true
        if(t.isCallExpression(v)&&!v.optional&&t.isMemberExpression(v.callee)&&!v.callee.computed&&!v.callee.optional
            &&['includes','indexOf','lastIndexOf'].includes(v.callee.property.name)&&pure(v.callee.object,local)
            &&v.arguments.length>0&&v.arguments.length<=2&&v.arguments.every(a=>pure(a,local)))return true
        if(t.isUnaryExpression(v)&&['!','+','-'].includes(v.operator))return read(v.argument)
        if((t.isBinaryExpression(v)&&['==','!=','===','!==','<','>','<=','>='].includes(v.operator))
            ||t.isLogicalExpression(v)&&['&&','||'].includes(v.operator))return read(v.left)&&read(v.right)
        if(t.isConditionalExpression(v))return read(v.test)&&read(v.consequent)&&read(v.alternate)
        return false
      }
      return read(f.body.body[0].argument)
    }
    return proven(source)&&proven(target)
  }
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
  // Vue :checked reflects the HTML attribute/default state and treats '' as
  // true. San checked alone only writes the live property, and its bare truth
  // conversion differs for ''. Coerce identically, then reflect defaultChecked.
  // Input value bindings activate San's array/radio model semantics: excluded.
  if(node.tag==='input'&&!dynamicType&&!src.props.some(p=>p.type===7&&p.name==='model')
      &&!src.props.some(p=>p.type===6&&p.name.toLowerCase()==='defaultchecked'||p.type===7&&p.name==='bind'&&p.arg?.content.toLowerCase()==='defaultchecked')
      &&!raw(src,'value').length&&!bound(src,'value').length&&!raw(node,'value').length
      &&!node.props.some(p=>p.type===6&&['defaultchecked','checked'].includes(p.name.toLowerCase())&&p.name!=='checked')){
    const source=bound(src,'checked'),actual=raw(node,'checked'),type=raw(src,'type'),targetType=raw(node,'type')
    if(source.length===1&&!source[0].modifiers.length&&actual.length===1&&type.length===1&&targetType.length===1
        &&['checkbox','radio'].includes(type[0].value?.content)&&type[0].value.content===targetType[0].value?.content)try{
      const m=/^\s*{{([\s\S]+)}}\s*$/.exec(actual[0].value?.content??''),ast=babel.parseExpression(source[0].exp.content)
      if(m&&readonlyPredicate(ast)){
        const boolean=t.logicalExpression('||',t.binaryExpression('===',t.cloneNode(ast,true),t.stringLiteral('')),
          t.unaryExpression('!',t.unaryExpression('!',t.cloneNode(ast,true))))
        const expr=print(boolean),input=canonical(m[1],true)
        if(input===canonical(source[0].exp.content)||input===canonical(expr)){
          const checked=html('checked',expr),alias=html('defaultChecked',expr)
          if(checked&&alias)add(actual[0],checked+' '+alias,'source_native_checked_attribute_reflection_v19')
        }
      }
    }catch{/* Missing ownership, mutation or a different operand stays strict. */}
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
        if(m&&canonical(expr)===canonical(m[1],true)&&nativeRead(ast)
            &&(t.isMemberExpression(ast)||node.tag==='select'||type[0]?.value?.content==='time')){
          const alias=html('VALUE',print(ast),actual[0].value.loc.source[0])
          if(alias)edits.push({start:actual[0].loc.end.offset,end:actual[0].loc.end.offset,replacement:' '+alias,
            rule:pure(ast,names)?'source_native_member_value_reflection_v19':'source_ordinary_keyed_value_reflection_v9',
            ...(!pure(ast,names)?{proof_scope:context.scope}:{})})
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
    const direct=/^\s*{{([\s\S]+)}}\s*$/.exec(actual[0].value.content)
    let helperAlias=false
    try{helperAlias=!fixed.length&&ordinary&&direct
      &&normalizedStringHelper(sourceAst,owner,targetOwner,names,require,finite,pure,nativeRead)
      &&canonical(source[0].exp.content)===canonical(direct[1],true)}catch{/* Not a single call interpolation. */}
    if(helperAlias){
      const expr=print(sourceAst),alias=html('className',expr)
      if(alias)edits.push({start:actual[0].loc.end.offset,end:actual[0].loc.end.offset,replacement:' '+alias,
        rule:'source_owned_finite_helper_class_presence_v9',proof_scope:context.scope})
    }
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
    const classNames=computedClassNames(owner,targetOwner,names,require,pure)
    const loweredTarget=babel.parseExpression(canonical(print(targetAst),true))
    const a=finite(finiteMethodValues(sourceAst,owner,targetOwner,classNames,require,finite,pure),classNames),
      b=finite(finiteMethodValues(loweredTarget,owner,targetOwner,classNames,require,finite,pure),classNames)
    const canonicalAst=n=>canonical(print(n))
    if(a&&b&&leaves(a)<=16&&equivalent(a,b,canonicalAst)
        &&(whitespaceChanged(b)||canEmpty(a)||print(targetAst)!==print(loweredTarget))){
      const expr=print(serialize(a,t)),classAttr=html('class',expr),alias=canEmpty(a)?html('className',expr):''
      if(classAttr&&alias!==null)add(actual[0],classAttr+(alias?' '+alias:''),'source_finite_class_serialization_v19')
    }
  }catch{/* Nonfinite values, wrong tokens/conditions and captures stay strict. */}
  return edits
}
