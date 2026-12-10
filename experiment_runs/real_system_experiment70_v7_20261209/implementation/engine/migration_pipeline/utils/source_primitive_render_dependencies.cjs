'use strict';
// Source-only dependency shape proof, not a Vue renderer or component compiler.
// A static dependency union is usable for deferred publication only when every
// possibly read root is also unconditionally read by the owning render effect.
function rootRenderDependencies(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),t=require('@babel/types'),
    {one,safe,sourceParent,declared}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const none=reason=>({eligible:false,reason,production_admission:false})
  const union=(...sets)=>new Set(sets.flatMap(s=>[...s])),intersection=(a,b)=>new Set([...a].filter(x=>b.has(x)))
  const empty=()=>({may:new Set(),must:new Set(),continues:true,alwaysContinues:true})
  const eager=(...rows)=>({may:union(...rows.map(r=>r.may)),must:union(...rows.map(r=>r.must)),continues:true,alwaysContinues:true})
  const optional=row=>({...row,must:new Set()})
  const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)
  const nativeGlobals=new Set(['Math','Number','String','Boolean','undefined','NaN','Infinity'])
  const queries=new Set(['filter','map','find','findIndex','some','every','reduce','slice','concat','join','includes','indexOf','toLowerCase','toUpperCase','trim','toString','toFixed'])
  const forbidden=new Set(['constructor','prototype','__proto__','$data','$props','$parent','$root','$refs','$options'])
  try{
    const parsed=parse(source),s=parsed.descriptor
    if(parsed.errors.length||!s.script||s.scriptSetup||!s.template)return none('source_sfc_shape')
    const ast=parser.parse(s.script.content,{sourceType:'unambiguous'}),sr=sourceParent(ast)
    if(!safe(sr)||['mixins','extends','setup','render','directives'].some(n=>one(sr,n)))return none('source_owner_shape')
    const fields=declared(sr,true),computed=one(sr,'computed')?.value??t.objectExpression([]),methods=one(sr,'methods')?.value??t.objectExpression([])
    if(!safe(computed)||!safe(methods))return none('source_callable_options')
    const active=new Set(),usedComputed=new Set(),memo=new Map()
    const callable=fn=>t.isObjectMethod(fn)&&fn.kind==='method'&&!fn.async&&!fn.generator&&fn.params.every(t.isIdentifier)
    function rootRead(name){
      if(forbidden.has(name))throw Error('source_instance_reflection')
      if(fields.has(name))return {may:new Set([name]),must:new Set([name]),continues:true,alwaysContinues:true}
      if(one(computed,name)){usedComputed.add(name);return functionReads(name,true)}
      throw Error('unknown_root_read:'+name)
    }
    function functionReads(name,isGetter){
      const id=(isGetter?'getter:':'method:')+name
      if(memo.has(id))return memo.get(id)
      if(active.has(id))throw Error('recursive_read_graph')
      const fn=one(isGetter?computed:methods,name)
      if(!callable(fn)||isGetter&&fn.params.length)throw Error('source_callable_shape:'+name)
      active.add(id)
      const locals=new Set(fn.params.map(p=>p.name))
      const collect=n=>{if(!n||typeof n!=='object')return
        if(t.isVariableDeclarator(n)&&t.isIdentifier(n.id))locals.add(n.id.name)
        if(t.isFunction(n)&&n!==fn)return
        for(const k of t.VISITOR_KEYS[n.type]??[]){const value=n[k];if(Array.isArray(value))value.forEach(collect);else collect(value)}
      }
      collect(fn.body)
      const result=statements(fn.body.body,{template:false,locals})
      active.delete(id);memo.set(id,result);return result
    }
    function expression(n,context){
      if(!n)return empty()
      if(t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)||t.isRegExpLiteral(n))return empty()
      if(t.isIdentifier(n)){
        if(context.locals.has(n.name)||nativeGlobals.has(n.name))return empty()
        if(context.template)return rootRead(n.name)
        throw Error('source_free_capture:'+n.name)
      }
      if(own(n))return rootRead(n.property.name)
      if(t.isMemberExpression(n)||t.isOptionalMemberExpression(n)){
        if(!n.computed&&forbidden.has(n.property.name)||n.computed&&t.isStringLiteral(n.property)&&forbidden.has(n.property.value))throw Error('source_member_reflection')
        const object=expression(n.object,context),property=n.computed?expression(n.property,context):empty()
        return eager(object,n.optional?optional(property):property)
      }
      if(t.isLogicalExpression(n))return eager(expression(n.left,context),optional(expression(n.right,context)))
      if(t.isConditionalExpression(n)){
        const test=expression(n.test,context),a=expression(n.consequent,context),b=expression(n.alternate,context)
        return {may:union(test.may,a.may,b.may),must:union(test.must,intersection(a.must,b.must)),continues:true,alwaysContinues:true}
      }
      if(t.isBinaryExpression(n))return eager(expression(n.left,context),expression(n.right,context))
      if(t.isUnaryExpression(n)&&['!','+','-','typeof','void'].includes(n.operator))return expression(n.argument,context)
      if(t.isArrayExpression(n))return eager(...n.elements.map(e=>expression(e,context)))
      if(t.isSpreadElement(n))return expression(n.argument,context)
      if(t.isObjectExpression(n))return eager(...n.properties.map(p=>{
        if(t.isSpreadElement(p))return expression(p.argument,context)
        if(!t.isObjectProperty(p))throw Error('source_accessor_or_method_object')
        return eager(p.computed?expression(p.key,context):empty(),expression(p.value,context))
      }))
      if(t.isTemplateLiteral(n))return eager(...n.expressions.map(e=>expression(e,context)))
      if(t.isAssignmentExpression(n)&&t.isIdentifier(n.left)&&context.locals.has(n.left.name))return expression(n.right,context)
      if(t.isCallExpression(n)&&!n.optional){
        const args=n.arguments.map(arg=>{
          if(!t.isArrowFunctionExpression(arg))return expression(arg,context)
          if(arg.async||arg.params.some(p=>!t.isIdentifier(p)))throw Error('source_callback_shape')
          const inner={...context,locals:new Set([...context.locals,...arg.params.map(p=>p.name)])}
          return optional(t.isBlockStatement(arg.body)?statements(arg.body.body,inner):expression(arg.body,inner))
        })
        if(own(n.callee))return eager(functionReads(n.callee.property.name,false),...args)
        if(context.template&&t.isIdentifier(n.callee)&&one(methods,n.callee.name))return eager(functionReads(n.callee.name,false),...args)
        if(t.isIdentifier(n.callee)&&['Number','String','Boolean'].includes(n.callee.name))return eager(...args)
        if(t.isMemberExpression(n.callee)&&!n.callee.computed&&!forbidden.has(n.callee.property.name)){
          if(t.isIdentifier(n.callee.object,{name:'Math'})&&['min','max','abs','floor','ceil','round','pow','sqrt'].includes(n.callee.property.name))return eager(...args)
          if(queries.has(n.callee.property.name))return eager(expression(n.callee.object,context),...args)
        }
        throw Error('source_call_unproven')
      }
      throw Error('source_expression_unproven:'+n.type)
    }
    function statement(n,context){
      if(t.isVariableDeclaration(n)){
        if(n.declarations.some(d=>!t.isIdentifier(d.id)))throw Error('source_binding_pattern')
        return eager(...n.declarations.map(d=>expression(d.init,context)))
      }
      if(t.isExpressionStatement(n))return expression(n.expression,context)
      if(t.isReturnStatement(n))return {...expression(n.argument,context),continues:false,alwaysContinues:false}
      if(t.isBlockStatement(n))return statements(n.body,context)
      if(t.isIfStatement(n)){
        const test=expression(n.test,context),a=statement(n.consequent,context),b=n.alternate?statement(n.alternate,context):empty()
        return {may:union(test.may,a.may,b.may),must:union(test.must,intersection(a.must,b.must)),
          continues:a.continues||b.continues,alwaysContinues:a.alwaysContinues&&b.alwaysContinues}
      }
      throw Error('source_control_flow_unproven:'+n.type)
    }
    function statements(nodes,context){
      let result=empty()
      for(const n of nodes){if(!result.continues)break
        const row=statement(n,context)
        result={may:union(result.may,row.may),must:union(result.must,result.alwaysContinues?row.must:[]),
          continues:row.continues,alwaysContinues:result.alwaysContinues&&row.alwaysContinues}
      }
      return result
    }
    const astTemplate=dom.parse(s.template.content)
    const parseExpression=(raw,locals)=>expression(parser.parseExpression(raw),{template:true,locals})
    function visit(node,locals,unconditional){
      if(node.type===5){const row=parseExpression(node.content.content,locals);return unconditional?row:optional(row)}
      if(node.type!==1)return eager(...(node.children??[]).map(n=>visit(n,locals,unconditional)))
      let result=empty(),childUnconditional=unconditional,inner=new Set(locals)
      if(['slot','component','transition','keep-alive','teleport','suspense'].includes(node.tag))throw Error('source_render_owner_unproven')
      const attrs=node.props.filter(p=>p.type===7)
      if(attrs.some(p=>['slot','once','memo'].includes(p.name)))throw Error('source_slot_or_memo_effect')
      const condition=attrs.find(p=>p.name==='if'||p.name==='else-if')
      if(condition){const row=parseExpression(condition.exp?.content??'',locals)
        result=eager(result,unconditional&&condition.name==='if'?row:optional(row));childUnconditional=false}
      if(attrs.some(p=>p.name==='else'))childUnconditional=false
      const loop=attrs.find(p=>p.name==='for')
      if(loop){
        const m=/^\s*\(?\s*([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s*\)?\s+(?:in|of)\s+([\s\S]+)$/.exec(loop.exp?.content??'')
        if(!m)throw Error('source_loop_scope')
        const row=parseExpression(m[3],locals);result=eager(result,childUnconditional?row:optional(row))
        inner.add(m[1]);if(m[2])inner.add(m[2]);childUnconditional=false
      }
      for(const p of attrs){
        if(['if','else-if','else','for','on','pre','cloak'].includes(p.name))continue
        if(!['bind','model','show','text','html'].includes(p.name)||!p.exp)throw Error('source_directive_unproven')
        if(p.arg&&!p.arg.isStatic)throw Error('dynamic_binding_name')
        const row=parseExpression(p.exp.content,inner)
        result=eager(result,childUnconditional?row:optional(row))
      }
      return eager(result,...(node.children??[]).map(n=>visit(n,inner,childUnconditional)))
    }
    const result=visit(astTemplate,new Set(),true),dynamic=[...result.may].filter(name=>!result.must.has(name))
    const getterModule='./migration_pipeline/utils/source_missing_computed_semantics.cjs'
    const getterRequire=require('node:module').createRequire(require.resolve(getterModule))
    const computedProofs=code?require(getterModule)(getterRequire).run(source,code).proofs:[]
    const readonly=[...usedComputed].every(name=>computedProofs.some(p=>p.name===name&&p.landed===true))
    return {eligible:dynamic.length===0,reason:dynamic.length?'conditional_render_dependency_not_proven':undefined,
      may_read:[...result.may].sort(),must_read:[...result.must].sort(),conditional_only:dynamic.sort(),
      used_computed:[...usedComputed].sort(),ordinary_json_readonly_computed_graph_proven:readonly,
      full_computed_totality_proven:false,production_admission:false,
      render_fields:dynamic.length?[]:[...new Set([...result.may,...usedComputed])].sort()}
  }catch(e){return none(e.message)}
}

exports.rootRenderDependencies=rootRenderDependencies;
