// Source-proven restoration of an existing business startup alias.
// Replace only the corrupt prefix; never generate a hook or rewrite helpers.
// A closed hook proof does not certify the behavior of every called helper.
export function analyzeExistingStartupAlias(source,code,require) {
  const parser=require('@babel/parser'),t=require('@babel/types'),generate=require('@babel/generator').default,
    traverse=require('@babel/traverse').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,sourceParent,same}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const result={edits:[],proofs:[],helper_projections:[],refusals:[]}
  const refuse=reason=>{result.refusals.push(reason);return result}
  const fn=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator&&!n.params.length&&!n.body.directives?.length
  const callable=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||t.isIdentifier(n.property,{name}))
  const inert=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)&&Number.isFinite(n.value)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
    ||t.isUnaryExpression(n)&&['+','-','!'].includes(n.operator)&&
      (t.isNumericLiteral(n.argument)&&Number.isFinite(n.argument.value)||n.operator==='!'&&(t.isStringLiteral(n.argument)||t.isBooleanLiteral(n.argument)||t.isNullLiteral(n.argument)))
    ||t.isArrayExpression(n)&&n.elements.every(v=>v&&inert(v))
    ||safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&!['__proto__','constructor','prototype'].includes(key(p))&&inert(p.value))
  const directCall=(s,name)=>t.isExpressionStatement(s)&&t.isCallExpression(s.expression)&&!s.expression.optional
    &&!s.expression.arguments.length&&own(s.expression.callee,name)
  try {
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return refuse('unparsed_sfc')
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),s=sourceParent(sa),d=parentOf(ta)
    if(!safe(s)||!safe(d)||['mixins','extends','setup'].some(k=>one(s,k)||one(d,k)))return refuse('unknown_parent_options')
    let sp,tp;traverse(sa,{Program(p){sp=p.scope;p.stop()}});traverse(ta,{Program(p){tp=p.scope;p.stop()}})
    const binding=tp.getBinding('san'),runtime=binding?.path.node.init
    if(sp.getBinding('module')||tp.getBinding('module')||tp.getBinding('require')||binding?.kind!=='const'||!binding.constant
      ||!t.isCallExpression(runtime)||!t.isIdentifier(runtime.callee,{name:'require'})||runtime.arguments.length!==1
      ||!t.isStringLiteral(runtime.arguments[0],{value:'san'}))return refuse('unknown_runtime_binding')
    const methods=one(s,'methods')?.value,original=one(methods,'initData'),data=one(s,'data'),factory=one(d,'initData'),
      mounted=one(s,'mounted'),attached=one(d,'attached')
    if(!safe(methods)||![original,data,factory,mounted,attached].every(fn)||factory.body.body.length!==1
      ||!t.isReturnStatement(factory.body.body[0])||!safe(factory.body.body[0].argument)||!inert(factory.body.body[0].argument)
      ||data.body.body.length!==1||!t.isReturnStatement(data.body.body[0])||!safe(data.body.body[0].argument)
      ||!inert(data.body.body[0].argument))return refuse('unknown_factory_or_hook')
    const initial=data.body.body[0].argument,bootstrap=factory.body.body[0].argument,fields=new Set(initial.properties.map(key))
    for(const k of ['props','computed'])for(const p of one(s,k)?.value?.properties??[])fields.add(key(p))
    for(const p of one(s,'props')?.value?.elements??[])if(t.isStringLiteral(p))fields.add(p.value)
    const runtimeNames=new Set(['data','watch','fire','ref','attach','detach','dispose','initData','inited','attached','disposed','template','components','computed','constructor','prototype','__proto__'])
    const names=new Set(methods.properties.filter(p=>callable(p)&&callable(one(d,key(p)))
      &&p.params.length===one(d,key(p)).params.length&&!runtimeNames.has(key(p))).map(key))
    if(fields.has('initData')||!original.body.body.length||!original.body.body.every(p=>directCall(p)
      &&names.has(p.expression.callee.property.name)&&fn(one(methods,p.expression.callee.property.name))
      &&fn(one(d,p.expression.callee.property.name))))return refuse('wrapper_not_closed_zero_argument_calls')
    const calls=original.body.body.map(p=>p.expression.callee.property.name)
    const aliases=d.properties.filter(p=>fn(p)&&!runtimeNames.has(key(p))&&!fields.has(key(p))&&!one(methods,key(p))
      &&!one(bootstrap,key(p))&&!one(one(d,'dataTypes')?.value,key(p))&&!one(one(d,'computed')?.value,key(p))&&same(p.body,original.body))
    if(aliases.length!==1)return refuse('existing_alias_not_unique_exact_source_wrapper')
    const alias=key(aliases[0])
    if(!directCall(mounted.body.body[0],'initData'))return refuse('source_wrapper_not_first_mounted_statement')
    let bad=false,sourceCalls=0
    for(const tree of [sa,ta])traverse(tree,{
      Scope(p){if(p.scope.hasOwnBinding('Date'))bad=true},
      ReferencedIdentifier(p){if(p.node.name!=='Date')return
        const q=p.parentPath
        if(q.isNewExpression()&&q.node.callee===p.node)return
        if(q.isMemberExpression()&&!q.node.computed&&t.isIdentifier(q.node.property,{name:'now'})
          &&q.parentPath.isCallExpression()&&q.parentPath.node.callee===q.node&&!q.parentPath.node.arguments.length)return
        bad=true
      },
      AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n)&&['san','Date','globalThis','window'].includes(n.name))bad=true},
      UpdateExpression(p){let n=p.node.argument;while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n)&&['san','Date','globalThis','window'].includes(n.name))bad=true}
    })
    traverse(sa,{
      ReferencedIdentifier(p){if(p.node.start<mounted.start||p.node.end>mounted.end)return
        const binding=p.scope.getBinding(p.node.name)
        if(!binding||binding.path.node.start<mounted.start||binding.path.node.end>mounted.end)bad=true
      },
      MemberExpression(p){if(!t.isThisExpression(p.node.object))return
        if(p.node.computed){bad=true;return}if(p.node.property.name!=='initData')return
        if(p.node.start<mounted.start||p.node.end>mounted.end||!p.parentPath.isCallExpression()
          ||p.parentPath.node.arguments.length||!p.parentPath.parentPath.isExpressionStatement())bad=true
        else sourceCalls++
      }
    })
    traverse(ta,{MemberExpression(p){if(!own(p.node,alias)&&!own(p.node,'initData'))return
      if(p.node.start<d.start||p.node.end>d.end)return
      if(own(p.node,'initData')||p.node.start<attached.start||p.node.end>attached.end)bad=true
    }})
    if(bad||sourceCalls!==1||/\binitData\b/.test(a.descriptor.template?.content??''))return refuse('uncertain_receiver_or_reserved_reference')
    function lower(n,parent=null) {
      if(!n||typeof n!=='object')return n
      if(Array.isArray(n))return n.map(v=>lower(v,parent))
      if(t.isFunction(n))throw Error('nested_receiver')
      if(t.isAssignmentExpression(n)) {
        if(n.operator!=='='||!own(n.left)||!fields.has(n.left.property.name)||!t.isExpressionStatement(parent))throw Error('unsupported_write')
        return t.callExpression(parser.parseExpression('this.data.set'),[t.stringLiteral(n.left.property.name),lower(n.right,n)])
      }
      if(own(n)) {
        const name=n.property.name
        if(t.isCallExpression(parent)&&parent.callee===n) {
          if(name==='initData'&&!parent.arguments.length)return parser.parseExpression('this.'+alias)
          if(!names.has(name))throw Error('unknown_method')
          return t.cloneNode(n,true)
        }
        if(!fields.has(name))throw Error('unknown_state')
        return t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(name)])
      }
      if(t.isThisExpression(n)||t.isUpdateExpression(n))throw Error('unsupported_effect')
      const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=lower(v,n)
      return out
    }
    // Evidence-only projection permits local loop updates and lexical arrows.
    // It does not authorize a repair or claim equivalence for batching/mutation.
    function projectEvidence(n,parent=null) {
      if(!n||typeof n!=='object')return n
      if(Array.isArray(n))return n.map(v=>projectEvidence(v,parent))
      if(t.isFunction(n)&&!t.isArrowFunctionExpression(n))throw Error('unknown_nested_receiver')
      if(t.isAssignmentExpression(n)&&own(n.left)) {
        if(n.operator!=='='||!fields.has(n.left.property.name))throw Error('unsupported_state_write')
        return t.callExpression(parser.parseExpression('this.data.set'),[t.stringLiteral(n.left.property.name),projectEvidence(n.right,n)])
      }
      if(own(n)) {
        const name=n.property.name
        if(t.isCallExpression(parent)&&parent.callee===n) {
          if(!names.has(name))throw Error('unknown_method')
          return t.cloneNode(n,true)
        }
        if(!fields.has(name))throw Error('unknown_state')
        return t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(name)])
      }
      if(t.isThisExpression(n))throw Error('unknown_this_receiver')
      const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=projectEvidence(v,n)
      return out
    }
    for(const name of calls) {
      try {
        const projected=projectEvidence(one(methods,name).body),target=one(d,name).body,exact=same(projected,target)
        result.helper_projections.push({name,exact_direct_state_projection:exact,...exact?{}:{
          source_projection:generate(projected,{compact:true,comments:false}).code,
          target_body:generate(target,{compact:true,comments:false}).code
        }})
      } catch(error) {
        result.helper_projections.push({name,exact_direct_state_projection:false,reason:error.message})
      }
    }
    const expected=lower(mounted.body)
    if(same(expected,attached.body)){result.proofs.push({kind:'already_source_closed',alias,calls});return result}
    const helper=one(methods,calls[0]),targetHelper=one(d,calls[0]),[declaration,...writes]=helper.body.body
    if(!t.isVariableDeclaration(declaration,{kind:'const'})||declaration.declarations.length!==1||writes.length<2)return refuse('first_helper_not_single_date_capture')
    const capture=declaration.declarations[0],constructor=capture.init
    if(!t.isIdentifier(capture.id)||!t.isNewExpression(constructor)||!t.isIdentifier(constructor.callee,{name:'Date'})||constructor.arguments.length)return refuse('first_helper_not_single_date_capture')
    const local=capture.id.name,dateMethods=new Set(['toLocaleDateString','toLocaleTimeString'])
    if(!writes.every(p=>t.isExpressionStatement(p)&&t.isAssignmentExpression(p.expression,{operator:'='})&&own(p.expression.left)
      &&fields.has(p.expression.left.property.name)&&one(bootstrap,p.expression.left.property.name)
      &&t.isCallExpression(p.expression.right)&&!p.expression.right.optional&&t.isMemberExpression(p.expression.right.callee)
      &&!p.expression.right.callee.computed&&t.isIdentifier(p.expression.right.callee.object,{name:local})
      &&dateMethods.has(p.expression.right.callee.property.name)&&p.expression.right.arguments.every(inert)))return refuse('date_helper_has_other_effects')
    if(!same(lower(helper.body),targetHelper.body))return refuse('existing_date_helper_not_source_projection')
    const duplicate=n=>{
      if(!n||typeof n!=='object')return n
      if(Array.isArray(n))return n.map(duplicate)
      if(t.isMemberExpression(n)&&!n.computed&&t.isIdentifier(n.object,{name:local})&&dateMethods.has(n.property.name))
        return {...t.cloneNode(n,true),object:t.cloneNode(constructor,true)}
      const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=duplicate(v)
      return out
    }
    const brokenPrefix=writes.map(p=>duplicate(lower(p)))
    if(attached.body.body.length<brokenPrefix.length||!brokenPrefix.every((p,i)=>same(p,attached.body.body[i])))return refuse('target_prefix_not_exact_duplicated_date_capture')
    const call=t.expressionStatement(t.callExpression(parser.parseExpression('this.'+alias),[])),repaired=t.cloneNode(attached.body,true)
    repaired.body.splice(0,brokenPrefix.length,call)
    if(!same(expected,repaired))return refuse('mounted_remainder_not_closed')
    const first=attached.body.body[0],last=attached.body.body[brokenPrefix.length-1],base=y.loc.start.offset
    result.edits.push({start:base+first.start,end:base+last.end,replacement:generate(call,{comments:false}).code,rule:'source_owned_existing_startup_alias_v23'})
    result.proofs.push({kind:'exact_existing_alias_wrapper',alias,calls},
      {kind:'exact_source_single_date_helper_projection',helper:calls[0],removed_statements:brokenPrefix.length},
      {kind:'full_mounted_closed_after_prefix_replacement'})
    return result
  }catch(error){return refuse('unsupported_ast:'+error.message)}
}


export function sourceExistingStartupAliasEdits(source,code,require) {
  return analyzeExistingStartupAlias(source,code,require).edits
}

