// Vue Options methods are bound once per instance, unlike native San methods.
// Repair existing, complete matching methods; do not synthesize method bodies,
// export wrappers, proxies or a second component/runtime implementation.
export function sourceMethodReceiverPlan(source, code, require) {
  const empty=()=>({edits:[],findings:[]})
  const {parse} = require('@vue/compiler-sfc'), parser = require('@babel/parser'),
    t = require('@babel/types'), traverse = require('@babel/traverse').default,
    h = require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf, key} = require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
    {normalize} = require('./migration_pipeline/utils/source_parent_watch_semantics.cjs')
  const reserved = new Set(['data','watch','fire','on','un','ref','dispatch','constructor',
    '__proto__','prototype','compiled','inited','attached','detached','disposed','initData',
    '_update','_toPhase','el','owner','parentComponent','children','lifeCycle','scope','source'])
  const globals = new Set(['undefined','NaN','Infinity','Math','Date','Number','String','Boolean',
    'Object','Array','JSON','Promise','setTimeout','clearTimeout','setInterval','clearInterval',
    'console','localStorage','window','document','Blob','URL','Notification','Event',
    'Error','TypeError','confirm','alert','prompt'])
  const own = (n, name) => t.isMemberExpression(n) && !n.computed
    && t.isThisExpression(n.object) && t.isIdentifier(n.property, {name})
  const tree = method => t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(method, true)]))]))
  function closed(method) {
    let valid = true
    traverse(tree(method), {ReferencedIdentifier(p) {
      if (!p.scope.getBinding(p.node.name) && !globals.has(p.node.name)) valid = false
    }})
    return valid
  }
  function normalized(method, fields, isSource, name) {
    const ast = tree(normalize(method, fields))
    ast.program.body[0].expression.properties[0].key = t.identifier(name)
    if (isSource) traverse(ast, {MemberExpression(p) {
      if (own(p.node, '$el')) p.node.property = t.identifier('el')
      if (own(p.node, '$emit') && p.parentPath.isCallExpression()) p.node.property = t.identifier('fire')
    }})
    return ast.program.body[0].expression.properties[0]
  }
  try {
    const a = parse(source), b = parse(code), edits = [], findings=[]
    if (a.errors.length || b.errors.length || !a.descriptor.script || !b.descriptor.script
      || a.descriptor.scriptSetup || b.descriptor.scriptSetup) return empty()
    const sa = parser.parse(a.descriptor.script.content, {sourceType:'unambiguous'}),
      ta = parser.parse(b.descriptor.script.content, {sourceType:'unambiguous'}),
      queue = [[h.sourceParent(sa), parentOf(ta),'parent']], seen = new Set(), base = b.descriptor.script.loc.start.offset
    const artifact=code.includes('__sourceOwners_')?require('./migration_pipeline/utils/owners/artifact.cjs').inspect(source,code):null
    for (const ast of [sa, ta]) traverse(ast, {Program(p) {
      if ([...globals].some(name => p.scope.hasOwnBinding(name))) throw Error('shadowed_native_namespace')
    }})
    for (const [s, d, route] of queue) {
      if (!h.safe(s) || !h.safe(d) || seen.has(d)) return empty()
      seen.add(d)
      if (['mixins','extends','setup'].some(name => h.one(s,name) || h.one(d,name))) continue
      const methods = h.one(s,'methods')?.value, fields = h.declared(s,true), names = []
      for (const getter of h.one(s,'computed')?.value?.properties ?? []) fields.add(key(getter))
      if (methods && !h.safe(methods)) continue
      // Internal receiver-free reads require binding. Ordinary this.method()
      // calls and template event handlers already carry a San receiver; do not
      // add method assignments to unrelated, previously proved artifacts.
      const required=new Set(),ownerTree=t.file(t.program([t.expressionStatement(t.cloneNode(s,true))]))
      traverse(ownerTree,{MemberExpression(p){
        if(p.node.computed||!t.isThisExpression(p.node.object)||!t.isIdentifier(p.node.property))return
        const parent=p.parentPath
        if(parent.isCallExpression()&&parent.node.callee===p.node
          ||parent.isAssignmentExpression()&&parent.node.left===p.node
          ||parent.isUpdateExpression()||parent.isUnaryExpression({operator:'delete'}))return
        if(h.one(methods,p.node.property.name))required.add(p.node.property.name)
      }})
      for (const method of methods?.properties ?? []) {
        const name = key(method), targetName = name === 'initData' ? 'initDataImpl' : name,
          target = h.one(d,targetName)
        if (!required.has(name)||!/^[A-Za-z_$][\w$]*$/.test(targetName) || reserved.has(targetName) || fields.has(name)
          || !t.isObjectMethod(method) || !t.isObjectMethod(target) || method.kind !== 'method'
          || target.kind !== 'method' || method.generator || target.generator || !closed(method) || !closed(target)) continue
        if (h.same(normalized(method,fields,true,targetName),normalized(target,fields,false,targetName))) names.push(targetName)
      }
      const compiled = h.one(d,'compiled')
      const bound=new Set()
      if(t.isObjectMethod(compiled)&&!compiled.async&&!compiled.generator&&!compiled.params.length){
        // Require a binding-only hook. Extra writes/calls could overwrite the
        // receiver later; their existence is not accepted as this proof.
        let exact=true
        for(const statement of compiled.body.body){
          const expression=statement.expression,left=expression?.left,call=expression?.right
          if(!t.isExpressionStatement(statement)||!t.isAssignmentExpression(expression,{operator:'='})
            ||!t.isMemberExpression(left)||left.computed||!t.isThisExpression(left.object)
            ||!t.isIdentifier(left.property)||!t.isCallExpression(call)||call.arguments.length!==1
            ||!t.isThisExpression(call.arguments[0])||!t.isMemberExpression(call.callee)||call.callee.computed
            ||!t.isIdentifier(call.callee.property,{name:'bind'})||!own(call.callee.object,left.property.name)){
            exact=false;break
          }
          bound.add(left.property.name)
        }
        if(!exact)bound.clear()
      }
      const ownedBindings=new Set(artifact?.landed?artifact.owner_contracts.find(owner=>owner.path===route)?.source_bound_methods:[])
      for(const name of names)if(!bound.has(name)&&!ownedBindings.has(name))findings.push({code:'source_method_receiver_not_bound',
        severity:'error',component_path:route,method:name,
        message:'Source passes this method as a receiver-free callback; native San must retain one stable component-bound function.'})
      if (names.length && !compiled) {
        const body = names.map(name => `this.${name}=this.${name}.bind(this);`).join('')
        edits.push({start:base+d.start+1,end:base+d.start+1,
          replacement:`compiled(){${body}},`,rule:'source_native_method_receivers_v1'})
      } else if (compiled) {
        // An existing user/model hook is not overwritten or prefixed. Reentry
        // sees the already physical binding; it does not rebind each attach.
        if (!t.isObjectMethod(compiled) || compiled.async || compiled.params.length) continue
      }
      const registry = h.one(s,'components')?.value
      if (registry && !h.safe(registry)) return empty()
      for (const item of registry?.properties ?? []) {
        const tag = key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),
          left = h.registered(sa,s,tag,false), right = h.registered(ta,d,tag,true)
        if (!left || !right) return empty()
        queue.push([left.object,right.object,route+'.components.'+tag])
      }
    }
    return {edits,findings}
  } catch { return empty() }
}

export function sourceMethodReceiverEdits(source,code,require){
  return sourceMethodReceiverPlan(source,code,require).edits
}
