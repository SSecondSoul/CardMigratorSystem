'use strict';
// Source-owned primitive watch registration probe, not production admission.
// Existing business method bodies are retained; no component-name branches.
function primitiveWatchPlan(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,
    {one,safe,sourceParent,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),{createHash}=require('crypto')
  const none=reason=>({eligible:false,edits:[],proofs:[],reason,production_admission:false})
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||n.property.name===name)
  const method=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator&&!n.body.directives?.length
  const plain=k=>typeof k==='string'&&/^[A-Za-z_$][\w$]*$/.test(k)&&!['__proto__','constructor','prototype','data','watch','fire'].includes(k)
  const primitive=n=>t.isBooleanLiteral(n)||t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isNullLiteral(n)
  const print=n=>generate(clean(n),{compact:true,comments:false,jsescOption:{quotes:'single'}}).code
  const walk=(n,fn)=>{if(!n||typeof n!=='object')return;if(Array.isArray(n)){n.forEach(x=>walk(x,fn));return}fn(n);for(const k of t.VISITOR_KEYS[n.type]??[])walk(n[k],fn)}
  try{
    const a=parse(source),b=parse(code),s=a.descriptor,d=b.descriptor
    if(a.errors.length||b.errors.length||!s.script||!d.script||s.scriptSetup||d.scriptSetup)return none('sfc_shape')
    const sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.script.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta)
    if(!safe(sr)||!safe(tr)||['mixins','extends','setup','beforeCreate','created','errorCaptured'].some(k=>one(sr,k)))return none('source_owner_phase')
    const watch=one(sr,'watch')?.value,methods=one(sr,'methods')?.value,factory=one(sr,'data')
    if(!safe(watch)||!safe(methods)||!method(factory)||factory.params.length||factory.body.body.length!==1
      ||!t.isReturnStatement(factory.body.body[0])||!safe(factory.body.body[0].argument))return none('source_watch_or_data')
    const initial=factory.body.body[0].argument,fields=new Set(initial.properties.map(key)),rows=[]
    if([...fields].some(k=>!plain(k)))return none('source_field_namespace')
    for(const handler of watch.properties){
      const field=key(handler)
      if(!plain(field)||!fields.has(field)||!primitive(one(initial,field)?.value)||!method(handler)
        ||handler.params.length>2||!handler.params.every(t.isIdentifier)||new Set(handler.params.map(p=>p.name)).size!==handler.params.length)
        return none('source_watch_not_primitive_default')
      if(handler.body.body.some(n=>!t.isExpressionStatement(n)||!t.isCallExpression(n.expression)||!own(n.expression.callee)))return none('source_callback_flow')
      rows.push({field,handler})
    }
    if(!rows.length||rows.length>8)return none('source_group_size')
    const watched=new Set(rows.map(r=>r.field)),sourceWriters=new Map(),targetWriters=new Map()
    if(one(methods,'watch')||rows.some(r=>one(methods,r.field)||one(one(sr,'computed')?.value,r.field)
      ||one(one(sr,'props')?.value,r.field)||one(one(tr,'computed')?.value,r.field)))return none('watched_namespace_collision')
    const primitiveValue=n=>primitive(n)||own(n)&&watched.has(n.property.name)
      ||t.isUnaryExpression(n)&&['!','typeof'].includes(n.operator)
      ||t.isBinaryExpression(n)||t.isConditionalExpression(n)&&primitiveValue(n.consequent)&&primitiveValue(n.alternate)
      ||t.isLogicalExpression(n)&&primitiveValue(n.left)&&primitiveValue(n.right)
    let unsafe=null
    for(const tree of [sa,ta])traverse(tree,{
      Scope(p){if(['Promise','Object','Date'].some(n=>p.scope.hasOwnBinding(n)))unsafe='native_shadow'},
      AssignmentExpression(p){let root=p.node.left;while(t.isMemberExpression(root))root=root.object
        if(t.isIdentifier(root)&&['Promise','Object','Date','window','globalThis','self','san'].includes(root.name))unsafe='native_mutation'},
      MemberExpression(p){if(own(p.node)&&['$parent','$root','$refs','$options'].includes(p.node.property.name))unsafe='source_instance_reflection'}
    })
    let binding;traverse(ta,{Program(p){binding=p.scope.getBinding('san');if(p.scope.getBinding('require')||p.scope.getBinding('module'))unsafe='runtime_binding'}})
    const runtime=binding?.path.node.init
    if(!binding?.constant||binding.kind!=='const'||!t.isCallExpression(runtime)||!t.isIdentifier(runtime.callee,{name:'require'})
      ||runtime.arguments.length!==1||!t.isStringLiteral(runtime.arguments[0],{value:'san'}))return none('native_san_binding')
    if(unsafe)return none(unsafe)
    if(one(tr,'fire')||one(sr,'fire')||one(methods,'fire'))return none('emitter_namespace')
    traverse(sa,{
      ReferencedIdentifier(p){if(p.node.start>=sr.start&&p.node.end<=sr.end&&!p.scope.getBinding(p.node.name)
        &&['eval','Function','Reflect','document','window','globalThis','self'].includes(p.node.name))unsafe='source_opaque_instance_discovery'},
      MemberExpression(p){if(p.node.start>=sr.start&&p.node.end<=sr.end&&!p.node.computed
        &&['constructor','prototype','__proto__','__vueParentComponent','__vue__','__vue_app__','$parent','$root'].includes(p.node.property.name))unsafe='source_instance_reflection'},
      ThisExpression(p){if(p.node.start<sr.start||p.node.end>sr.end)return
        if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node||p.parent.computed
          ||['constructor','__proto__','$parent','$root','$refs','$options'].includes(p.parent.property.name))unsafe='source_instance_escape'},
      AssignmentExpression(p){const n=p.node
        if(n.start<sr.start||n.end>sr.end||!own(n.left)||!watched.has(n.left.property.name))return
        const owner=p.getFunctionParent()?.node
        if(!methods.properties.includes(owner))unsafe='source_phase_writer'},
      UpdateExpression(p){if(p.node.start>=sr.start&&p.node.end<=sr.end&&own(p.node.argument)&&watched.has(p.node.argument.property.name))unsafe='source_update_writer'},
      UnaryExpression(p){if(p.node.start>=sr.start&&p.node.end<=sr.end&&p.node.operator==='delete'&&own(p.node.argument)&&watched.has(p.node.argument.property.name))unsafe='source_delete_writer'}
    })
    traverse(ta,{MemberExpression(p){const n=p.node
      if(n.start<tr.start||n.end>tr.end||!own(n,'data'))return
      const member=p.parentPath,call=member.parentPath
      if(!member.isMemberExpression()||member.node.object!==n||member.node.computed
        ||!['get','set'].includes(member.node.property.name)||!call.isCallExpression()||call.node.callee!==member.node)
        unsafe='target_data_store_escape'
    }})
    if(unsafe)return none(unsafe)
    // Only representation changes that are valid at the full matched position.
    function canonical(n,target=false){
      if(!n||typeof n!=='object')return n
      if(Array.isArray(n))return n.map(x=>canonical(x,target))
      if(target&&t.isCallExpression(n)&&!n.optional&&t.isMemberExpression(n.callee)&&!n.callee.computed&&own(n.callee.object,'data')){
        const [name,value]=n.arguments
        if(t.isStringLiteral(name)&&fields.has(name.value)){
          const member=t.memberExpression(t.thisExpression(),t.identifier(name.value))
          if(n.callee.property.name==='get'&&n.arguments.length===1)return member
          if(n.callee.property.name==='set'&&n.arguments.length===2)return t.assignmentExpression('=',member,canonical(value,target))
        }
      }
      if(target&&own(n,'fire'))return t.memberExpression(t.thisExpression(),t.identifier('$emit'))
      if(t.isUnaryExpression(n,{operator:'!'})&&(t.isBooleanLiteral(n.argument)||t.isNumericLiteral(n.argument)))return t.booleanLiteral(!n.argument.value)
      const out=t.cloneNode(n,false)
      for(const k of t.VISITOR_KEYS[n.type]??[])out[k]=canonical(n[k],target)
      if(t.isIfStatement(out))for(const part of ['consequent','alternate']){
        const node=out[part]
        if(t.isBlockStatement(node)&&node.body.length===1&&t.isExpressionStatement(node.body[0]))out[part]=node.body[0]
      }
      if(t.isBinaryExpression(out)&&['==','!='].includes(out.operator)
        &&(t.isUnaryExpression(out.left,{operator:'typeof'})&&t.isStringLiteral(out.right)
          ||t.isUnaryExpression(out.right,{operator:'typeof'})&&t.isStringLiteral(out.left)))out.operator+='='
      return out
    }
    const same=(x,y)=>print(canonical(x))===print(canonical(y,true))
    for(const m of methods.properties)if(method(m))walk(m.body,n=>{
      const left=t.isAssignmentExpression(n)?n.left:t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})?n.argument:null
      if(left&&t.isMemberExpression(left)&&t.isThisExpression(left.object)){
        if(left.computed){unsafe='source_dynamic_writer';return}
        if(watched.has(left.property.name)){
          if(!t.isAssignmentExpression(n,{operator:'='})||!primitiveValue(n.right))unsafe='source_nonprimitive_write'
          sourceWriters.set(key(m),m)
        }
      }
    })
    for(const p of tr.properties)if(method(p)&&!['initData','watch'].includes(key(p)))walk(p.body,n=>{
      if(!t.isCallExpression(n)||!t.isMemberExpression(n.callee)||n.callee.computed||!own(n.callee.object,'data')||n.callee.property.name!=='set')return
      if(!t.isStringLiteral(n.arguments[0])){unsafe='target_dynamic_writer';return}
      if(watched.has(n.arguments[0].value))targetWriters.set(key(p),p)
    })
    if(unsafe)return none(unsafe)
    if([...sourceWriters].some(([name,m])=>!targetWriters.has(name)||!same(m,targetWriters.get(name)))
      ||[...targetWriters.keys()].some(name=>!sourceWriters.has(name)))return none('watched_writer_body_changed')
    const targetFactory=one(tr,'initData')
    if(!method(targetFactory)||targetFactory.body.body.length!==1||!t.isReturnStatement(targetFactory.body.body[0])
      ||!safe(targetFactory.body.body[0].argument)||rows.some(r=>!same(one(initial,r.field)?.value,one(targetFactory.body.body[0].argument,r.field)?.value)))
      return none('watched_initial_value_changed')
    // Match every transitive callback method before relocating registration.
    // This proves body preservation, not arbitrary exception/render equivalence.
    const effectMethods=new Set(),active=new Set()
    const inspect=fn=>{
      walk(fn.body,n=>{
        if(t.isReturnStatement(n)&&fn===rows.find(r=>r.handler===fn)?.handler)unsafe='callback_return_policy'
        if(!t.isCallExpression(n)||!own(n.callee))return
        const name=n.callee.property.name
        if(name==='$emit')return
        if(active.has(name)){unsafe='recursive_callback_effect';return}
        if(effectMethods.has(name))return
        const sm=one(methods,name),tm=one(tr,name)
        if(!method(sm)||!method(tm)||!same(sm,tm)){unsafe='callback_method_changed:'+name;return}
        active.add(name);effectMethods.add(name);inspect(sm);active.delete(name)
      })
    }
    rows.forEach(r=>inspect(r.handler));if(unsafe)return none(unsafe)
    if([...effectMethods].some(name=>sourceWriters.has(name)))return none('watch_effect_reenters_watched_state')
    const ignored=one(tr,'watch'),init=one(tr,'inited'),disposed=one(tr,'disposed')
    if(!method(ignored)||ignored.params.length||init&&(!method(init)||init.params.length||init.body.body.length)
      ||disposed&&(!method(disposed)||disposed.params.length))return none('target_registration_owner_or_phase')
    const matched=[]
    for(const st of ignored.body.body){
      const call=st.expression,field=call?.arguments?.[0]?.value,row=rows.find(r=>r.field===field),callback=call?.arguments?.[1],options=call?.arguments?.[2]
      if(!t.isExpressionStatement(st)||!t.isCallExpression(call)||!own(call.callee,'watch')||call.optional
        ||!row||![2,3].includes(call.arguments.length)||!t.isArrowFunctionExpression(callback)||callback.async
        ||!t.isBlockStatement(callback.body)||callback.params.length!==row.handler.params.length
        ||!callback.params.every((p,i)=>t.isIdentifier(p)&&p.name===row.handler.params[i].name))return none('target_callback_shape')
      if(options&&(!safe(options)||options.properties.some(p=>key(p)!=='immediate'
        ||print(canonical(p.value))!=='false')))return none('target_watch_options')
      if(!same(row.handler.body,callback.body))return none('target_callback_body_changed')
      matched.push({field,callback})
    }
    if(matched.length!==rows.length||new Set(matched.map(r=>r.field)).size!==rows.length)return none('incomplete_group')
    walk(tr,n=>{if(own(n,'watch')&&!(n.start>=ignored.start&&n.end<=ignored.end))unsafe='another_watch_reference'
      if(t.isMemberExpression(n)&&t.isThisExpression(n.object)&&n.computed)unsafe='target_dynamic_instance'})
    if(unsafe)return none(unsafe)
    const mark='__sourcePrimitiveWatch_'+createHash('sha256').update(source).digest('hex').slice(0,12)
    if(source.includes(mark)||code.includes(mark))return none('private_marker_collision')
    const body=`{let alive=true,waiting=false,cursor=0;const queue=[],pending=[],previous=[${rows.map(r=>`this.data.get(${JSON.stringify(r.field)})`).join(',')}];
const handlers=[${rows.map(r=>{const fn=matched.find(m=>m.field===r.field).callback;return d.script.content.slice(fn.start,fn.end)}).join(',')}];
const fields=${JSON.stringify(rows.map(r=>r.field))};
const reset=()=>{queue.length=0;pending.length=0;cursor=0;waiting=false};
const flush=()=>{if(!alive){reset();return}try{for(cursor=0;cursor<queue.length;cursor++){if(!alive)break;const index=queue[cursor];pending[index]=false;const value=this.data.get(fields[index]);if(!Object.is(value,previous[index])){handlers[index](value,previous[index]);previous[index]=value}}}finally{reset()}};
const enqueue=index=>{if(!alive||pending[index])return;pending[index]=true;queue.push(index);if(!waiting){waiting=true;Promise.resolve().then(flush)}};
this.${mark}=()=>{alive=false;reset()};${rows.map((r,i)=>`this.watch(${JSON.stringify(r.field)},()=>enqueue(${i}));`).join('')}}`
    const edits=[],base=d.script.loc.start.offset,removeProperty=p=>{
      const i=tr.properties.indexOf(p),before=tr.properties[i-1],after=tr.properties[i+1]
      if(after&&/^\s*,\s*$/.test(d.script.content.slice(p.end,after.start)))return {start:base+p.start,end:base+after.start,replacement:''}
      if(before&&/^\s*,\s*$/.test(d.script.content.slice(before.end,p.start)))return {start:base+before.end,end:base+p.end,replacement:''}
      throw Error('property_separator')
    }
    edits.push({...removeProperty(ignored),rule:'source_primitive_watch_registration_v43'})
    if(init)edits.push({start:base+init.body.start,end:base+init.body.end,replacement:body,rule:'source_primitive_watch_registration_v43'})
    else edits.push({start:base+tr.start+1,end:base+tr.start+1,replacement:'inited()'+body+',',rule:'source_primitive_watch_registration_v43'})
    const cleanup=`this.${mark}();`
    if(disposed)edits.push({start:base+disposed.body.start+1,end:base+disposed.body.start+1,replacement:cleanup,rule:'source_primitive_watch_registration_v43'})
    else edits.push({start:base+tr.start+1,end:base+tr.start+1,replacement:'disposed(){'+cleanup+'},',rule:'source_primitive_watch_registration_v43'})
    return {eligible:true,edits,production_admission:false,proofs:[{fields:rows.map(r=>r.field),effect_methods:[...effectMethods],
      source_internal_primitive_writers_proven:true,callback_bodies_preserved:true,
      scheduling:'same_instance_enqueue_fifo_latest_primitive_value_previous_successful_value',
      source_error_render_abort_equivalence_proven:false,arbitrary_external_public_values_proven:false}]}
  }catch(e){return none(e.message)}
}

exports.primitiveWatchPlan=primitiveWatchPlan;
