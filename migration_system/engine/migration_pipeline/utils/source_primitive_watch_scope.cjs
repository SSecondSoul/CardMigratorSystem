'use strict';
// Admission prerequisites only. No production switch, rule dispatch or repair.
// A Source-only dependency union cannot certify a Target with extra readers.
const {automaticPrimitivePlan}=require('./source_primitive_watch_automatic.cjs');

function primitiveOwnerScope(source,code,require){
  const none=reason=>({eligible:false,reason,production_admission:false})
  try{
    const primitive=automaticPrimitivePlan(source,code,require)
    if(!primitive.eligible)return none(primitive.reason)
    const {parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),
      t=require('@babel/types'),traverse=require('@babel/traverse').default,
      {one,safe,sourceParent,registered,declared}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
      {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
    const a=parse(source).descriptor,b=parse(code).descriptor,
      sa=parser.parse(a.script.content,{sourceType:'unambiguous'}),ta=parser.parse(b.script.content,{sourceType:'unambiguous'}),
      sr=sourceParent(sa),tr=parentOf(ta)
    if(!a.template||!b.template)return none('owner_outer_template_required')
    const runtimeNatives=new Set(['Array','Map','Set','WeakMap','JSON','Object','Promise'])
    for(const tree of [sa,ta])traverse(tree,{
      Scope(p){if([...runtimeNatives].some(name=>p.scope.hasOwnBinding(name)))throw Error('observer_runtime_native_shadow')},
      AssignmentExpression(p){let node=p.node.left;while(t.isMemberExpression(node))node=node.object
        if(t.isIdentifier(node)&&runtimeNatives.has(node.name))throw Error('observer_runtime_native_mutation')},
      UpdateExpression(p){let node=p.node.argument;while(t.isMemberExpression(node))node=node.object
        if(t.isIdentifier(node)&&runtimeNatives.has(node.name))throw Error('observer_runtime_native_mutation')},
      CallExpression(p){const n=p.node
        if(!t.isMemberExpression(n.callee)||n.callee.computed||!t.isIdentifier(n.callee.object,{name:'Object'}))return
        if(['defineProperty','defineProperties','setPrototypeOf','getPrototypeOf'].includes(n.callee.property.name))throw Error('observer_runtime_reflection_unproven')
        if(n.callee.property.name==='assign'&&n.arguments.some(a=>t.isIdentifier(a)&&runtimeNatives.has(a.name)))throw Error('observer_runtime_native_mutation')
      }
    })
    traverse(sa,{
      ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)&&['document','window','globalThis','self','MutationObserver',
        'ResizeObserver','IntersectionObserver','WeakRef','FinalizationRegistry','eval','Function','Reflect','Proxy'].includes(p.node.name))
        throw Error('source_external_render_observer_unproven')},
      ImportDeclaration(){throw Error('source_external_module_observer_unproven')}
    })
    const nativeSourcePhases=['beforeCreate','created','beforeMount','beforeUpdate','updated','beforeUnmount','unmounted','activated','deactivated','errorCaptured','renderTracked','renderTriggered','serverPrefetch'],
      nativeTargetPhases=['beforeCompile','compiled','beforeInit','inited','beforeCreate','created','beforeAttach','attached','beforeUpdate','updated','beforeDetach','detached','beforeDispose','disposed','error']
    if(nativeSourcePhases.some(name=>name!=='beforeUnmount'&&one(sr,name)))return none('source_parent_phase_observer_unproven')
    if(nativeTargetPhases.some(name=>!['inited','attached','disposed'].includes(name)&&one(tr,name)))return none('target_parent_phase_observer_unproven')
    const owners=[{source:sr,target:tr}],seen=new Set()
    for(let index=0;index<owners.length;index++){
      const owner=owners[index]
      if(seen.has(owner.source))continue
      seen.add(owner.source)
      if(index&&(one(owner.source,'watch')||one(owner.target,'watch')||one(owner.source,'mounted')
        ||nativeSourcePhases.some(name=>one(owner.source,name))||nativeTargetPhases.some(name=>one(owner.target,name))))
        return none('child_observer_or_phase_unproven')
      const registry=one(owner.source,'components')?.value
      if(!registry)continue
      if(!safe(registry))return none('source_registry_unproven')
      for(const p of registry.properties){
        const name=key(p)?.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
        const left=registered(sa,owner.source,name,false),right=registered(ta,owner.target,name,true)
        if(!left||!right)return none('registered_child_owner_unproven')
        owners.push({source:left.object,target:right.object})
      }
    }
    const nativeFunctions=new Set(['Number','String','Boolean','Date','Error','TypeError','parseInt','parseFloat','isFinite','isNaN',
      'setTimeout','clearTimeout','setInterval','clearInterval'])
    traverse(sa,{
      ReferencedIdentifier(p){
        const owner=owners.find(row=>p.node.start>=row.source.start&&p.node.end<=row.source.end)
        if(!owner)return
        const binding=p.scope.getBinding(p.node.name),registry=one(owner.source,'components')?.value
        if(binding&&(binding.identifier.start<owner.source.start||binding.identifier.end>owner.source.end)
          &&!(registry?.properties??[]).some(row=>row.value===p.node))throw Error('source_outer_closure_observer_unproven')
      },
      CallExpression(p){
        const n=p.node
        if(!t.isIdentifier(n.callee))return
        const binding=p.scope.getBinding(n.callee.name)
        if(nativeFunctions.has(n.callee.name)&&!binding)return
        const fn=binding?.scope.path,parent=fn?.parentPath
        const resolver=binding?.kind==='param'&&(fn?.isArrowFunctionExpression()||fn?.isFunctionExpression())
          &&parent?.isNewExpression()&&t.isIdentifier(parent.node.callee,{name:'Promise'})
          &&fn.node.params.indexOf(binding.identifier)>=0&&fn.node.params.indexOf(binding.identifier)<2
        if(!resolver)throw Error('source_opaque_function_call_unproven')
      }
    })
    const si=one(sr,'data')?.body.body?.[0]?.argument,ti=one(tr,'initData')?.body.body?.[0]?.argument
    if(!safe(si)||!safe(ti))return none('ordinary_root_data_required')
    const sourceFields=declared(sr,true),targetFields=declared(tr,false),usedComputed=new Set(primitive.dependencies.used_computed),
      directReads=new Set(),conditionFields=new Set(),denied=new Set(['constructor','prototype','__proto__','$data','$props','$parent','$root','$refs','$options'])
    const boolean=n=>t.isBooleanLiteral(n)?n.value:t.isUnaryExpression(n,{operator:'!'})
      &&(t.isNumericLiteral(n.argument)||t.isBooleanLiteral(n.argument))?!n.argument.value:undefined
    const jsonValue=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)||boolean(n)!==undefined
      ||t.isUnaryExpression(n)&&['+','-'].includes(n.operator)&&t.isNumericLiteral(n.argument)
      ||t.isArrayExpression(n)&&n.elements.every(v=>v&&jsonValue(v))
      ||safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&!p.computed&&!['__proto__','constructor','prototype'].includes(key(p))&&jsonValue(p.value))
    if(!jsonValue(si)||!jsonValue(ti))return none('ordinary_json_root_factory_required')
    const parseExpr=raw=>parser.parseExpression(raw)
    function read(raw,locals){
      const ast=parseExpr(raw),file=t.file(t.program([t.expressionStatement(ast)]))
      traverse(file,{
        CallExpression(){throw Error('target_render_call_requires_independent_read_proof')},
        ThisExpression(){throw Error('target_template_instance_reader')},
        AssignmentExpression(){throw Error('target_template_write')},
        UpdateExpression(){throw Error('target_template_write')},
        MemberExpression(p){if(p.node.optional||!p.node.computed&&denied.has(p.node.property.name)
          ||p.node.computed&&t.isStringLiteral(p.node.property)&&denied.has(p.node.property.value))throw Error('target_render_reflection')},
        ReferencedIdentifier(p){const name=p.node.name
          if(p.scope.getBinding(name)||locals.has(name)||['undefined','NaN','Infinity'].includes(name))return
          if(denied.has(name)||!targetFields.has(name)&&!usedComputed.has(name))throw Error('unknown_target_render_root:'+name)
          directReads.add(name)
        }
      })
    }
    function interpolations(text,locals){
      // Do not accept prefix-parsed or unterminated interpolation spellings.
      let at=0
      while(at<text.length){
        const m=/\{(?:\{|=)/g;m.lastIndex=at;const match=m.exec(text)
        if(!match)break
        const endToken=match[0]==='{{'?' }}'.trim():'=}',start=match.index+2
        let quote=null,depth=0,end=-1
        for(let i=start;i<text.length;i++){
          const c=text[i]
          if(quote){if(c==='\\'){i++;continue}if(c===quote)quote=null;continue}
          if(c==='"'||c==="'"){quote=c;continue}
          if(!depth&&text.startsWith(endToken,i)){end=i;break}
          if('([{'.includes(c))depth++
          else if(')]}'.includes(c)){if(--depth<0)throw Error('target_interpolation_balance')}
        }
        if(end<0||quote||depth)throw Error('target_interpolation_incomplete')
        read(text.slice(start,end),locals);at=end+2
      }
    }
    function totalCondition(raw){
      const node=parseExpr(raw)
      const allowed=n=>{
        if(t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n))return true
        if(t.isIdentifier(n)){
          if(denied.has(n.name)||!sourceFields.has(n.name)||!targetFields.has(n.name)||usedComputed.has(n.name))return false
          const left=one(si,n.name)?.value,right=one(ti,n.name)?.value
          if(t.isBooleanLiteral(left)?boolean(left)!==boolean(right):!t.isStringLiteral(left)||!t.isStringLiteral(right,{value:left.value}))return false
          conditionFields.add(n.name);return true
        }
        if(t.isUnaryExpression(n)&&['!','+','-','typeof'].includes(n.operator))return allowed(n.argument)
        if(t.isBinaryExpression(n)&&['+','-','*','/','%','==','!=','===','!==','<','>','<=','>='].includes(n.operator))return allowed(n.left)&&allowed(n.right)
        if(t.isLogicalExpression(n)&&['&&','||','??'].includes(n.operator))return allowed(n.left)&&allowed(n.right)
        if(t.isConditionalExpression(n))return allowed(n.test)&&allowed(n.consequent)&&allowed(n.alternate)
        return false
      }
      if(!allowed(node))throw Error('condition_totality_unproven')
    }
    const errors=[],template=dom.parse(b.template.content,{onError:e=>errors.push(e)})
    if(errors.length)return none('target_template_parse')
    function visit(node,locals,underLoop){
      if(node.type===5){read(node.content.content,locals);return}
      if(node.type!==1){for(const child of node.children??[])visit(child,locals,underLoop);return}
      if(node.props.some(p=>p.type!==6))throw Error('unlanded_vue_or_custom_directive')
      if(node.tag==='input'&&node.props.some(p=>p.name==='type'&&p.value?.content==='checkbox')
        &&node.props.some(p=>p.value?.content.includes('{=')))throw Error('native_array_model_write_representation_unproven')
      const loop=node.props.find(p=>p.name==='s-for'),condition=node.props.find(p=>['s-if','s-elif'].includes(p.name)),inner=new Set(locals)
      if(loop){
        const m=/^\s*([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s+in\s+([\s\S]+?)(?:\s+trackby\s+([\s\S]+))?$/.exec(loop.value?.content??'')
        if(!m||m[1]===m[2])throw Error('target_loop_scope')
        read(m[3],locals);inner.add(m[1]);if(m[2])inner.add(m[2]);if(m[4])read(m[4],inner)
      }
      if(condition){if(underLoop||loop)throw Error('loop_condition_totality_unproven');totalCondition(condition.value?.content??'')}
      for(const p of node.props){
        if(p.name.startsWith('on-')||['s-for','s-else'].includes(p.name))continue
        if(['s-if','s-elif'].includes(p.name))read(p.value?.content??'',inner)
        else if(p.name.startsWith('s-'))throw Error('target_directive_read_scope_unproven')
        else if(p.value)interpolations(p.value.content,inner)
      }
      for(const child of node.children??[])visit(child,inner,underLoop||!!loop)
    }
    visit(template,new Set(),false)
    // Source computed roots have independently matched readonly getter bodies;
    // compare their expanded dependency set, not just their option names.
    const sourceDirectExpected=new Set(primitive.dependencies.render_fields)
    const computedRead=usedComputed.size===0||[...usedComputed].every(name=>directReads.has(name))
    const actualPlain=new Set([...directReads].filter(name=>!usedComputed.has(name)))
    if(!computedRead||[...actualPlain].some(name=>!sourceDirectExpected.has(name)))return none('target_extra_render_dependency')
    // Unconditional Source base reads can arise from a getter rather than a
    // direct template expression. Requiring equality of both sets would reject
    // legitimate getters, so calculate each getter's closed static base reads.
    const expanded=new Set(actualPlain),sourceComputed=one(sr,'computed')?.value
    const expand=name=>{
      const fn=one(sourceComputed,name)
      if(!fn)throw Error('source_computed_read_scope')
      traverse(t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(fn,true)]))])),{
        MemberExpression(p){if(t.isThisExpression(p.node.object)&&!p.node.computed){
          const name=p.node.property.name
          if(sourceFields.has(name))expanded.add(name)
          else if(one(sourceComputed,name)){if(!expanded.has(name)){expanded.add(name);expand(name)}}
          else throw Error('source_getter_transitive_method_read_unproven')
        }}
      })
    }
    for(const name of usedComputed){expanded.add(name);expand(name)}
    if(JSON.stringify([...expanded].sort())!==JSON.stringify([...sourceDirectExpected].sort()))return none('source_target_render_root_mismatch')
    const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)
    const inDomain=(n,field,target)=>{
      const type=one(si,field)?.value
      if(t.isBooleanLiteral(type)&&t.isUnaryExpression(n,{operator:'!'}))return true
      if(t.isBooleanLiteral(type)&&boolean(n)!==undefined||t.isStringLiteral(type)&&t.isStringLiteral(n))return true
      if(!target&&own(n)&&conditionFields.has(n.property.name))return one(si,n.property.name)?.value?.type===type.type
      if(target&&t.isCallExpression(n)&&n.arguments.length===1&&t.isMemberExpression(n.callee)&&!n.callee.computed
        &&n.callee.property.name==='get'&&own(n.callee.object)&&n.callee.object.property.name==='data'&&t.isStringLiteral(n.arguments[0])
        &&conditionFields.has(n.arguments[0].value))return one(si,n.arguments[0].value)?.value?.type===type.type
      return false
    }
    for(const [tree,root,target] of [[sa,sr,false],[ta,tr,true]])traverse(tree,{
      AssignmentExpression(p){const n=p.node;if(n.start<root.start||n.end>root.end)return
        if(!target&&own(n.left)&&conditionFields.has(n.left.property.name)&&(n.operator!=='='||!inDomain(n.right,n.left.property.name,false)))throw Error('condition_writer_domain_unproven')
      },
      UpdateExpression(p){if(!target&&own(p.node.argument)&&conditionFields.has(p.node.argument.property.name))throw Error('condition_writer_domain_unproven')},
      UnaryExpression(p){if(!target&&p.node.operator==='delete'&&own(p.node.argument)&&conditionFields.has(p.node.argument.property.name))throw Error('condition_writer_domain_unproven')},
      CallExpression(p){const n=p.node;if(!target||n.start<root.start||n.end>root.end||!t.isMemberExpression(n.callee)||n.callee.computed
        ||n.callee.property.name!=='set'||!own(n.callee.object)||n.callee.object.property.name!=='data')return
        const field=n.arguments[0]
        if(!t.isStringLiteral(field)||conditionFields.has(field.value)&&(n.arguments.length!==2||!inDomain(n.arguments[1],field.value,true)))throw Error('target_condition_writer_domain_unproven')
      }
    })
    return {eligible:true,production_admission:false,registered_owners_checked:owners.length,
      target_direct_render_roots:[...directReads].sort(),expanded_target_render_roots:[...expanded].sort(),
      source_render_roots:[...sourceDirectExpected].sort(),condition_fields:[...conditionFields].sort(),
      source_target_render_dependency_shape_proven:true,condition_snapshot_totality_for_internal_writers_proven:true,
      child_observers_absent:true,source_callback_and_writer_proofs:primitive.source_callback_and_writer_proofs.map(({scheduling,source_error_render_abort_equivalence_proven,...body})=>body),
      full_arbitrary_public_input_equivalence_proven:false}
  }catch(e){return none(e.message)}
}

exports.primitiveOwnerScope=primitiveOwnerScope;
