import {createHash} from 'node:crypto'

// Controlled component RNG inputs, not a semantic/difference normalization.
// Date, performance, timers, framework startup and source/target bytes are not
// replaced. Unsupported aliases/reflection keep the native environment.
export function randomInputPlan(source,target,require,requested){
  const hash=text=>createHash('sha256').update(text).digest('hex')
  const result={policy:'paired_rng_native_time_v1',mode:'native',seed:null,
    source_sha256:hash(source),target_sha256:hash(target),reasons:[],
    native_date_untouched:true,native_timers_untouched:true,raw_differences_retained:true,
    source_or_target_rewritten:false,minimum_initial_settle_ms:1500}
  if(!requested)return {...result,reasons:['explicit_policy_not_requested'],minimum_initial_settle_ms:0}
  if(requested.policy!==result.policy)throw Error('unsupported_evaluation_input_policy')
  const seed=requested.seed??Number.parseInt(result.source_sha256.slice(0,8),16)
  if(!Number.isInteger(seed)||seed<0||seed>0xffffffff)throw Error('invalid_evaluation_input_seed')
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),
    traverse=require('@babel/traverse').default,t=require('@babel/types'),dom=require('@vue/compiler-dom')
  let needed=false
  const reasons=new Set(),fail=(side,why)=>reasons.add(side+':'+why)
  function detachedDownloadDocument(reference){
    const member=reference.parentPath,call=member.parentPath,declaration=call?.parentPath
    if(!member.isMemberExpression()||member.node.computed||!t.isIdentifier(member.node.property,{name:'createElement'})
      ||!call?.isCallExpression()||call.node.callee!==member.node||call.node.arguments.length!==1
      ||!t.isStringLiteral(call.node.arguments[0],{value:'a'})||!declaration?.isVariableDeclarator()
      ||declaration.node.init!==call.node||!t.isIdentifier(declaration.node.id)||declaration.parent.kind!=='const')return false
    const binding=declaration.scope.getBinding(declaration.node.id.name)
    if(!binding?.constant||!binding.referencePaths.length)return false
    return binding.referencePaths.every(ref=>{
      const property=ref.parentPath,use=property.parentPath
      if(!property.isMemberExpression()||property.node.object!==ref.node||property.node.computed)return false
      const name=property.node.property.name
      if(['href','download'].includes(name)&&use.isAssignmentExpression({operator:'='})&&use.node.left===property.node)return true
      if(name==='click'&&use.isCallExpression()&&use.node.callee===property.node&&!use.node.arguments.length)return true
      // No anchor aliases, DOM insertion, ownerDocument/defaultView, arbitrary
      // property reads or callback escapes can reach a second Math namespace.
      return false
    })
  }
  function audit(ast,side){
    traverse(ast,{
      ReferencedIdentifier(p){
        const name=p.node.name
        if(name==='Math'){
          const member=p.parentPath
          if(p.scope.getBinding(name)||!member.isMemberExpression()||member.node.object!==p.node||member.node.computed
              ||member.node.optional){fail(side,'math_namespace_alias_or_shadow');return}
          const use=member.parentPath
          if(member.node.property.name==='random'){
            if(side==='source')needed=true
            if(!use.isCallExpression()||use.node.callee!==member.node||use.node.optional||use.node.arguments.length)
              fail(side,'random_function_identity_or_escape')
          }
          if(use.isAssignmentExpression()&&use.node.left===member.node||use.isUpdateExpression()
              ||use.isUnaryExpression({operator:'delete'}))fail(side,'math_runtime_mutation')
        }
        if(!p.scope.getBinding(name)&&['Function','eval','Reflect','Proxy'].includes(name))fail(side,'dynamic_code_or_reflection')
        if(!p.scope.getBinding(name)&&name==='document'&&!detachedDownloadDocument(p))fail(side,'document_global_namespace')
        if(!p.scope.getBinding(name)&&['window','globalThis','self','top','parent','frames'].includes(name)){
          const use=p.parentPath
          if(use.isUnaryExpression({operator:'typeof'})||use.isBinaryExpression({operator:'in'})
              &&use.node.right===p.node&&t.isStringLiteral(use.node.left))return
          if(!use.isMemberExpression()||use.node.object!==p.node||use.node.computed
              ||['Math','eval','Function','Reflect','Proxy','window','self','globalThis','top','parent','frames','document'].includes(use.node.property.name))
            fail(side,'indirect_global_namespace')
        }
      },
      MemberExpression(p){
        const name=p.node.computed?p.node.property.value:p.node.property.name
        // Native Date identity can be inspected: we do not replace Date.
        const isDate=p=>t.isIdentifier(p,{name:'Date'})||t.isNewExpression(p)&&t.isIdentifier(p.callee,{name:'Date'})
        const dateIdentity=name==='constructor'&&(isDate(p.node.object)
          ||t.isMemberExpression(p.node.object)&&!p.node.object.computed
          &&t.isIdentifier(p.node.object.object,{name:'Date'})&&t.isIdentifier(p.node.object.property,{name:'prototype'}))
          &&p.parentPath.isBinaryExpression()&&['===','!=='].includes(p.parent.operator)
        if(['__proto__','constructor','getOwnPropertyDescriptor','getOwnPropertyDescriptors','getPrototypeOf',
            'defineProperty','defineProperties','setPrototypeOf'].includes(name)&&!dateIdentity)
          fail(side,'reflective_namespace_access')
        if(t.isIdentifier(p.node.object,{name:'crypto'})&&!p.scope.getBinding('crypto'))fail(side,'other_random_source')
      },
    })
  }
  function template(text,side,isSource){
    const errors=[],tree=dom.parse(text,{onError:e=>errors.push(e)})
    if(errors.length){fail(side,'template_audit_parse_failed');return}
    const expression=raw=>{
      if(!/\b(Math|Function|eval|Reflect|Proxy|window|globalThis|self|crypto|constructor|__proto__)\b/.test(raw))return
      try{audit(t.file(t.program([t.expressionStatement(parser.parseExpression(raw))])),side)}
      catch{fail(side,'template_random_expression_unproven')}
    }
    function visit(n){
      if(n.type===5)expression(n.content.content)
      if(n.type===1)for(const p of n.props){
        if(isSource&&p.type===7&&p.exp){
          if(p.name==='for'){const m=/\s+(?:in|of)\s+([\s\S]+)$/.exec(p.exp.content);if(m)expression(m[1])}
          else expression(p.exp.content)
        }
        if(!isSource&&p.type===6&&p.value){
          for(const m of p.value.content.matchAll(/\{\{([\s\S]*?)\}\}|\{=([\s\S]*?)=\}/g))expression(m[1]??m[2])
          if(p.name.startsWith('on-'))expression(p.value.content)
        }
      }
      for(const child of n.children??[])visit(child)
    }
    visit(tree)
  }
  try{
    let targetAudit=target
    if(target.includes('__sourceOwners_')){
      const artifact=require('./migration_pipeline/utils/owners/artifact.cjs').inspect(source,target)
      if(artifact.landed)targetAudit=artifact.projection
      else fail('target','unproven_owned_runtime_not_projected')
    }
    for(const [side,text]of [['source',source],['target',targetAudit]]){
      const parsed=parse(text)
      if(parsed.errors.length||!parsed.descriptor.script||parsed.descriptor.scriptSetup)throw Error('ordinary_sfc_required')
      const ast=parser.parse(parsed.descriptor.script.content,{sourceType:'unambiguous'})
      audit(ast,side)
      if(parsed.descriptor.template)template(parsed.descriptor.template.content,side,side==='source')
      traverse(ast,{ObjectProperty(p){
        if((p.node.key.name??p.node.key.value)!=='template')return
        const v=p.node.value
        if(t.isStringLiteral(v))template(v.value,side,side==='source')
        else if(t.isTemplateLiteral(v)&&!v.expressions.length)template(v.quasis[0].value.cooked,side,side==='source')
        else fail(side,'inline_template_not_static')
      }})
    }
  }catch(error){reasons.add('audit_incomplete:'+error.message)}
  result.reasons=[...reasons].sort()
  if(needed&&!reasons.size){result.mode='paired';result.seed=seed}
  return result
}

// Installed after the pinned framework is loaded and before business code runs.
export function installRandomInput(seed){
  let state=seed>>>0
  Math.random=()=>{
    state=(state+0x6d2b79f5)>>>0
    let value=state
    value=Math.imul(value^(value>>>15),value|1)
    value^=value+Math.imul(value^(value>>>7),value|61)
    return ((value^(value>>>14))>>>0)/4294967296
  }
}
