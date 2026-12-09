'use strict';
const {createRequire}=require('node:module'),path=require('node:path');
const engineRequire=createRequire(path.join(__dirname,'../../package.json'));
// Evidence-only classifier for an ordinary, Source-owned internal store whose
// direct mutations have no reactive reader. This is not a mutation repair or
// a statement that arbitrary Vue/San public instances are interchangeable.
function internalStorePlan(source,code,require=engineRequire){
  const {parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),
    t=require('@babel/types'),traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,
    {one,safe,sourceParent,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs'),{createHash}=require('crypto')
  const none=reason=>({proofs:[],reason,production_admission:true})
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||n.property.name===name)
  const method=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.generator&&!n.body.directives?.length
  const print=n=>generate(clean(n),{compact:true,comments:false}).code
  const sha=text=>createHash('sha256').update(text).digest('hex')
  const walk=(n,visit)=>{if(!n||typeof n!=='object')return;if(Array.isArray(n)){n.forEach(x=>walk(x,visit));return}
    visit(n);for(const k of t.VISITOR_KEYS[n.type]??[])walk(n[k],visit)}
  const reserved=new Set(['__proto__','constructor','prototype','data','watch','fire','$data','$props'])
  const json=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
    ||t.isArrayExpression(n)&&n.elements.every(x=>x&&json(x))
    ||safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&!p.computed&&!reserved.has(key(p))&&json(p.value))
  try{
    const a=parse(source),b=parse(code),s=a.descriptor,d=b.descriptor
    if(a.errors.length||b.errors.length||!s.script||!d.script||s.scriptSetup||d.scriptSetup)return none('sfc_shape')
    const sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.script.content,{sourceType:'unambiguous'}),
      sr=sourceParent(sa),tr=parentOf(ta),sm=one(sr,'methods')?.value,sd=one(sr,'data'),td=one(tr,'initData')
    if(!safe(sr)||!safe(tr)||!safe(sm)||!method(sd)||!method(td)
      ||['mixins','extends','setup'].some(k=>one(sr,k)||one(tr,k)))return none('owner_shape')
    const factory=n=>n.params.length===0&&n.body.body.length===1&&t.isReturnStatement(n.body.body[0])&&safe(n.body.body[0].argument)?n.body.body[0].argument:null
    const si=factory(sd),ti=factory(td)
    if(!si||!ti)return none('ordinary_data_factory')
    const fields=new Set(si.properties.map(key)),names=new Set(sm.properties.map(key))
    if([...fields].some(n=>typeof n!=='string'||reserved.has(n)))return none('field_namespace')
    function canonical(n,target=false){
      if(!n||typeof n!=='object')return n
      if(Array.isArray(n))return n.map(x=>canonical(x,target))
      if(target&&t.isCallExpression(n)&&!n.optional&&t.isMemberExpression(n.callee)&&!n.callee.computed&&own(n.callee.object,'data')){
        const [name,value]=n.arguments
        if(!t.isStringLiteral(name)||!fields.has(name.value))throw Error('unknown_target_data_path')
        const member=t.memberExpression(t.thisExpression(),t.identifier(name.value))
        if(n.callee.property.name==='get'&&n.arguments.length===1)return member
        if(n.callee.property.name==='set'&&n.arguments.length===2)return t.assignmentExpression('=',member,canonical(value,target))
        throw Error('unknown_target_data_operation')
      }
      if(target&&own(n,'fire'))return t.memberExpression(t.thisExpression(),t.identifier('$emit'))
      if(t.isUnaryExpression(n,{operator:'!'})&&(t.isNumericLiteral(n.argument)||t.isBooleanLiteral(n.argument)))return t.booleanLiteral(!n.argument.value)
      const out=t.cloneNode(n,false)
      for(const k of t.VISITOR_KEYS[n.type]??[])out[k]=canonical(n[k],target)
      if(t.isObjectProperty(out))out.shorthand=false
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
    let unsafe=null,san
    for(const [ast,root,target] of [[sa,sr,false],[ta,tr,true]])traverse(ast,{
      Scope(p){if(['Object','Array','Reflect','Proxy'].some(n=>p.scope.hasOwnBinding(n)))unsafe='native_shadow'},
      ThisExpression(p){
        if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node||p.parent.computed)unsafe='instance_escape_or_dynamic_key'},
      MemberExpression(p){
        if(!p.node.computed&&['constructor','prototype','__proto__','$data','$props','$watch','$options','$refs','$parent','$root','parentComponent','__vue__','__vueParentComponent'].includes(p.node.property.name))unsafe='native_or_instance_reflection'
        if(p.node.start<root.start||p.node.end>root.end)return
        if(!p.node.computed&&['$data','$props','$watch','$options','$refs','$parent','$root'].includes(p.node.property.name))unsafe='instance_reflection'
        if(target&&own(p.node,'watch')&&(!p.parentPath.isCallExpression()||p.parent.callee!==p.node))unsafe='target_watch_escape'
        if(target&&own(p.node,'data')){
          const q=p.parentPath,r=q.parentPath
          if(!q.isMemberExpression()||q.node.object!==p.node||q.node.computed||!['get','set','fire','push','pop','shift','unshift','splice','remove'].includes(q.node.property.name)
            ||!r.isCallExpression()||r.node.callee!==q.node)unsafe='target_data_escape'
        }
      },
      ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)
        &&['eval','Function','Reflect','Proxy','globalThis','window','document'].includes(p.node.name))unsafe='opaque_reader'},
      ImportDeclaration(){unsafe='external_module_observer_unproven'},
      CallExpression(p){if(t.isIdentifier(p.node.callee,{name:'require'})
        &&(!target||p.node.arguments.length!==1||!t.isStringLiteral(p.node.arguments[0],{value:'san'})))unsafe='external_module_observer_unproven'},
      ObjectProperty(p){if(key(p.node)==='template'&&(t.isStringLiteral(p.node.value)||t.isTemplateLiteral(p.node.value))){
        const value=t.isStringLiteral(p.node.value)?p.node.value.value:p.node.value.quasis.map(q=>q.value.cooked??'').join('')
        if(/\$(?:parent|root|refs|data|props|options)\b|\b(?:__vue__|__vueParentComponent|parentComponent)\b/.test(value))unsafe='inline_template_instance_reader'
      }},
      AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object
        if(t.isIdentifier(n)&&['Object','Array','san','Reflect','Proxy'].includes(n.name))unsafe='native_mutation'}
    })
    traverse(ta,{Program(p){san=p.scope.getBinding('san');if(p.scope.getBinding('require')||p.scope.getBinding('module'))unsafe='runtime_binding'}})
    const init=san?.path.node.init
    if(unsafe)return none(unsafe)
    if(!san?.constant||san.kind!=='const'||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})
      ||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'}))return none('native_san_binding')
    const renderIdentifiers=new Set(),renderMethods=new Set(),targetRenderIdentifiers=new Set()
    function expression(raw,identifiers=renderIdentifiers){
      const ast=parser.parseExpression(raw)
      const file=t.file(t.program([t.expressionStatement(ast)]))
      traverse(file,{
        ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name)){
          if(['_ctx','$data','$props','$root','$parent','$refs','$options','window','document','globalThis','Reflect','eval','Function','Proxy'].includes(p.node.name))
            throw Error('template_instance_reflection')
          identifiers.add(p.node.name)
        }},
        ThisExpression(p){
          if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node||p.parent.computed)throw Error('template_instance_escape')
          if(['$data','$props','$root','$parent','$refs','$options'].includes(p.parent.property.name))throw Error('template_instance_reflection')
          identifiers.add(p.parent.property.name)
        }
      })
    }
    const template=dom.parse(s.template?.content??'')
    const visit=n=>{
      if(n.type===5)expression(n.content.content)
      if(n.type===1)for(const p of n.props??[])if(p.type===7&&p.exp&&p.name!=='on'){
        if(p.name==='for'){
          const match=/^.*?\s+(?:in|of)\s+([\s\S]+)$/.exec(p.exp.content)
          if(!match)throw Error('source_loop_scope')
          expression(match[1])
        }else expression(p.exp.content)
      }
      for(const c of n.children??[])visit(c)
    }
    visit(template)
    const targetTemplate=dom.parse(d.template?.content??'')
    const visitTarget=n=>{
      if(n.type===5)expression(n.content.content,targetRenderIdentifiers)
      if(n.type===1)for(const p of n.props??[])if(p.type===6&&!p.name.startsWith('on-')&&p.value){
        if(['s-if','s-elif'].includes(p.name))expression(p.value.content,targetRenderIdentifiers)
        else if(p.name==='s-for'){
          const match=/^.*?\s+in\s+([\s\S]+?)(?:\s+trackby\s+.*)?$/.exec(p.value.content)
          if(!match)throw Error('target_loop_scope')
          expression(match[1],targetRenderIdentifiers)
        }else for(const part of p.value.content.matchAll(/\{(?:\{|=)([\s\S]*?)(?:\}|=)\}/g))expression(part[1],targetRenderIdentifiers)
      }
      for(const c of n.children??[])visitTarget(c)
    }
    visitTarget(targetTemplate)
    for(const name of renderIdentifiers)if(names.has(name))renderMethods.add(name)
    const sensitive=new Set()
    const inspectSensitive=fn=>walk(fn?.body,n=>{
      if(own(n)&&fields.has(n.property.name))sensitive.add(n.property.name)
      if(own(n)&&names.has(n.property.name)&&!renderMethods.has(n.property.name)){
        renderMethods.add(n.property.name);inspectSensitive(one(sm,n.property.name))
      }
    })
    for(const p of one(sr,'computed')?.value?.properties??[])inspectSensitive(p)
    for(const name of [...renderMethods])inspectSensitive(one(sm,name))
    const targetSensitive=new Set(),targetSensitiveMethods=new Set(),targetMethodNames=new Set(tr.properties.filter(method).map(key))
    const inspectTargetSensitive=fn=>walk(fn?.body,n=>{
      if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&own(n.callee.object,'data')&&t.isStringLiteral(n.arguments[0]))
        targetSensitive.add(n.arguments[0].value.split('.')[0])
      if(own(n)&&targetMethodNames.has(n.property.name)&&!targetSensitiveMethods.has(n.property.name)){
        targetSensitiveMethods.add(n.property.name);inspectTargetSensitive(one(tr,n.property.name))
      }
    })
    for(const p of one(tr,'computed')?.value?.properties??[])inspectTargetSensitive(p)
    for(const name of targetRenderIdentifiers)if(targetMethodNames.has(name))inspectTargetSensitive(one(tr,name))
    const watched=new Set((one(sr,'watch')?.value?.properties??[]).map(p=>String(key(p)).split('.')[0]))
    const proofs=[],rejected=[]
    for(const p of si.properties){
      const field=key(p)
      if(!(t.isArrayExpression(p.value)||t.isObjectExpression(p.value))||!json(p.value)||!same(p.value,one(ti,field)?.value)
        ||renderIdentifiers.has(field)||sensitive.has(field)||watched.has(field)||targetSensitive.has(field)||targetRenderIdentifiers.has(field)
        ||one(one(sr,'props')?.value,field)||one(sm,field)||one(one(sr,'computed')?.value,field))continue
      let refusal=null;const owners=new Map(),sourceMethods=new Set()
      // Reads must stop at one member, or at an ordinary direct array mutator.
      // Nested record/array writes could affect an aliased rendered state root
      // and are therefore not an unobserved root-store proof.
      traverse(sa,{MemberExpression(q){if(!own(q.node,field)||q.node.start<sr.start||q.node.end>sr.end)return
        let owner=q.getFunctionParent();while(owner?.isArrowFunctionExpression())owner=owner.getFunctionParent()
        if(!owner||!sm.properties.includes(owner.node)||!method(owner.node)){refusal='source_observed_phase_or_alias';return}
        sourceMethods.add(key(owner.node))
        const parent=q.parentPath
        if(!parent.isMemberExpression()||parent.node.object!==q.node){refusal='source_root_store_escape';return}
        const member=parent.node,next=parent.parentPath
        if(next.isMemberExpression()&&next.node.object===member){refusal='source_nested_member_use';return}
        if(next.isCallExpression()&&next.node.callee===member){
          if(!t.isArrayExpression(p.value)||member.computed||!['push','pop','shift','unshift','splice','reverse','sort'].includes(member.property.name))refusal='source_unknown_store_call'
        }else if(t.isObjectExpression(p.value)&&!(next.isAssignmentExpression({operator:'='})&&next.node.left===member)){
          // Reading a cache entry into another own state root preserves that
          // value's identity. Returning it or passing it through unknown aliases
          // does not prove the absence of a reactive consumer of deeper writes.
          if(!(next.isAssignmentExpression({operator:'='})&&own(next.node.left)&&fields.has(next.node.left.property.name)
            ||next.isIfStatement()&&next.node.test===member||next.isConditionalExpression()&&next.node.test===member
            ||next.isUnaryExpression({operator:'!'})||next.isBinaryExpression()))refusal='source_cached_value_escape'
        }
        if(next.isAssignmentExpression()&&next.node.left===member||next.isUpdateExpression()||next.isUnaryExpression({operator:'delete'})){
          if(!t.isObjectExpression(p.value)||!next.isAssignmentExpression({operator:'='}))refusal='source_non_cache_mutation'
        }
      }})
      for(const name of sourceMethods){
        const original=one(sm,name),target=one(tr,name)
        try{if(!method(target)||!same(original,target))refusal='target_source_method_changed:'+name
          else owners.set(name,{source:original,target})}catch(e){refusal=e.message}
      }
      const mention=new RegExp('(^|[^A-Za-z0-9_$])'+field+'([^A-Za-z0-9_$]|$)')
      if(mention.test(d.template?.content??''))refusal='target_rendered_store'
      traverse(ta,{CallExpression(q){const n=q.node
        if(n.start>=tr.start&&n.end<=tr.end&&own(n.callee,'watch')){
          if(!t.isStringLiteral(n.arguments[0])||n.arguments[0].value.split('.')[0]===field)refusal='target_extra_watch_consumer'
        }
        if(n.start<tr.start||n.end>tr.end||!t.isMemberExpression(n.callee)||n.callee.computed||!own(n.callee.object,'data')
          ||!t.isStringLiteral(n.arguments[0],{value:field}))return
        let owner=q.getFunctionParent();while(owner?.isArrowFunctionExpression())owner=owner.getFunctionParent()
        if(!owner||!owners.has(key(owner.node))||owners.get(key(owner.node)).target!==owner.node)refusal='target_extra_store_observer_or_writer'
      }})
      if(refusal){rejected.push({field,reason:refusal});continue}
      for(const [name,row] of owners)proofs.push({
        contract:'source_internal_unobserved_store_v50',name,field,covered_mutation_fields:[field],
        source_method_sha256:sha(print(row.source)),target_body_utf8_offset:Buffer.byteLength(d.script.content.slice(0,row.target.body.start+1)),
        source_sha256:sha(source),target_sha256:sha(code),
        target_body_sha256:sha(d.script.content.slice(row.target.body.start+1,row.target.body.end-1)),
        source_render_consumer_absent:true,source_computed_consumer_absent:true,source_watch_consumer_absent:true,
        source_root_escape_absent:true,nested_value_mutation_absent:true,full_source_body_preserved:true,
        target_extra_consumer_absent:true,ordinary_json_factory_proven:true,
        proof:'exact_source_internal_store_without_reactive_consumers',arbitrary_external_observers_proven:false,
        not_a_method_semantic_or_public_contract_waiver:true,
      })
    }
    return {proofs,rejected,production_admission:true}
  }catch(e){return none(e.message)}
}


module.exports={internalStorePlan};
if(require.main===module){try{
  const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
  if(p.code.includes('__sourcePrimitiveRenderArtifact_v58')||p.code.includes('createOwnedPrimitiveRenderQueue')){
    // Only the exact whole-artifact regenerating inspector may remove its own
    // runtime from observation analysis. Business bodies/offsets are rebound to
    // the actual code. An arbitrary this/observer escape is never projected.
    const owned=require('./source_owned_primitive_watch.cjs').run(p);
    process.stdout.write(JSON.stringify({proofs:owned.findings.length?[]:owned.internal_store_proofs??[],
      reason:owned.findings.length?'owned_primitive_runtime_unproven':undefined,production_admission:true}));
  }else process.stdout.write(JSON.stringify(internalStorePlan(p.source,p.code)));
}catch(e){process.stdout.write(JSON.stringify({proofs:[],error:e.message}));}}
