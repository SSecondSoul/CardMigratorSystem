// Preserve the exported parent's callable surface; never execute a source body.
const parser = require('@babel/parser');
const t = require('@babel/types');
const generate = require('@babel/generator').default;
const traverse = require('@babel/traverse').default;
const {parse} = require('@vue/compiler-dom');
const shallowWatch = require('./source_shallow_watch_semantics.cjs');
const key = n => !n.computed && (n.key?.name ?? (n.key?.value===undefined?undefined:String(n.key.value)));
const one = (o, n) => o?.properties?.find(p => key(p) === n);
const callable = p => (p?.type === 'ObjectMethod' && p.kind === 'method')
  || (p?.type === 'ObjectProperty' && ['FunctionExpression','ArrowFunctionExpression'].includes(p.value.type));
const functionOf = p => p.type === 'ObjectMethod' ? p : p.value;
function functionBindings(ast) {
  const result=new Map();traverse(ast,{Program(path){
    for(const [name,binding] of Object.entries(path.scope.bindings)){
      if(!binding.constant)continue;
      const n=binding.path.node,fn=n.type==='FunctionDeclaration'?n:
        n.type==='VariableDeclarator'&&['FunctionExpression','ArrowFunctionExpression'].includes(n.init?.type)?n.init:null;
      if(fn)result.set(name,fn);
    }path.stop();
  }});return result;
}
const resolvedFunction = (p, bindings) => callable(p)?functionOf(p):
  p?.type==='ObjectProperty'&&p.value.type==='Identifier'?bindings.get(p.value.name):null;
const plain = o => o?.type === 'ObjectExpression' && o.properties.every(p => key(p))
  && new Set(o.properties.map(key)).size === o.properties.length;
const reserved = new Set(['initData','inited','compiled','created','attached','updated','detached','disposed',
  'watch','fire','ref','slot','attach','detach','dispose','data','el','constructor','prototype','__proto__',
  'template','components','computed','dataTypes','filters','messages','tagName']);
const globals = new Set(['window','Notification','Math','JSON','String','Number','Boolean','Date','Object','Array','undefined','NaN','Infinity']);
const dangerous = new Set(['constructor','prototype','__proto__']);
const pureCalls = new Set(['Math.abs','Math.round','Math.floor','Math.ceil','Math.min','Math.max',
  'Math.pow','Math.sqrt','JSON.stringify','JSON.parse','String','Number','Boolean']);
const escape = s => s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');

function walk(node, visit, parent=null) {
  if (!node || typeof node !== 'object') return;
  if (Array.isArray(node)) {node.forEach(n=>walk(n,visit,parent));return;}
  visit(node,parent);
  for (const [k,v] of Object.entries(node)) if (!['loc','extra','comments','tokens'].includes(k)) walk(v,visit,node);
}
function references(parent, template, source, name) {
  let count=0, uncertain=false;
  walk(parent,(n,p)=>{
    if (['MemberExpression','OptionalMemberExpression'].includes(n.type) && n.object.type==='ThisExpression') {
      if (n.computed) uncertain=true;
      if ((!n.computed && n.property.name===name) || (n.computed && n.property.value===name)) count++;
    }
    if (n.type==='ThisExpression' && !(p && ['MemberExpression','OptionalMemberExpression'].includes(p.type) && p.object===n)) uncertain=true;
    if (n.type==='StringLiteral' && n.value===name && !(p && p.key===n && !p.computed)) uncertain=true;
  });
  try {
    const root=parse(template), pattern=new RegExp('(^|[^A-Za-z0-9_$])'+escape(name)+'(?![A-Za-z0-9_$])');
    const visit=n=>{
      if(n.type===1)for(const p of n.props){
        const text=source?(p.type===7&&p.exp?.content):
          (p.type===6&&p.value&&(p.name.startsWith('on-')||p.name.startsWith('s-')||/[{][{=]/.test(p.value.content))&&p.value.content);
        if(text&&pattern.test(text))count++;
      }
      if(n.type===5&&pattern.test(n.content.content))count++;
      for(const c of n.children||[])visit(c);
    };visit(root);
  } catch (_) {uncertain=true;}
  return {count,uncertain};
}
function fieldNames(parent, source) {
  const names=new Set(), factory=one(parent,source?'data':'initData');
  const fn=factory&&callable(factory)&&functionOf(factory);
  for(const s of fn?.body?.body||[])if(s.type==='ReturnStatement'&&plain(s.argument))
    for(const p of s.argument.properties)names.add(key(p));
  const schema=one(parent,source?'props':'dataTypes')?.value;
  if(plain(schema))for(const p of schema.properties)names.add(key(p));
  if(source&&schema?.type==='ArrayExpression')for(const p of schema.elements||[])if(p?.type==='StringLiteral')names.add(p.value);
  const computed=one(parent,'computed')?.value;
  if(plain(computed))for(const p of computed.properties)names.add(key(p));
  return names;
}
function programBindings(ast) {
  let names=new Set();traverse(ast,{Program(path){names=new Set(Object.keys(path.scope.bindings));path.stop();}});return names;
}
// A callable alone cannot prove this dynamic Vue instance write landed in San.
// Do not invent a path setter, finite-key restriction or compatibility layer.
function dynamicAssignment(fn) {
  if(!fn||fn.type==='ArrowFunctionExpression'||fn.async||fn.generator
      ||fn.params.length!==2||fn.params.some(p=>p.type!=='Identifier')
      ||fn.params[0].name===fn.params[1].name||fn.body?.type!=='BlockStatement'
      ||fn.body.directives?.length||fn.body.body.length!==1)return null;
  const statement=fn.body.body[0],assignment=statement.type==='ExpressionStatement'&&statement.expression;
  if(assignment?.type!=='AssignmentExpression'||assignment.operator!=='='
      ||assignment.left.type!=='MemberExpression'||!assignment.left.computed
      ||assignment.left.object.type!=='ThisExpression'
      ||assignment.left.property.type!=='Identifier'||assignment.left.property.name!==fn.params[0].name
      ||assignment.right.type!=='Identifier'||assignment.right.name!==fn.params[1].name)return null;
  return {key_parameter:fn.params[0].name,value_parameter:fn.params[1].name,
    source_shape:'exact_this_computed_key_assignment',arbitrary_key_semantics_proven:false,
    automatic_restore:false};
}
let nativePrivateNames;
function ownedTimerHandles(ctx,src,methods,setter){
  const result={sourceAssignments:new Set(),sourceCalls:new Set(),targetCalls:new Set(),proofs:[]};
  const method=(o,k)=>{const p=one(o,k);return t.isObjectMethod(p)&&p.kind==='method'&&!p.async&&!p.generator&&!p.params.length?p:null;};
  const mount=method(src.object,'mounted'),attach=method(ctx.parent,'attached'),dispose=method(ctx.parent,'disposed');
  const cleanups=['beforeDestroy','beforeUnmount'].map(k=>method(src.object,k)).filter(Boolean);
  if(!mount||!attach||!dispose||cleanups.length!==1)return result;
  const shallow=shallowWatch.inspect(ctx.input.vue,ctx.input.code,ctx.ast,ctx.parent);
  const cleanupCode=fn=>generate(fn===dispose&&shallow?{...fn.body,body:fn.body.body.slice(1)}:fn.body,
    {compact:true,comments:false}).code;
  if(cleanupCode(cleanups[0])!==cleanupCode(dispose))return result;
  let rootScope,qualified=true,moduleReferences=0;
  traverse(ctx.ast,{Program(p){rootScope=p.scope;},AssignmentExpression(p){let n=p.node.left;
    while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n,{name:'san'}))qualified=false;
  },UpdateExpression(p){let n=p.node.argument;while(t.isMemberExpression(n))n=n.object;
    if(t.isIdentifier(n,{name:'san'}))qualified=false;
  },ReferencedIdentifier(p){if(p.node.name==='module')moduleReferences++;if(p.node.name==='exports')qualified=false;
    if(p.node.name!=='san')return;const n=p.parent;
    if(!t.isMemberExpression(n)||n.computed||n.object!==p.node||!['defineComponent','DataTypes'].includes(n.property.name))qualified=false;
  }});
  const binding=rootScope?.getBinding('san'),init=binding?.path.node.init;
  if(!qualified||moduleReferences!==1||!binding?.constant||binding.kind!=='const'||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})
    ||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'})
    ||rootScope.getBinding('require')||rootScope.getBinding('module'))return result;
  const own=(n,field)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&n.property.name===field;
  const nativeCall=(n,name)=>t.isCallExpression(n)&&!n.optional&&t.isIdentifier(n.callee,{name});
  const callback=n=>t.isArrowFunctionExpression(n)&&!n.async&&!n.generator&&!n.params.length
    &&(!t.isBlockStatement(n.body)||!n.body.directives?.length);
  const closed=(ast,fn)=>{let ok=true;traverse(ast,{ReferencedIdentifier(p){
    if(p.node.start<fn.start||p.node.end>fn.end)return;const binding=p.scope.getBinding(p.node.name);
    if(binding&&binding.path.node.start>=fn.start&&binding.path.node.end<=fn.end)return;
    if(binding||!globals.has(p.node.name)&&!['setInterval','clearInterval'].includes(p.node.name))ok=false;
  },AssignmentExpression(p){let left=p.node.left;
    if(t.isIdentifier(left)&&['setInterval','clearInterval'].includes(left.name))ok=false;
    if(t.isMemberExpression(left)&&['setInterval','clearInterval'].includes(left.computed?left.property.value:left.property.name)
      &&t.isIdentifier(left.object)&&['window','globalThis','self','global'].includes(left.object.name))ok=false;
  }});return ok;};
  if(!closed(src.ast,mount)||!closed(ctx.ast,attach)||!closed(src.ast,cleanups[0])||!closed(ctx.ast,dispose))return result;
  const initialNames=new Set([...fieldNames(src.object,true),...fieldNames(ctx.parent,false)]);
  const candidates=[];
  for(const statement of mount.body.body){const e=statement.expression,left=e?.left,call=e?.right,field=left?.property?.name;
    if(!t.isExpressionStatement(statement)||!t.isAssignmentExpression(e,{operator:'='})||!/^_[A-Za-z][\w$]*$/.test(field||'')
      ||!own(left,field)||initialNames.has(field)||one(methods,field)||one(src.object,field)||one(ctx.parent,field)
      ||!nativeCall(call,'setInterval')||call.arguments.length!==2||!callback(call.arguments[0])
      ||!t.isNumericLiteral(call.arguments[1])||!Number.isSafeInteger(call.arguments[1].value)||call.arguments[1].value<0)continue;
    const body=call.arguments[0].body,oneCall=t.isBlockStatement(body)&&body.body.length===1
      ?body.body[0].expression||body.body[0].argument:body;
    if(!t.isCallExpression(oneCall)||oneCall.optional||!own(oneCall.callee,setter)||oneCall.arguments.length!==2)continue;
    candidates.push({field,assignment:e,call});
  }
  if(!candidates.length)return result;
  // Read the pinned runtime, never instantiate or execute source/component code.
  // Over-approximate all static runtime names; uncertain collisions stay refused.
  if(!nativePrivateNames)try{
    // package.main can be only a tiny SSR/DOM dispatcher. Inspect the exact
    // distribution loaded by the browser evaluator, not that empty wrapper.
    const path=require('path'),fs=require('fs'),hash=b=>require('crypto').createHash('sha256').update(b).digest('hex'),
      files={san:path.join(path.dirname(require.resolve('san/package.json')),'dist/san.dev.js'),
        vue:path.resolve(__dirname,'../../../frontend/node_modules/vue/dist/vue.global.js')},names=new Set(),inputs={};
    for(const [name,file] of Object.entries(files)){
      const bytes=fs.readFileSync(file),ast=parser.parse(bytes.toString('utf8'),{sourceType:'unambiguous'});inputs[name]=hash(bytes);
      walk(ast,n=>{
        if((t.isMemberExpression(n)||t.isOptionalMemberExpression(n))&&(!n.computed&&t.isIdentifier(n.property)||n.computed&&t.isStringLiteral(n.property)))names.add(n.computed?n.property.value:n.property.name);
        if(['ObjectProperty','ObjectMethod','ClassMethod','ClassProperty'].includes(n.type)&&key(n))names.add(key(n));
        if(t.isStringLiteral(n)&&n.value.startsWith('_'))names.add(n.value);
      });
    }
    nativePrivateNames={names,inputs,sha256:hash(JSON.stringify(inputs))};
  }catch{return result;}
  for(const candidate of candidates){const {field}=candidate;if(nativePrivateNames.names.has(field))continue;
    const assigned=attach.body.body.filter(s=>t.isExpressionStatement(s)&&t.isAssignmentExpression(s.expression,{operator:'='})&&own(s.expression.left,field));
    if(assigned.length!==1)continue;const targetAssignment=assigned[0].expression,targetCall=targetAssignment.right;
    if(!nativeCall(targetCall,'setInterval')||targetCall.arguments.length!==2||!callback(targetCall.arguments[0])
      ||!t.isNumericLiteral(targetCall.arguments[1],{value:candidate.call.arguments[1].value}))continue;
    const cleanup=(fn)=>fn.body.body.filter(s=>t.isExpressionStatement(s)&&nativeCall(s.expression,'clearInterval')
      &&s.expression.arguments.length===1&&own(s.expression.arguments[0],field));
    const sourceCleanup=cleanup(cleanups[0]),targetCleanup=cleanup(dispose);
    if(sourceCleanup.length!==1||targetCleanup.length!==1)continue;
    let safe=true;
    for(const [root,left,read] of [[src.object,candidate.assignment.left,sourceCleanup[0].expression.arguments[0]],
      [ctx.parent,targetAssignment.left,targetCleanup[0].expression.arguments[0]]])walk(root,(n,parent)=>{
      if(own(n,field)&&n!==left&&n!==read)safe=false;
      if(t.isThisExpression(n)&&!(t.isMemberExpression(parent)&&parent.object===n))safe=false;
    });
    if(!safe||new RegExp('(^|[^\\w$])'+escape(field)+'(?![\\w$])').test(src.template+' '+ctx.event_forwarder_template))continue;
    result.sourceAssignments.add(candidate.assignment);result.sourceCalls.add(candidate.call);result.targetCalls.add(targetCall);
    result.proofs.push({field,source_hook:'mounted',target_hook:'attached',cleanup:'clearInterval',
      runtime_static_namespace_sha256:nativePrivateNames.sha256,callback_result:'ignored_by_native_interval',
      runtime_namespace_inputs:nativePrivateNames.inputs,
      scope:'closed_source_internal_opaque_private_timer_handle_not_public_instance_equivalence'});
  }
  return result;
}
function ignoredIntervalCallback(fn){
  const copy=t.cloneNode(fn,true);
  if(!t.isBlockStatement(copy.body))copy.body=t.blockStatement([t.expressionStatement(copy.body)]);
  else if(copy.body.body.length===1&&t.isReturnStatement(copy.body.body[0])&&copy.body.body[0].argument)
    copy.body.body[0]=t.expressionStatement(copy.body.body[0].argument);
  return copy;
}
// The supported production contract is explicitly SOURCE-INTERNAL calls, not
// arbitrary public keys. Prove the setter transfer, not its surrounding program.
function declaredStateAssignment(ctx,src,methods,name,target) {
  const reasons=new Set(),fail=s=>reasons.add(s),calls={source:[],target:[]},sourceOwners=new Map();
  if(reserved.has(name)||name.startsWith('_')||name.startsWith('$'))fail('setter_name_conflicts_with_runtime');
  const factory=(object,label)=>{
    const fn=resolvedFunction(one(object,label),label==='data'?ctx.source_function_bindings:ctx.target_function_bindings);
    const body=fn?.body?.body;
    const result=body?.length===1&&body[0].type==='ReturnStatement'?body[0].argument:null;
    return plain(result)&&result.properties.every(p=>p.type==='ObjectProperty')?result:null;
  };
  const a=factory(src.object,'data'),b=factory(ctx.parent,'initData');
  if(!a||!b)fail('ordinary_state_factory_not_proven');
  const allowed=new Set((a?.properties||[]).map(key).filter(k=>
    typeof k==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(k)&&!reserved.has(k)
    &&!one(methods,k)&&!one(one(src.object,'computed')?.value,k)
    &&!one(one(src.object,'props')?.value,k)
    &&!one(src.object,'props')?.value?.elements?.some(p=>p?.value===k)
    &&!resolvedFunction(one(ctx.parent,k),ctx.target_function_bindings)&&!!one(b,k)));
  if(one(src.object,'mixins')||one(src.object,'extends')||one(src.object,'setup')
    ||one(ctx.parent,'mixins')||one(ctx.parent,'extends'))fail('runtime_extension');
  const fn=resolvedFunction(target,ctx.target_function_bindings);
  const statement=fn?.body?.body?.length===1&&fn.body.body[0];
  const call=statement?.type==='ExpressionStatement'&&statement.expression;
  const data=call?.callee?.object;
  const exact=fn&&fn.type!=='ArrowFunctionExpression'&&!fn.async&&!fn.generator&&!fn.body.directives?.length
    &&fn.params.length===2&&fn.params.every(p=>p.type==='Identifier')&&fn.params[0].name!==fn.params[1].name
    &&call?.type==='CallExpression'&&!call.optional&&call.arguments.length===2
    &&call.callee.type==='MemberExpression'&&!call.callee.computed&&call.callee.property.name==='set'
    &&data?.type==='MemberExpression'&&!data.computed&&data.object.type==='ThisExpression'&&data.property.name==='data'
    &&call.arguments.every((p,i)=>p.type==='Identifier'&&p.name===fn.params[i].name);
  if(!exact)fail('target_not_exact_single_data_set_statement');
  const forwardingTemplates={source:[],target:[]},parameterProofs=[];
  const syntaxIdentity=n=>JSON.stringify(n,(k,v)=>['start','end','loc','extra','leadingComments','trailingComments','innerComments'].includes(k)?undefined:v);
  // A watcher callback is its OWN source receiver/caller, not an unknown
  // ObjectMethod and not the enclosing target inited method. This proves
  // complete setter transfer WHEN called, not arbitrary watcher scheduling.
  const sourceWatch=one(src.object,'watch')?.value,watchSources=new Map(),sourceWatchNodes=new Map(),
    watchTargets=new Map(),targetWatchNodes=new Map(),watchRegistrations=[];
  const shallow=shallowWatch.inspect(ctx.input.vue,ctx.input.code,ctx.ast,ctx.parent);
  const watchedFields=fieldNames(src.object,true);
  if(plain(sourceWatch))for(const entry of sourceWatch.properties){
    const field=key(entry),label='watch:'+field;
    if(!t.isObjectMethod(entry)||entry.kind!=='method'||entry.async||entry.generator||entry.params.length
      ||entry.body.directives?.length||!watchedFields.has(field)||reserved.has(field))continue;
    watchSources.set(label,{field,fn:entry});sourceWatchNodes.set(entry,label);
  }
  let nativeWatch=!one(ctx.parent,'watch'),targetProgram;
  traverse(ctx.ast,{Program(p){targetProgram=p;},AssignmentExpression(p){let n=p.node.left;
    while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n,{name:'san'}))nativeWatch=false;
  }});
  const sanBinding=targetProgram?.scope.getBinding('san'),sanInit=sanBinding?.path.node.init;
  nativeWatch=nativeWatch&&sanBinding?.constant&&sanBinding.kind==='const'
    &&t.isCallExpression(sanInit)&&t.isIdentifier(sanInit.callee,{name:'require'})
    &&sanInit.arguments.length===1&&t.isStringLiteral(sanInit.arguments[0],{value:'san'})
    &&!targetProgram.scope.getBinding('require')&&!targetProgram.scope.getBinding('module');
  let watchModuleReferences=0;
  traverse(ctx.ast,{ReferencedIdentifier(p){
    if(p.node.name==='module')watchModuleReferences++;
    if(p.node.name==='exports')nativeWatch=false;
    if(p.node.name!=='san'||p.scope.getBinding('san')!==sanBinding)return;
    const n=p.parent;
    if(!t.isMemberExpression(n)||n.computed||n.object!==p.node||!['defineComponent','DataTypes'].includes(n.property.name))nativeWatch=false;
  }});
  if(watchModuleReferences!==1)nativeWatch=false;
  if(nativeWatch)traverse(ctx.ast,{CallExpression(p){const n=p.node,c=n.callee;
    if(n.start<ctx.parent.start||n.end>ctx.parent.end||n.optional||!t.isMemberExpression(c)||c.computed
      ||!t.isThisExpression(c.object)||!t.isIdentifier(c.property,{name:'watch'})||n.arguments.length!==2
      ||!t.isStringLiteral(n.arguments[0]))return;
    const label='watch:'+n.arguments[0].value,source=watchSources.get(label),callback=n.arguments[1];
    const hook=p.getFunctionParent(),statement=p.parentPath;
    if(!source||!hook?.isObjectMethod()||hook.parent!==ctx.parent||!['inited','attached'].includes(key(hook.node))
      ||!statement.isExpressionStatement()||statement.parent!==hook.node.body
      ||!['ArrowFunctionExpression','FunctionExpression'].includes(callback.type)||callback.async||callback.generator
      ||callback.params.length||!t.isBlockStatement(callback.body)||callback.body.directives?.length)return;
    watchRegistrations.push({label,field:source.field,fn:callback,statement:statement.node,hook:hook.node});
  }});
  if(nativeWatch&&shallow)for(const [i,handler]of shallow.handlers.entries()){
    const label='watch:'+handler.field;
    if(watchSources.has(label))watchRegistrations.push({label,field:handler.field,fn:handler.fn,
      payloadBody:handler.payloadBody,statement:shallow.registrations[i],hook:shallow.init,shallow:true});
  }
  for(const label of watchSources.keys()){
    const rows=watchRegistrations.filter(r=>r.label===label);
    if(rows.length===1){watchTargets.set(label,rows[0]);targetWatchNodes.set(rows[0].fn,label);}
    else if(rows.length>1)fail('target:duplicate_source_watch_registration:'+watchSources.get(label).field);
  }
  const watchOrder=[...watchSources.keys()],init=resolvedFunction(one(ctx.parent,'inited'),ctx.target_function_bindings),
    prefix=init?.body?.body?.slice(0,shallow?1:watchOrder.length)||[];
  // Only the entire source-order, unconditional registration prefix is
  // projected out of created-body comparison. Never erase arbitrary watch
  // calls, late/conditional registrations, or unrelated hook effects.
  const watchPrefix=watchOrder.length&&plain(sourceWatch)&&sourceWatch.properties.length===watchOrder.length
    &&(shallow?prefix[0]===shallow.block&&watchOrder.every(label=>watchTargets.get(label)?.shallow)
      :prefix.length===watchOrder.length&&prefix.every((s,i)=>watchTargets.get(watchOrder[i])?.statement===s));
  const callerName=(owner,side,root)=>{
    const watched=(side==='source'?sourceWatchNodes:targetWatchNodes).get(owner?.node);
    if(watched){if(side==='source')sourceOwners.set(watched,owner.node);return watched;}
    if(!owner?.isObjectMethod()||(owner.parent!==root&&owner.parent!==methods))return null;
    let label=key(owner.node);
    if(side==='source'&&owner.parent===root)label=({created:'inited',mounted:'attached',beforeUnmount:'detached',unmounted:'disposed'})[label]||label;
    if(side==='source')sourceOwners.set(label,owner.node);
    return label;
  };
  const owningFunction=(path,side)=>{
    let owner=path.getFunctionParent(),nodes=side==='source'?sourceWatchNodes:targetWatchNodes;
    while(owner?.isArrowFunctionExpression()&&!nodes.has(owner.node))owner=owner.getFunctionParent();
    return owner;
  };
  // Interprocedural SOURCE-INTERNAL proof. A parameter is finite only when
  // every internal/script/template use of that helper has statically known
  // arguments. Escapes, reassignment, recursive flows and implicit events fail.
  // Complete upstream script bodies AND full template calls are compared;
  // this is not a key-name whitelist or an arbitrary external-call contract.
  const constantKeys=(path,side,ast,root,template,active=new Set())=>{
    if(path?.node?.type==='StringLiteral')return [path.node.value];
    if(path?.node?.type!=='Identifier')return null;
    const binding=path.scope.getBinding(path.node.name),n=binding?.path.node;
    if(binding?.constant&&n?.type==='VariableDeclarator'&&binding.path.parent.kind==='const'&&n.init?.type==='StringLiteral')return [n.init.value];
    if(binding?.kind!=='param'||!binding.constant)return null;
    const helper=binding.path.getFunctionParent(),methodName=key(helper?.node),container=side==='source'?methods:root;
    const index=helper?.node.params.indexOf(n),token=side+':'+methodName+':'+index;
    if(!helper?.isObjectMethod()||helper.parent!==container||!methodName||reserved.has(methodName)||active.has(token)
        ||container.properties.filter(p=>key(p)===methodName).length!==1||index<0||helper.node.async||helper.node.generator
        ||helper.node.params.some(p=>p.type!=='Identifier'))return null;
    const next=new Set([...active,token]),values=[];let invalid=false,uses=0;
    traverse(ast,{MemberExpression(p){
      const member=p.node;
      if(member.start<root.start||member.end>root.end||member.computed||member.object.type!=='ThisExpression'||member.property.name!==methodName)return;
      const call=p.parentPath;
      if(!call.isCallExpression()||call.node.callee!==member||call.node.optional
          ||call.node.arguments.length!==helper.node.params.length||call.node.arguments.some(t.isSpreadElement)) {invalid=true;return;}
      const owner=owningFunction(call,side);
      if(!callerName(owner,side,root)){invalid=true;return;}
      const keys=constantKeys(call.get('arguments')[index],side,ast,root,template,next);
      if(!keys){invalid=true;return;}values.push(...keys);uses++;
    }});
    try{
      const render=parse(template),visit=(node,route)=>{
        if(node.type===1)for(const prop of node.props){
          const loop=side==='source'?prop.type===7&&prop.name==='for':prop.type===6&&prop.name==='s-for';
          if(loop&&new RegExp('(^|[^\\w$])'+escape(methodName)+'(?![\\w$])').test((prop.exp||prop.value)?.content||''))invalid=true;
          if(prop.name==='slot-scope'||prop.name==='slot'||prop.type===7&&prop.name==='slot')invalid=true;
          let text=side==='source'?prop.type===7&&prop.exp?.content:
            prop.type===6&&prop.value&&(prop.name.startsWith('on-')||/^\s*[{][{=]/.test(prop.value.content))&&prop.value.content;
          if(!text||!new RegExp('(^|[^\\w$])'+escape(methodName)+'(?![\\w$])').test(text))continue;
          if(side==='target')text=text.replace(/^(?:(?:stop|prevent|capture|self):)+/,'').replace(/^\s*{{([\s\S]*)}}\s*$/,'$1').replace(/^\s*{=([\s\S]*)=}\s*$/,'$1');
          const expression=parser.parseExpression(text),event=side==='source'?prop.arg?.content:prop.name.replace(/^on-/,'');
          const tree=t.file(t.program([t.expressionStatement(expression)]));
          traverse(tree,{ReferencedIdentifier(p){if(p.node.name!==methodName)return;
            const c=p.parent;
            if(c.type!=='CallExpression'||c.callee!==p.node||c.optional||c.arguments.length!==helper.node.params.length
                ||c.arguments.some(t.isSpreadElement)||c.arguments[index]?.type!=='StringLiteral'){invalid=true;return;}
            values.push(c.arguments[index].value);uses++;
            forwardingTemplates[side].push(route+':'+event+':'+token.split(':').slice(1).join(':')+':'+syntaxIdentity(c));
          },MemberExpression(p){if(p.node.object.type==='ThisExpression'&&(!p.node.computed?p.node.property.name:p.node.property.value)===methodName)invalid=true;}});
        }
        // Methods referenced as values in interpolation are escapes as well.
        if(node.type===5&&new RegExp('(^|[^\\w$])'+escape(methodName)+'(?![\\w$])').test(node.content.content))invalid=true;
        let elementIndex=0;
        (node.children||[]).forEach(child=>visit(child,route+'/'+(child.tag||child.type)+'['+(child.type===1?elementIndex++:'text')+']'));
      };visit(render,'');
    }catch(_){invalid=true;}
    const keys=[...new Set(values)].sort();
    parameterProofs.push({side,helper:methodName,parameter:index,keys,internal_uses:uses,status:!invalid&&uses?'proven':'unproven'});
    return !invalid&&uses?keys:null;
  };
  for(const [side,ast,root,definition,template] of [
    ['source',src.ast,src.object,resolvedFunction(one(methods,name),ctx.source_function_bindings),src.template],
    ['target',ctx.ast,ctx.parent,fn,ctx.event_forwarder_template]]){
    if(new RegExp('(^|[^A-Za-z0-9_$])'+escape(name)+'(?![A-Za-z0-9_$])').test(template))fail(side+':template_reference_unassessed');
    traverse(ast,{
      ThisExpression(path){
        if(path.node.start<root.start||path.node.end>root.end)return;
        if(path.node.start>=definition?.start&&path.node.end<=definition?.end)return;
        const p=path.parent;
        if(p.type!=='MemberExpression'||p.object!==path.node){fail(side+':instance_escape');return;}
        if(p.computed){fail(side+':dynamic_instance_member');return;}
        if(side==='target'&&p.property.name==='data'){
          const api=path.parentPath.parentPath,invoke=api.parentPath;
          if(api.node.type!=='MemberExpression'||api.node.computed
            ||!['get','set','push','pop','shift','unshift','splice','remove','removeAt'].includes(api.node.property.name)
            ||invoke.node.type!=='CallExpression'||invoke.node.callee!==api.node)fail('target:runtime_store_escape');
        }
        if(p.property.name!==name)return;
        const member=path.parentPath,invocation=member.parentPath;
        if(invocation.node.type!=='CallExpression'||invocation.node.callee!==p||invocation.node.optional){fail(side+':setter_reference_escape');return;}
        const owner=owningFunction(invocation,side),watched=(side==='source'?sourceWatchNodes:targetWatchNodes).get(owner?.node);
        if(!owner||!watched&&(!(owner.node.type==='ObjectMethod'||owner.node.type==='FunctionExpression')
            ||(owner.node.type==='ObjectMethod'&&owner.parent!==root&&owner.parent!==methods))){
          fail(side+':unknown_this_owner');return;
        }
        let ownerName=watched||(owner.node.type==='ObjectMethod'?key(owner.node):key(owner.parent));
        if(!ownerName){fail(side+':unknown_caller');return;}
        if(side==='source'&&(owner.parent===root||owner.parentPath.parent===root))
          ownerName=({created:'inited',mounted:'attached',beforeUnmount:'detached',unmounted:'disposed'})[ownerName]||ownerName;
        if(side==='source')sourceOwners.set(ownerName,owner.node);
        const args=invocation.get('arguments'),fields=constantKeys(args[0],side,ast,root,template);
        if(args.length!==2||args.some(p=>p.isSpreadElement()))fail(side+':invalid_call_arguments');
        if(!fields||fields.some(field=>!allowed.has(field)))fail(side+':key_not_ordinary_declared_state');
        for(const field of fields||[null])calls[side].push({caller:ownerName,key:field,line:invocation.node.loc?.start.line});
      },
      CallExpression(path){
        const n=path.node,c=n.callee;
        if(side!=='target'||n.start<root.start||n.end>root.end||n.start>=fn?.start&&n.end<=fn?.end)return;
        if(c.type!=='MemberExpression'||c.computed||c.property.name!=='set'
          ||c.object.type!=='MemberExpression'||c.object.computed||c.object.property.name!=='data'
          ||c.object.object.type!=='ThisExpression')return;
        const fields=constantKeys(path.get('arguments.0'),side,ast,root,template);
        if(fields===null){fail('target:unresolved_state_write');return;}
        if(fields.some(field=>!allowed.has(field)))return;
        const owner=owningFunction(path,side);
        const caller=targetWatchNodes.get(owner?.node)||(owner?.node.type==='ObjectMethod'?key(owner.node):key(owner?.parent));
        if(!caller){fail('target:unknown_state_write_owner');return;}
        for(const field of fields)calls.target.push({caller,key:field,line:n.loc?.start.line,form:'inlined_data_set'});
      },
      AssignmentExpression(path){
        if(path.node.start<root.start||path.node.end>root.end)return;
        let l=path.node.left;
        while(l?.type==='MemberExpression'&&l.object.type==='MemberExpression')l=l.object;
        if(l?.type==='MemberExpression'&&l.object.type==='ThisExpression'&&!l.computed
            &&[name,'data'].includes(l.property.name))fail(side+':setter_or_store_reassigned');
      },
    });
  }
  const identities=side=>calls[side].map(c=>c.caller+':'+c.key).sort();
  if(JSON.stringify(forwardingTemplates.source.sort())!==JSON.stringify(forwardingTemplates.target.sort()))fail('template_forwarding_arguments_not_source_matched');
  if(!calls.source.length)fail('no_proven_internal_calls');
  if(JSON.stringify(identities('source'))!==JSON.stringify(identities('target')))fail('caller_key_multiplicity_mismatch');
  const state=fieldNames(src.object,true),callerMappings=[];
  const clean=n=>{
    if(Array.isArray(n))return n.map(clean);
    if(!n||typeof n!=='object')return n;
    const out=Object.fromEntries(Object.entries(n).filter(([k])=>!['extra','loc','start','end','leadingComments','trailingComments','innerComments'].includes(k)).map(([k,v])=>[k,clean(v)]));
    // Only ordinary object EXPRESSION properties. Never sort, fold computed
    // keys, change patterns/accessors/methods, or erase evaluation order.
    if(out.type==='ObjectExpression')for(const p of out.properties){
      if(p.type!=='ObjectProperty'||p.computed||!['Identifier','StringLiteral'].includes(p.key.type))continue;
      const name=p.key.type==='Identifier'?p.key.name:p.key.value;
      // {__proto__} is an own data property, unlike {__proto__: value}.
      if(name==='__proto__'&&p.shorthand)continue;
      p.key={type:'StringLiteral',value:name};p.shorthand=false;
    }
    return out;
  };
  const compact=n=>generate(clean(n),{compact:true,comments:false}).code;
  // Compare COMPLETE caller bodies, not just field names/counts. The two
  // accepted forms preserve the helper or inline its one supported write.
  const forwarding=eventForwarders(ctx,src,methods), repairs=[];
  const timers=ownedTimerHandles(ctx,src,methods,name);
  const targetTimerBody=node=>{
    if(!node||typeof node!=='object')return node;if(Array.isArray(node))return node.map(targetTimerBody);
    const out={...node};for(const [k,v] of Object.entries(node))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=targetTimerBody(v);
    if(timers.targetCalls.has(node))out.arguments[0]=ignoredIntervalCallback(out.arguments[0]);
    return out;
  };
  function translate(node,inline,inlineEvents=false,lexicalThis=true,parent=null){
    if(!node||typeof node!=='object')return node;
    if(Array.isArray(node))return node.map(n=>translate(n,inline,inlineEvents,lexicalThis,parent));
    if(['FunctionExpression','FunctionDeclaration','ObjectMethod'].includes(node.type)&&parent)lexicalThis=false;
    if(lexicalThis&&timers.sourceAssignments.has(node))return t.assignmentExpression('=',t.cloneNode(node.left,true),translate(node.right,inline,inlineEvents,lexicalThis,node));
    if(lexicalThis&&timers.sourceCalls.has(node)){
      const call=t.callExpression(t.cloneNode(node.callee,true),node.arguments.map(n=>translate(n,inline,inlineEvents,lexicalThis,node)));
      call.arguments[0]=ignoredIntervalCallback(call.arguments[0]);return call;
    }
    if(node.type==='CallExpression'&&node.callee.type==='MemberExpression'&&!node.callee.computed
        &&node.callee.object.type==='ThisExpression'&&node.callee.property.name===name&&inline){
      if(!lexicalThis)throw Error('unknown_this_owner');
      return t.callExpression(parser.parseExpression('this.data.set'),node.arguments.map(n=>translate(n,inline,inlineEvents,lexicalThis,node)));
    }
    if(inlineEvents&&lexicalThis&&node.type==='CallExpression'&&!node.optional
        &&parent?.type==='ExpressionStatement'&&node.callee.type==='MemberExpression'&&!node.callee.computed
        &&node.callee.object.type==='ThisExpression'){
      const plan=forwarding.get(node.callee.property.name), fn=plan?.node;
      const call=fn?.body.body[0]?.expression;
      // Only a one-level, exact argument-order passthrough. No return-value,
      // dropped/duplicated/reordered argument or nested forwarding assumption.
      if(fn&&call?.callee?.property?.name==='fire'&&node.arguments.length===fn.params.length
          &&!node.arguments.some(a=>a.type==='SpreadElement')&&call.arguments.length===fn.params.length
          &&call.arguments.every((a,i)=>a.type==='Identifier'&&a.name===fn.params[i].name))
        return t.callExpression(parser.parseExpression('this.fire'),node.arguments.map(n=>translate(n,inline,inlineEvents,lexicalThis,node)));
    }
    if(node.type==='MemberExpression'&&!node.computed&&node.object.type==='ThisExpression'){
      if(!lexicalThis)throw Error('unknown_this_owner');
      const k=node.property.name;
      if(parent?.type==='CallExpression'&&parent.callee===node&&one(methods,k)
          &&resolvedFunction(one(ctx.parent,k),ctx.target_function_bindings))return t.cloneNode(node,true);
      if(!state.has(k)||parent?.type==='AssignmentExpression'&&parent.left===node||parent?.type==='UpdateExpression')throw Error('unsupported_instance_access');
      return parser.parseExpression('this.data.get('+JSON.stringify(k)+')');
    }
    if(node.type==='ThisExpression')throw Error('instance_escape');
    const out={...node};
    for(const [k,v] of Object.entries(node))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=translate(v,inline,inlineEvents,lexicalThis,node);
    return out;
  }
  const watchMappings=new Map();
  // A source watcher can call a helper which calls the setter indirectly.
  // Comparing only direct setter owners would then silently project away an
  // unassessed callback. Every supported source callback owns a full-body
  // comparison, regardless of whether its write was inlined or delegated.
  for(const [label,entry] of watchSources)sourceOwners.set(label,entry.fn);
  const hookWatchCalls=fn=>{
    const found=[];if(!fn)return found;
    traverse(ctx.ast,{CallExpression(p){const n=p.node,c=n.callee;
      if(n.start>=fn.start&&n.end<=fn.end&&t.isMemberExpression(c)&&!c.computed
        &&t.isThisExpression(c.object)&&t.isIdentifier(c.property,{name:'watch'}))found.push(n);
    }});return found;
  };
  const entries=[...sourceOwners].sort(([a],[b])=>Number(!watchSources.has(a))-Number(!watchSources.has(b)));
  for(const [caller,sourceFn] of entries){
    const watched=watchSources.has(caller),targetFn=watched?watchTargets.get(caller)?.fn:
      resolvedFunction(one(ctx.parent,caller),ctx.target_function_bindings);
    const projected=caller==='inited'&&watchPrefix&&targetFn===init;
    const hookRegistrations=hookWatchCalls(targetFn);
    const exactRegistrations=shallow?shallow.registrations:prefix;
    if(hookRegistrations.length&&(!projected||hookRegistrations.length!==exactRegistrations.length
      ||!hookRegistrations.every(n=>exactRegistrations.some(s=>s.expression===n))))
      fail('target:source_watch_registration_prefix_unproven');
    const targetBody=projected?{...targetFn.body,body:targetFn.body.body.slice(prefix.length)}
      :watched&&watchTargets.get(caller)?.shallow?watchTargets.get(caller).payloadBody:targetFn?.body;
    const callbackClosed=(ast,fn)=>{let closed=true;traverse(ast,{ReferencedIdentifier(p){
      if(p.node.start<fn.start||p.node.end>fn.end)return;
      const b=p.scope.getBinding(p.node.name);
      if(b&&b.path.node.start>=fn.start&&b.path.node.end<=fn.end)return;
      if(b||!globals.has(p.node.name))closed=false;
    }});return closed;};
    let mapping=null;
    if(watched&&!watchPrefix)fail('target:source_watch_registration_prefix_unproven');
    if(targetFn&&!sourceFn.async&&!sourceFn.generator&&!targetFn.async&&!targetFn.generator
        &&(watched||targetFn.type!=='ArrowFunctionExpression')&&targetBody?.type==='BlockStatement'
        &&sourceFn.params.map(compact).join(',')===targetFn.params.map(compact).join(',')){
      for(const inline of [false,true])for(const events of [false,true])try{
        if(mapping)continue;
        if((!watched||callbackClosed(src.ast,sourceFn)&&(watchTargets.get(caller)?.shallow||callbackClosed(ctx.ast,targetFn)))
          &&compact(translate(sourceFn.body,inline,events))===compact(targetTimerBody(targetBody)))
          mapping=(inline?'complete_caller_with_inlined_write':'complete_caller_with_preserved_helper')+(events?'_and_verified_emit_passthrough':'');
      }catch(_){}
      if(!mapping&&!(watched&&watchTargets.get(caller)?.shallow))try{
        // A repair restores a COMPLETE, translatable source body, never just
        // its key counts. Forbid unknown captured bindings/global shadowing.
        let closed=true;
        traverse(src.ast,{ReferencedIdentifier(path){
          if(path.node.start<sourceFn.start||path.node.end>sourceFn.end)return;
          const binding=path.scope.getBinding(path.node.name);
          if(binding&&binding.path.node.start>=sourceFn.start&&binding.path.node.end<=sourceFn.end)return;
          if(!globals.has(path.node.name)||binding||ctx.target_function_bindings.has(path.node.name)
              ||programBindings(ctx.ast).has(path.node.name))closed=false;
        }});
        if(closed){
          const body=translate(sourceFn.body,false);
          if(projected)body.body=[...prefix.map(p=>t.cloneNode(p,true)),...body.body];
          repairs.push({caller,start:targetFn.body.start,end:targetFn.body.end,body});
        }
      }catch(_){}
    }
    if(!mapping)fail('caller_body_not_source_matched:'+caller);
    callerMappings.push({caller,status:mapping||'unproven'});
    if(watched)watchMappings.set(caller,mapping||'unproven');
  }
  // Do not repair an unknown key/owner/escape, or a mismatched write count.
  // The resulting candidate still goes through validation and rollback gates.
  if(ctx.input.repair&&repairs.length&&calls.target.every(c=>sourceOwners.has(c.caller))
      &&[...reasons].every(r=>r.startsWith('caller_body_not_source_matched:')||r==='caller_key_multiplicity_mismatch')){
    for(const repair of repairs){
      // A hook-body restore owns its callback prefix too. Compose nested
      // callback repairs into it; never emit overlapping edits or drop a
      // source-proven registration while restoring the created body.
      if(repair.caller==='inited'&&watchPrefix)for(const statement of repair.body.body.slice(0,prefix.length)){
        const c=statement.expression,label='watch:'+c?.arguments?.[0]?.value,child=repairs.find(r=>r.caller===label);
        if(child)c.arguments[1].body=t.cloneNode(child.body,true);
      }
      if(repairs.some(parent=>parent!==repair&&parent.start<repair.start&&parent.end>repair.end))continue;
      ctx.edit(ctx.offset+repair.start,ctx.offset+repair.end,generate(repair.body,{comments:false}).code);
    }
    ctx.changes.push('restored_source_internal_setter_caller_bodies');
  }
  // Deliberate exclusion: namespace mutations, literal dotted keys, Symbols,
  // props/computed and unknown/escaped calls NEVER acquire a finite-key waiver.
  return {contract:'source_internal_declared_state_assignment_v1',
    status:reasons.size?'unproven':'proven_for_source_internal_calls',
    arbitrary_key_semantics_proven:false,source_keys:[...new Set(calls.source.map(c=>c.key))],
    calls,caller_mappings:callerMappings,parameter_flows:parameterProofs,refusals:[...reasons].sort(),
    watch_owners:[...watchMappings].map(([owner,status])=>({owner,status,registration_prefix_proven:!!watchPrefix,
      scope:'callback_ownership_and_complete_setter_transfer_not_scheduling_or_observation_equivalence'})),
    owned_private_timer_handles:timers.proofs,
    limitations:['not_arbitrary_external_public_key_equivalence','surrounding_call_timing_values_and_other_methods_checked_separately']};
}
function restore(source, ctx, src, methods) {
  const fn=resolvedFunction(source,ctx.source_function_bindings), name=key(source);
  if(fn.async||fn.generator||fn.body.type!=='BlockStatement'||!/^[$A-Z_a-z][$\w]*$/.test(name)
      || fn.type==='ArrowFunctionExpression'
      || reserved.has(name)||name.startsWith('_')
      || fn.params.some(p=>p.type!=='Identifier'||globals.has(p.name))
      || new Set(fn.params.map(p=>p.name)).size!==fn.params.length)throw Error('Unsupported signature');
  const params=new Set(fn.params.map(p=>p.name));
  const a=fieldNames(src.object,true), b=fieldNames(ctx.parent,false);
  const shadowed=new Set([...programBindings(src.ast),...programBindings(ctx.ast)]);
  const global=n=>{if(!globals.has(n)||shadowed.has(n)||params.has(n))throw Error('Unknown or shadowed global');};
  const expr=(n, context='value')=>{
    if(!n)throw Error('Missing expression');
    if(['StringLiteral','NumericLiteral','BooleanLiteral','NullLiteral'].includes(n.type))return t.cloneNode(n,true);
    if(n.type==='Identifier'){
      if(params.has(n.name))return t.cloneNode(n);
      global(n.name);
      if(['undefined','NaN','Infinity'].includes(n.name)||context==='global_receiver')return t.cloneNode(n);
      throw Error('Bare global value');
    }
    if(n.type==='MemberExpression'&&!n.computed){
      const field=n.property.name;if(dangerous.has(field))throw Error('Unsafe member');
      if(n.object.type==='ThisExpression'){
        if(!a.has(field)||!b.has(field))throw Error('Unknown source/target state');
        return parser.parseExpression(`this.data.get(${JSON.stringify(field)})`);
      }
      if(n.object.type==='Identifier'&&globals.has(n.object.name)){
        global(n.object.name);
        if(n.object.name!=='Notification'||field!=='permission')throw Error('Unsupported global read');
      }
      return t.memberExpression(expr(n.object,n.object.name==='Notification'?'global_receiver':'value'),t.cloneNode(n.property));
    }
    if(n.type==='CallExpression'&&!n.optional){
      if(n.arguments.some(x=>x.type==='SpreadElement'))throw Error('Spread arguments');
      let callee;
      if(n.callee.type==='MemberExpression'&&!n.callee.computed&&n.callee.object.type==='ThisExpression'){
        const called=n.callee.property.name;
        if(reserved.has(called)||!resolvedFunction(one(methods,called),ctx.source_function_bindings)
            ||!resolvedFunction(one(ctx.parent,called),ctx.target_function_bindings))throw Error('Unknown method dependency');
        callee=t.cloneNode(n.callee,true);
      }else{
        const c=n.callee, root=c.type==='Identifier'?c.name:c.type==='MemberExpression'&&!c.computed&&c.object.type==='Identifier'?c.object.name:null;
        if(!root)throw Error('Unknown callee');global(root);
        const path=c.type==='Identifier'?root:`${root}.${c.property.name}`;
        if(!pureCalls.has(path)&&!(path==='Notification.requestPermission'&&!n.arguments.length))throw Error('Unsupported external call');
        callee=t.cloneNode(c,true);
      }
      return t.callExpression(callee,n.arguments.map(x=>expr(x)));
    }
    if(n.type==='BinaryExpression'){
      if(n.operator==='instanceof')throw Error('Unknown class');
      if(n.operator==='in'&&n.right.type==='Identifier'&&n.right.name==='window'){
        global('window');if(n.left.type!=='StringLiteral'||n.left.value!=='Notification')throw Error('Unknown capability');
        return t.cloneNode(n,true);
      }
      return t.binaryExpression(n.operator,expr(n.left),expr(n.right));
    }
    if(n.type==='LogicalExpression')return t.logicalExpression(n.operator,expr(n.left),expr(n.right));
    if(n.type==='ConditionalExpression')return t.conditionalExpression(expr(n.test),expr(n.consequent),expr(n.alternate));
    if(n.type==='UnaryExpression'&&['!','+','-','~','void','typeof'].includes(n.operator)){
      const value=n.operator==='typeof'&&n.argument.type==='Identifier'&&globals.has(n.argument.name)
        ?expr(n.argument,'global_receiver'):expr(n.argument);
      return t.unaryExpression(n.operator,value,true);
    }
    if(n.type==='TemplateLiteral')return t.templateLiteral(n.quasis.map(x=>t.cloneNode(x,true)),n.expressions.map(x=>expr(x)));
    if(n.type==='ArrayExpression'&&n.elements.every(x=>x&&x.type!=='SpreadElement'))return t.arrayExpression(n.elements.map(x=>expr(x)));
    if(plain(n))return t.objectExpression(n.properties.map(p=>{
      if(p.type!=='ObjectProperty'||dangerous.has(key(p)))throw Error('Unsupported object');
      return t.objectProperty(t.cloneNode(p.key),expr(p.value));
    }));
    throw Error('Unsupported expression');
  };
  const stmt=n=>{
    if(n.type==='BlockStatement')return t.blockStatement(n.body.map(stmt));
    if(n.type==='IfStatement')return t.ifStatement(expr(n.test),stmt(n.consequent),n.alternate?stmt(n.alternate):null);
    if(n.type==='ExpressionStatement'&&n.expression.type==='CallExpression')return t.expressionStatement(expr(n.expression));
    if(n.type==='ReturnStatement')return t.returnStatement(n.argument?expr(n.argument):null);
    throw Error('Unsupported statement or write');
  };
  return generate(t.objectMethod('method',t.identifier(name),fn.params.map(p=>t.cloneNode(p)),stmt(fn.body)),{comments:false}).code;
}

// Closed event-only forwarding graphs may be restored even when the source
// uses them internally. No target call site is added or rewritten. Each leaf
// is exactly this.$emit(name, payload), not an arbitrary missing method body.
function eventForwarders(ctx,src,methods) {
  const plans=new Map(), active=new Set();
  let binding;
  traverse(ctx.ast,{Program(p){binding=p.scope.getBinding('san');p.stop();}});
  if(!binding?.constant||binding.path.node.type!=='VariableDeclarator'
    ||binding.path.node.init?.type!=='CallExpression'||binding.path.node.init.optional
    ||binding.path.node.init.callee.type!=='Identifier'||binding.path.node.init.callee.name!=='require'
    ||binding.path.node.init.arguments.length!==1||binding.path.node.init.arguments[0]?.value!=='san'
    ||binding.path.scope.getBinding('require')||one(ctx.parent,'fire')
    ||one(methods,'$emit')||one(src.object,'$emit')||fieldNames(src.object,true).has('$emit'))return plans;
  let patched=false;
  walk(ctx.ast,n=>{if(n.type==='AssignmentExpression'||n.type==='UpdateExpression'){
    let root=n.type==='AssignmentExpression'?n.left:n.argument;
    while(root?.type==='MemberExpression')root=root.object;
    if(root?.type==='Identifier'&&root.name==='san')patched=true;
  }});
  if(patched)return plans;
  const compact=n=>generate(n,{compact:true,comments:false}).code;
  const shape=(name,fn)=>t.objectMethod('method',t.identifier(name),
    fn.params.map(p=>t.cloneNode(p,true)),t.cloneNode(fn.body,true));
  const visit=name=>{
    if(plans.has(name))return plans.get(name);
    if(typeof name!=='string'||!/^[$A-Z_a-z][$\w]*$/.test(name)
      ||active.has(name)||reserved.has(name)||name.startsWith('_'))return null;
    const source=one(methods,name),fn=source&&resolvedFunction(source,ctx.source_function_bindings);
    if(!fn||fn.type==='ArrowFunctionExpression'||fn.async||fn.generator
      ||fn.body.type!=='BlockStatement'||fn.body.directives?.length||fn.body.body.length!==1
      ||fn.params.some(p=>p.type!=='Identifier')
      ||new Set(fn.params.map(p=>p.name)).size!==fn.params.length)return null;
    const statement=fn.body.body[0],call=statement.type==='ExpressionStatement'&&statement.expression;
    if(call?.type!=='CallExpression'||call.optional||call.callee.type!=='MemberExpression'
      ||call.callee.computed||call.callee.object.type!=='ThisExpression')return null;
    const params=new Set(fn.params.map(p=>p.name));
    if(!call.arguments.every(a=>(a.type==='Identifier'&&params.has(a.name))
      ||['StringLiteral','NumericLiteral','BooleanLiteral','NullLiteral'].includes(a.type)))return null;
    const called=call.callee.property.name,copy=shape(name,fn);
    active.add(name);
    if(called==='$emit'){
      if(call.arguments.length!==2){active.delete(name);return null;}
      copy.body.body[0].expression.callee.property=t.identifier('fire');
    }else{
      const dependency=visit(called);
      if(!dependency||call.arguments.length!==dependency.node.params.length){active.delete(name);return null;}
    }
    active.delete(name);
    const target=one(ctx.parent,name),existing=target&&resolvedFunction(target,ctx.target_function_bindings);
    if(target){
      if(!existing||existing.async||existing.generator||existing.type==='ArrowFunctionExpression'
        ||compact(shape(name,existing))!==compact(copy))return null;
    }else{
      const refs=references(ctx.parent,ctx.event_forwarder_template,false,name);
      if(refs.count||refs.uncertain)return null;
    }
    const plan={node:copy,text:generate(copy,{comments:false}).code,missing:!target};
    plans.set(name,plan);return plan;
  };
  for(const source of methods.properties)visit(key(source));
  return plans;
}

module.exports=function preserveMethods(ctx,src,methods){
  const contracts=ctx.method_contracts;
  if(!plain(methods)||!plain(src.object)||!plain(ctx.parent)||one(ctx.parent,'mixins')||one(ctx.parent,'extends')){
    contracts?.push({status:'unassessed',reason:'ambiguous_options'});return;
  }
  const legacy=!!one(ctx.parent,'methods');
  const outer=/<template\b[^>]*>([\s\S]*?)<\/template\s*>/i.exec(ctx.input.code);
  ctx.source_function_bindings=functionBindings(src.ast);
  ctx.target_function_bindings=functionBindings(ctx.ast);
  ctx.event_forwarder_template=outer?.[1]||'';
  const forwarding=eventForwarders(ctx,src,methods);
  // Other source-proven rewrites can atomically depend only on additions
  // actually scheduled in this transaction, not arbitrary proposed methods.
  ctx.pending_event_forwarders=new Map();
  const additions=[];
  let eventAdditions=0,ordinaryAdditions=0;
  for(const source of methods.properties){
    if(!resolvedFunction(source,ctx.source_function_bindings))continue;
    const name=key(source), target=one(ctx.parent,name), exists=!!resolvedFunction(target,ctx.target_function_bindings);
    // Existing reserved-name normalization owns this unavoidable San factory
    // collision; an interface check must not overwrite initData with business logic.
    if(name==='initData'){contracts?.push({name,status:'reserved_factory_mapping_delegated'});continue;}
    const a=references(src.object,src.template,true,name), b=references(ctx.parent,outer?.[1]||'',false,name);
    const contract={name,status:exists?'callable_present':target?'noncallable_or_unproven':'missing',legacy_wrapper:legacy,
      source_references:a,target_references:b,restore_eligible:false};contracts?.push(contract);
    if(!a.uncertain&&!a.count&&b.count){
      ctx.findings.push({code:'source_method_trigger_added',location:`script.methods.${name}`,
        message:`Source method ${name} has no internal source references, but target adds ${b.count} explicit reference(s); do not invent UI or lifecycle triggers.`});
    }
    const assignment=dynamicAssignment(resolvedFunction(source,ctx.source_function_bindings));
    if(assignment){
      contract.dynamic_assignment={...assignment,target_status:exists?'callable_unproven':'missing'};
      if(exists){
        let proof;
        try{proof=declaredStateAssignment(ctx,src,methods,name,target);}
        catch(_){proof={contract:'source_internal_declared_state_assignment_v1',status:'unproven',
          arbitrary_key_semantics_proven:false,refusals:['scoped_assignment_analysis_unavailable']};}
        contract.dynamic_assignment.scoped_proof=proof;
        if(proof.status==='proven_for_source_internal_calls'){
          contract.dynamic_assignment.target_status=proof.status;
          contract.status=proof.status;
          continue;
        }
        contract.status='callable_semantics_unproven';
        ctx.findings.push({code:'source_dynamic_assignment_unproven',location:`script.methods.${name}`,
          message:'Dynamic setter is unproven even under the source-internal declared-state contract: '+proof.refusals.join(', ')+'. Do not waive unknown calls or claim arbitrary public-key equivalence.',
          details:proof});
        continue;
      }
    }
    if(exists)continue;
    ctx.findings.push({code:'source_method_interface_not_landed',location:`script.methods.${name}`,
      message:`Source method ${name} has no proven callable method on the exported San parent.`});
    const event=forwarding.get(name);
    if(!legacy&&!target&&event?.missing){
      contract.restore_eligible=true;
      contract.proof='closed_two_argument_source_emit_forwarding_graph_no_target_triggers';
      if(ctx.input.repair){additions.push(event.text);eventAdditions++;ctx.pending_event_forwarders.set(name,event.node);}
      continue;
    }
    // Never overwrite an existing option or restore an internally used method
    // whose new call timing/effects cannot be established here.
    if(legacy||target||a.count||b.count||a.uncertain||b.uncertain||reserved.has(name))continue;
    let text;try{text=restore(source,ctx,src,methods);}catch(e){contract.refusal=e.message;continue;}
    contract.restore_eligible=true;
    if(ctx.input.repair){additions.push(text);ordinaryAdditions++;}
  }
  if(additions.length){
    const last=ctx.parent.properties.at(-1),position=last?last.end:ctx.parent.start+1;
    ctx.edit(ctx.offset+position,ctx.offset+position,(last?',':'')+'\n'+additions.join(',\n')+'\n');
    if(ordinaryAdditions)ctx.changes.push('restored_source_unreferenced_method_interfaces');
    if(eventAdditions)ctx.changes.push('restored_source_event_forwarding_interfaces');
  }
};

// Shared recognition only, not an implementation of arbitrary instance writes.
module.exports.inspectDynamicAssignment = dynamicAssignment;
