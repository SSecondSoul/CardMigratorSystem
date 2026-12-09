// Independent proof of source-internal array contents and native-call order.
// Deliberately excludes arbitrary external array identity/observer equivalence.
export function analyzeStartupArrayBuffers(source,code,require) {
  const t=require('@babel/types'),parser=require('@babel/parser'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,same,sourceParent}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const result={edits:[],proofs:[],findings:[],reviews:[],source_internal_reference_inventory:{}}
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||t.isIdentifier(n.property,{name}))
  const store=(n,name)=>t.isCallExpression(n)&&!n.optional&&t.isMemberExpression(n.callee)&&!n.callee.computed
    &&own(n.callee.object,'data')&&t.isIdentifier(n.callee.property,{name})
  const get=n=>store(n,'get')&&n.arguments.length===1&&t.isStringLiteral(n.arguments[0])?n.arguments[0].value:null
  const set=n=>store(n,'set')&&n.arguments.length===2&&t.isStringLiteral(n.arguments[0])?n.arguments[0].value:null
  const method=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator&&!n.params.length&&!n.body.directives?.length
  const visit=(n,fn,parent=null)=>{if(!n||typeof n!=='object')return;if(Array.isArray(n)){n.forEach(v=>visit(v,fn,parent));return}
    fn(n,parent);for(const k of t.VISITOR_KEYS[n.type]??[])visit(n[k],fn,n)}
  const wrap=m=>t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(m,true)]))]))
  const pathOf=ast=>{let found;traverse(ast,{ObjectMethod(p){found=p;p.stop()}});return found}
  const empty=n=>t.isArrayExpression(n)&&!n.elements.length
  try {
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return result
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),s=sourceParent(sa),d=parentOf(ta),sm=one(s,'methods')?.value
    if(!safe(s)||!safe(d)||!safe(sm)||['mixins','extends','setup'].some(k=>one(s,k)||one(d,k)))return result
    let sp,tp;traverse(sa,{Program(p){sp=p.scope;p.stop()}});traverse(ta,{Program(p){tp=p.scope;p.stop()}})
    const binding=tp.getBinding('san'),runtime=binding?.path.node.init
    if(sp.getBinding('module')||tp.getBinding('module')||tp.getBinding('require')||binding?.kind!=='const'||!binding.constant
      ||!t.isCallExpression(runtime)||!t.isIdentifier(runtime.callee,{name:'require'})||runtime.arguments.length!==1
      ||!t.isStringLiteral(runtime.arguments[0],{value:'san'}))return result
    let unsafe=false
    for(const tree of [sa,ta])traverse(tree,{
      Scope(p){if(['Array','Math','Date'].some(n=>p.scope.hasOwnBinding(n)))unsafe=true},
      AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object
        if(t.isIdentifier(n)&&['Array','Math','Date','san','globalThis','window'].includes(n.name))unsafe=true}
    })
    if(unsafe)return result
    const factory=one(s,'data'),initial=method(factory)&&factory.body.body.length===1&&factory.body.body[0].argument
    if(!safe(initial))return result
    const arrays=new Set(initial.properties.filter(p=>t.isObjectProperty(p)&&t.isArrayExpression(p.value)).map(key))
    const inventory=field=>{
      const rows=[]
      traverse(sa,{MemberExpression(p){if(!own(p.node,field)||p.node.start<s.start||p.node.end>s.end)return
        const parent=p.parentPath,owner=p.findParent(q=>q.isObjectMethod()),methodName=owner&&key(owner.node)
        const row={owner:methodName??'unknown',source_offset:x.loc.start.offset+p.node.start}
        if(parent.isAssignmentExpression()&&parent.node.left===p.node)row.kind='root_replacement'
        else if(parent.isMemberExpression()&&parent.node.object===p.node) {
          if(parent.parentPath.isCallExpression()&&parent.parentPath.node.callee===parent.node) {
            row.kind='array_method_receiver';row.member=parent.node.computed?'dynamic':parent.node.property.name
          }else row.kind='element_or_length_read'
        }else {
          row.kind='raw_root_value_escape'
          if(parent.isVariableDeclarator()&&t.isIdentifier(parent.node.id)) {
            row.alias=parent.node.id.name
            const binding=parent.scope.getBinding(row.alias)
            row.captured_by_nested_function=!!binding?.referencePaths.some(ref=>!!ref.findParent(q=>q.isFunction()&&q!==owner))
          }
        }
        const computed=one(s,'computed')?.value
        if(computed?.properties.includes(owner?.node)) {
          row.computed_observer=true
          if(parent.isReturnStatement())row.computed_raw_alias=methodName
        }
        rows.push(row)
      }})
      const registry=one(s,'components')?.value,normalizeTag=v=>v.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase()
      const tags=new Set(safe(registry)?registry.properties.map(p=>normalizeTag(key(p))):[])
      const computedAliases=new Set(rows.map(r=>r.computed_raw_alias).filter(Boolean))
      const dom=require('@vue/compiler-dom').parse(a.descriptor.template?.content??'')
      const scan=n=>{if(n.type===1&&tags.has(normalizeTag(n.tag)))for(const prop of n.props??[])
        if(prop.type===7&&prop.name==='bind'&&(prop.exp?.content?.trim()===field||computedAliases.has(prop.exp?.content?.trim())))
          rows.push({kind:'registered_child_raw_prop',tag:n.tag,prop:prop.arg?.content??'dynamic',
            ...(computedAliases.has(prop.exp?.content?.trim())?{via_computed:prop.exp.content.trim()}:{}),source_template_offset:prop.loc.start.offset})
        for(const child of n.children??[])scan(child)}
      scan(dom)
      return rows
    }
    const used=new Set((source+' '+code).match(/[A-Za-z_$][\w$]*/g)),symbols=new Map([...arrays].map(f=>{
      let name='__v23Array_'+f;while(used.has(name))name+='_';used.add(name);return [f,name]
    }))
    for(const src of sm.properties) {
      const name=key(src),dst=one(d,name)
      if(!method(src)||!method(dst))continue
      const fields=new Set()
      visit(src.body,n=>{if(own(n)&&arrays.has(n.property.name))fields.add(n.property.name)})
      if(!fields.size)continue
      const contract='script.methods.'+name,fail=reason=>result.reviews.push({contract,reason})
      try {
        const modes=new Map(),resets=new Set()
        for(const field of fields) {
          const writes=[]
          visit(src.body,n=>{if(t.isAssignmentExpression(n)&&own(n.left,field))writes.push(n)})
          if(writes.length) {
            const reset=src.body.body.find(p=>t.isExpressionStatement(p)&&p.expression===writes[0])
            if(writes.length!==1||!reset||writes[0].operator!=='='||!empty(writes[0].right))throw Error('source_array_reset_not_closed')
            let seen=false,prior=false
            visit(src.body,n=>{if(n===reset)seen=true;if(own(n,field)&&!seen)prior=true})
            if(prior)throw Error('source_array_read_before_reset')
            resets.add(src.body.body.indexOf(reset));modes.set(field,'reset')
          }else modes.set(field,'append')
        }
        const watch=one(s,'watch')?.value
        if(watch&&!safe(watch)||watch?.properties.some(p=>[...fields].some(f=>key(p)===f||String(key(p)).startsWith(f+'.'))))throw Error('source_array_watch_observer')
        let observer=false
        for(const tree of [sa,ta])visit(tree,n=>{if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&t.isThisExpression(n.callee.object)
          &&['watch','$watch'].includes(n.callee.property.name)) {
          const arg=n.arguments[0]
          if(!t.isStringLiteral(arg)||[...fields].some(f=>arg.value===f||arg.value.startsWith(f+'.')))observer=true
        }})
        if(observer)throw Error('dynamic_or_field_watch_observer')
        const buffers=[],removed=new Set(),seedFixes=[]
        for(const field of fields) {
          const commits=dst.body.body.filter(p=>t.isExpressionStatement(p)&&set(p.expression)===field&&t.isIdentifier(p.expression.arguments[1]))
          if(!commits.length)continue
          if(commits.length!==1)throw Error('nonunique_array_commit')
          const commit=commits[0],alias=commit.expression.arguments[1].name
          const declarations=dst.body.body.filter(p=>t.isVariableDeclaration(p,{kind:'const'})&&p.declarations.length===1&&t.isIdentifier(p.declarations[0].id,{name:alias}))
          if(declarations.length!==1)throw Error('nonunique_array_buffer')
          const declaration=declarations[0],value=declaration.declarations[0].init
          const append=t.isArrayExpression(value)&&value.elements.length===1&&t.isSpreadElement(value.elements[0])&&get(value.elements[0].argument)===field
          if(!empty(value)&&!append)throw Error('unknown_array_buffer_seed')
          if(modes.get(field)==='reset'&&append)throw Error('buffer_preserves_items_source_resets')
          if(modes.get(field)==='append'&&empty(value))seedFixes.push({field,node:value})
          const index=dst.body.body.indexOf(commit)
          if(dst.body.body.slice(index+1).some(p=>!t.isExpressionStatement(p)||!fields.has(set(p.expression))))throw Error('commit_crosses_following_effect')
          removed.add(dst.body.body.indexOf(commit));removed.add(dst.body.body.indexOf(declaration))
          buffers.push({field,alias,declaration,commit,append,missingPrefix:modes.get(field)==='append'&&empty(value)})
        }
        const targetTree=wrap(dst),targetPath=pathOf(targetTree)
        for(const buffer of buffers) {
          const binding=targetPath.scope.getBinding(buffer.alias)
          if(!binding?.constant)throw Error('buffer_reassigned')
          for(const ref of binding.referencePaths) {
            const p=ref.parentPath,c=p.parentPath
            const isCommit=p.isCallExpression()&&set(p.node)===buffer.field&&p.node.arguments[1]===ref.node
            if(!isCommit&&(!p.isMemberExpression()||p.node.object!==ref.node||p.node.computed||!c.isCallExpression()
              ||c.node.callee!==p.node||!['push','sort'].includes(p.node.property.name)))throw Error('buffer_escape_or_unknown_reference')
          }
          for(const ref of binding.referencePaths)ref.replaceWith(t.identifier(symbols.get(buffer.field)))
        }
        targetPath.node.body.body=targetPath.node.body.body.filter((_,i)=>!removed.has(i))
        const sourceBody=t.cloneNode(src.body,true);sourceBody.body=sourceBody.body.filter((_,i)=>!resets.has(i))
        const normalize=(n,sourceMode,parent=null)=>{
          if(!n||typeof n!=='object')return n
          if(Array.isArray(n))return n.map(v=>normalize(v,sourceMode,parent))
          if(!sourceMode&&t.isExpressionStatement(n)) {
            const field=set(n.expression),value=n.expression?.arguments?.[1]
            if(fields.has(field)&&t.isArrayExpression(value)&&value.elements.length>=2&&t.isSpreadElement(value.elements[0])
              &&get(value.elements[0].argument)===field&&value.elements.slice(1).every(v=>v&&!t.isSpreadElement(v)))
              return t.expressionStatement(t.callExpression(t.memberExpression(t.identifier(symbols.get(field)),t.identifier('push')),value.elements.slice(1).map(v=>t.cloneNode(v,true))))
          }
          if(sourceMode&&own(n)&&fields.has(n.property.name))return t.identifier(symbols.get(n.property.name))
          if(t.isThisExpression(n))throw Error('unknown_component_read_or_effect')
          const out={...n};for(const k of t.VISITOR_KEYS[n.type]??[])out[k]=normalize(n[k],sourceMode,n)
          return out
        }
        const left=normalize(sourceBody,true),right=normalize(targetPath.node.body,false)
        if(!same(left,right))throw Error('whole_array_method_body_not_closed')
        const canonical=wrap(t.objectMethod('method',t.identifier('check'),[],left)),path=pathOf(canonical)
        const identifiers=new Set([...fields].map(f=>symbols.get(f)))
        const nativeCall=(n,scope)=>{
          if(!t.isCallExpression(n)||n.optional||!t.isMemberExpression(n.callee)||n.callee.computed)return false
          const c=n.callee,root=c.object,member=c.property.name
          if(t.isIdentifier(root,{name:'Math'})&&['random','floor','ceil','round','abs','min','max'].includes(member))return true
          if(t.isIdentifier(root,{name:'Date'})&&member==='now'&&!n.arguments.length)return true
          if(member==='toString'&&!n.arguments.length&&t.isIdentifier(root)) {
            const binding=scope.getBinding(root.name)
            return !!binding&&t.isVariableDeclarator(binding.path.node)&&t.isNumericLiteral(binding.path.node.init)
          }
          return member==='padStart'&&n.arguments.length===2&&n.arguments.every(x=>t.isStringLiteral(x)||t.isNumericLiteral(x))&&nativeCall(root,scope)
        }
        path.traverse({
          ReferencedIdentifier(p){if(identifiers.has(p.node.name)) {
            const m=p.parentPath,c=m.parentPath
            if(!m.isMemberExpression()||m.node.object!==p.node||m.node.computed||!c.isCallExpression()
              ||c.node.callee!==m.node||!['push','sort'].includes(m.node.property.name))throw Error('array_identity_or_intermediate_read')
          }else if(!['Math','Date'].includes(p.node.name)&&!p.scope.getBinding(p.node.name))throw Error('unknown_external_binding')},
          CallExpression(p){const n=p.node,c=n.callee
            if(t.isMemberExpression(c)&&!c.computed&&t.isIdentifier(c.object)&&identifiers.has(c.object.name)) {
              if(!p.parentPath.isExpressionStatement()||n.optional)throw Error('array_mutator_result_escapes')
              if(c.property.name==='sort') {
                const cmp=n.arguments[0]
                if(n.arguments.length!==1||!t.isArrowFunctionExpression(cmp)||cmp.async||cmp.params.length!==2
                  ||!cmp.params.every(x=>t.isIdentifier(x))||!t.isBinaryExpression(cmp.body,{operator:'-'})
                  ||![cmp.body.left,cmp.body.right].every(x=>t.isMemberExpression(x)&&!x.computed&&t.isIdentifier(x.object)
                    &&cmp.params.some(p=>p.name===x.object.name)&&t.isIdentifier(x.property)))throw Error('unknown_sort_comparator')
              }else if(c.property.name!=='push'||!n.arguments.length||n.arguments.some(x=>t.isSpreadElement(x)))throw Error('unknown_array_mutator')
            }else if(!nativeCall(n,p.scope))throw Error('unknown_call_between_array_operations')
          },
          AssignmentExpression(p){if(!t.isIdentifier(p.node.left)||!p.scope.getBinding(p.node.left.name))throw Error('unknown_local_assignment')},
          UpdateExpression(p){if(!t.isIdentifier(p.node.argument)||!p.scope.getBinding(p.node.argument.name))throw Error('unknown_local_update')},
          NewExpression(){throw Error('constructor_between_array_operations')},
          ReturnStatement(){throw Error('array_method_return_effect')},
          AwaitExpression(){throw Error('async_array_region')},
          YieldExpression(){throw Error('async_array_region')}
        })
        const proof={contract,method:name,fields:[...fields],source_modes:Object.fromEntries(modes),
          buffer_fields:buffers.map(b=>b.field),content_and_native_call_order:'method_content_projection_ast_closed',
          scope:'source_internal_final_array_contents_not_arbitrary_external_identity_or_observers',
          content_projection_complete:seedFixes.length===0,after_proposed_seed_content_complete:true,
          identity_and_observer_complete:false,whole_method_equivalence_complete:false,repairable_seed_fields:seedFixes.map(x=>x.field)}
        result.proofs.push(proof)
        for(const field of fields)result.source_internal_reference_inventory[field]??=inventory(field)
        result.findings.push({code:'source_array_identity_observer_unproven',location:contract,
          fields:[...fields],repairable:false,
          message:'Content projection does not prove source-internal old-root aliases, child props, closure captures or observer scheduling equivalent; keep those gates.'})
        for(const fix of seedFixes) {
          const replacement='[...this.data.get('+JSON.stringify(fix.field)+')]'
          result.findings.push({code:'source_array_buffer_seed_not_landed',location:contract+'@'+fix.field,
            message:'Source appends to existing declared state; detached buffer incorrectly starts empty.'})
          result.edits.push({start:y.loc.start.offset+fix.node.start,end:y.loc.start.offset+fix.node.end,replacement,rule:'source_owned_array_buffer_prefix_v23'})
        }
      }catch(error){fail(error.message)}
    }
    return result
  }catch(error){result.reviews.push({reason:'unsupported_ast:'+error.message});return result}
}
