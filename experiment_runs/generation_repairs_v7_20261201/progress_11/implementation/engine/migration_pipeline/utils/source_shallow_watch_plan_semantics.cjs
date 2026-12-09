// Source-owned shallow-watch observation and complete scaffold proof.
module.exports=function(require,queue){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,sourceParent,walk}=require('./source_render_call_semantics.cjs'),
    {key,parentOf}=require('./inline_identifier_recovery.cjs'),
    {parse:parseTemplate}=require('@vue/compiler-dom');
  const plainKey=s=>typeof s==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(s)
    &&!['data','watch','fire','initData','inited','attached','disposed','constructor','prototype','__proto__'].includes(s);
  const fn=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.async&&!n.generator&&!n.params.length&&!n.body.directives?.length;
  const literal=n=>t.isBooleanLiteral(n)||t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isNullLiteral(n)
    ||t.isUnaryExpression(n)&&['+','-'].includes(n.operator)&&t.isNumericLiteral(n.argument)
    ||t.isArrayExpression(n)&&n.elements.every(v=>v&&literal(v))
    ||safe(n)&&n.properties.every(p=>t.isObjectProperty(p)&&key(p)!=='__proto__'&&literal(p.value));
  const primitive=n=>t.isBooleanLiteral(n)||t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isNullLiteral(n);
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||t.isIdentifier(n.property,{name}));
  const clean=n=>Array.isArray(n)?n.map(clean):n&&typeof n==='object'?Object.fromEntries(Object.entries(n)
    .filter(([k])=>!['start','end','loc','extra','leadingComments','trailingComments','innerComments'].includes(k)).map(([k,v])=>[k,clean(v)])):n;
  const compact=n=>generate(clean(n),{compact:true,comments:false}).code;
  const same=(a,b)=>compact(a)===compact(b);
  // The default shallow watcher is not a deep San root watcher. Establish a
  // primitive-state invariant for every SOURCE-INTERNAL write before choosing
  // its scheduler. This does not assert arbitrary external public-key parity.
  function primitiveWrites(ast,root,methods,fields,setters,rows,template){
    const watched=new Set(rows.map(r=>r.field)),eventOwners=new Map(),created=one(root,'created'),templateReferences=[];
    if(['components','beforeMount','beforeUpdate','updated','activated','deactivated','render','provide','inject']
      .some(k=>one(root,k)))throw Error('source_shallow_watch_lifecycle_scope_unproven');
    const aliases=new Map();
    walk(parseTemplate(template),n=>{
      if(n.type!==1)return;
      for(const p of n.props??[])if(p.type===7&&p.exp)templateReferences.push(p.exp.content.trim());
      for(const p of n.props??[])if(p.type===7&&p.name==='on'&&p.arg?.isStatic&&p.exp){
        const text=p.exp.content.trim(),m=/^([A-Za-z_$][\w$]*)(?:\(\s*\$event\s*\))?$/.exec(text);
        if(!m)continue;
        const rows=aliases.get(m[1])??[];
        rows.push({native:['input','select','textarea'].includes(n.tag)&&['input','change'].includes(p.arg.content)
          &&!p.modifiers.length,tag:n.tag});aliases.set(m[1],rows);
      }
    });
    for(const m of methods.properties){
      const uses=aliases.get(key(m));
      const statement=m.body?.body?.length===1&&m.body.body[0],call=statement?.expression;
      const closedEventWriter=t.isExpressionStatement(statement)&&t.isCallExpression(call)&&!call.optional
        &&own(call.callee)&&setters.has(call.callee.property.name)&&call.arguments.length===2
        &&t.isStringLiteral(call.arguments[0])&&watched.has(call.arguments[0].value);
      const escaped=templateReferences.some(text=>new RegExp('(^|[^\\w$])'+key(m)+'(?![\\w$])').test(text)
        &&!new RegExp('^'+key(m)+'(?:\\(\\s*\\$event\\s*\\))?$').test(text));
      if(t.isObjectMethod(m)&&m.params.length===1&&t.isIdentifier(m.params[0])&&uses?.length&&uses.every(r=>r.native)&&!escaped&&closedEventWriter)
        eventOwners.set(m,{parameter:m.params[0].name,checked:uses.every(r=>r.tag==='input')});
    }
    let program;traverse(ast,{Program(p){program=p;p.stop()}});
    const nativeNames=new Set(['Object','Array','Math','Number','String','Boolean','JSON','Date','Promise','Symbol','Reflect']);
    if([...nativeNames].some(n=>program.scope.getBinding(n)))throw Error('source_watch_native_binding_shadowed');
    traverse(ast,{ReferencedIdentifier(p){
      if(['Promise','Reflect','eval','Function'].includes(p.node.name)&&!p.scope.getBinding(p.node.name))
        throw Error('source_watch_scheduler_native_dependency_unproven');
    },AssignmentExpression(p){nativeMutation(p.node.left)},UpdateExpression(p){nativeMutation(p.node.argument)},
    UnaryExpression(p){if(p.node.operator==='delete')nativeMutation(p.node.argument)}});
    function nativeMutation(n){
      let base=n;while(t.isMemberExpression(base))base=base.object;
      if(t.isIdentifier(base)&&(nativeNames.has(base.name)||['window','globalThis','global','self'].includes(base.name)))
        throw Error('source_watch_native_runtime_mutated');
    }
    const ownerOf=p=>{let o=p.getFunctionParent();while(o?.isArrowFunctionExpression())o=o.getFunctionParent();return o?.node;};
    // A native event parameter must have no script caller/escape. It is not
    // enough that the method happens to be named like an event handler.
    traverse(ast,{MemberExpression(p){if(own(p.node)&&eventOwners.size&&[...eventOwners].some(([m])=>key(m)===p.node.property.name)){
      const name=p.node.property.name;for(const [m]of eventOwners)if(key(m)===name)eventOwners.delete(m);
    }}});
    function primitiveResult(n,path,seen=new Set()){
      if(primitive(n)||t.isBigIntLiteral(n)||t.isTemplateLiteral(n)||t.isBinaryExpression(n))return true;
      if(t.isUnaryExpression(n)&&n.operator!=='delete')return true;
      if(t.isLogicalExpression(n))return primitiveResult(n.left,path,seen)&&primitiveResult(n.right,path,seen);
      if(t.isConditionalExpression(n))return primitiveResult(n.consequent,path,seen)&&primitiveResult(n.alternate,path,seen);
      if(own(n)&&watched.has(n.property.name))return true;
      if(t.isIdentifier(n)&&!seen.has(n.name)){
        const b=path.scope.getBinding(n.name);
        if(b?.constant&&b.kind==='const'&&t.isVariableDeclarator(b.path.node)&&b.path.node.init){
          const next=new Set(seen);next.add(n.name);return primitiveResult(b.path.node.init,b.path,next);
        }
      }
      if(t.isMemberExpression(n)&&!n.computed&&['value','checked'].includes(n.property.name)
        &&t.isMemberExpression(n.object)&&!n.object.computed&&t.isIdentifier(n.object.property,{name:'target'})
        &&t.isIdentifier(n.object.object)){
        const owner=ownerOf(path),event=eventOwners.get(owner),param=event&&path.scope.getBinding(event.parameter);
        return !!event&&n.object.object.name===event.parameter&&param?.kind==='param'&&param.constant
          &&param.path.node===owner.params[0]&&(n.property.name!=='checked'||event.checked);
      }
      return false;
    }
    const writes=[];let createdWrites=false;
    traverse(ast,{
      ThisExpression(p){
        if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node)throw Error('source_watch_instance_escape');
        const n=p.parent;
        if(!n.computed&&n.property.name.startsWith('$')&&n.property.name!=='$emit')throw Error('source_watch_instance_namespace_unproven');
      },
      MemberExpression(p){
        const n=p.node;if(!t.isThisExpression(n.object))return;
        if(n.computed){
          const owner=ownerOf(p),e=p.parent;
          if(!setters.has(key(owner))||owner!==one(methods,key(owner))||!t.isAssignmentExpression(e)||e.left!==n)
            throw Error('source_watch_dynamic_instance_access');
        }else if(setters.has(n.property.name)&&(!p.parentPath.isCallExpression()||p.parent.callee!==n))
          throw Error('source_watch_setter_escape');
      },
      CallExpression(p){const n=p.node;
        if(!own(n.callee)||!setters.has(n.callee.property.name))return;
        if(n.optional||n.arguments.length!==2||!t.isStringLiteral(n.arguments[0])||!fields.has(n.arguments[0].value))
          throw Error('source_watch_write_key_unproven');
        const field=n.arguments[0].value;if(!watched.has(field))return;
        if(!primitiveResult(n.arguments[1],p))throw Error('source_watch_primitive_write_unproven');
        if(created&&n.start>=created.start&&n.end<=created.end)createdWrites=true;
        writes.push({field,line:n.loc.start.line});
      },
      AssignmentExpression(p){checkMutation(p,p.node.left,p.node.right)},
      UpdateExpression(p){checkMutation(p,p.node.argument,null)},
      UnaryExpression(p){if(p.node.operator==='delete')checkMutation(p,p.node.argument,null)}
    });
    function checkMutation(p,left,right){
      let base=left;while(t.isMemberExpression(base)&&t.isMemberExpression(base.object))base=base.object;
      if(!own(base)||!watched.has(base.property.name))return;
      if(left!==base||!t.isAssignmentExpression(p.node,{operator:'='})||!primitiveResult(right,p))
        throw Error('source_watch_nested_or_nonprimitive_mutation');
      if(created&&p.node.start>=created.start&&p.node.end<=created.end)createdWrites=true;
      writes.push({field:base.property.name,line:p.node.loc.start.line});
    }
    if(createdWrites&&one(root,'mounted'))throw Error('source_watch_created_mounted_order_unproven');
    return {contract:'source_internal_primitive_shallow_watch_v1',writes,
      created_writes_watched_state:createdWrites,arbitrary_external_calls_proven:false};
  }
  function sourceSpec(source){
    const block=parse(source);if(block.errors.length||!block.descriptor.script||block.descriptor.scriptSetup)throw Error('source_parse_unproven');
    const ast=parser.parse(block.descriptor.script.content,{sourceType:'unambiguous'}),root=sourceParent(ast),watch=one(root,'watch')?.value,
      data=one(root,'data'),methods=one(root,'methods')?.value;
    if(!safe(root)||!safe(watch)||!safe(methods)||!fn(data)||data.body.body.length!==1
      ||!t.isReturnStatement(data.body.body[0])||!safe(data.body.body[0].argument)||!literal(data.body.body[0].argument)
      ||['mixins','extends','beforeCreate','setup','errorCaptured'].some(k=>one(root,k)))throw Error('source_watch_owner_unproven');
    const initial=data.body.body[0].argument,fields=new Set(initial.properties.map(key).filter(plainKey));
    if([root,initial,methods,one(root,'props')?.value,one(root,'computed')?.value].some(o=>one(o,queue.MARK)))throw Error('source_private_marker_collision');
    for(const name of fields)if(one(methods,name)||one(one(root,'props')?.value,name)||one(one(root,'computed')?.value,name))throw Error('source_state_namespace_collision');
    const setters=new Set(methods.properties.filter(m=>{
      if(!t.isObjectMethod(m)||m.kind!=='method'||m.async||m.generator||m.params.length!==2||m.params.some(p=>!t.isIdentifier(p))
        ||m.params[0].name===m.params[1].name||m.body.directives?.length||m.body.body.length!==1)return false;
      const e=m.body.body[0].expression;
      return t.isExpressionStatement(m.body.body[0])&&t.isAssignmentExpression(e,{operator:'='})&&t.isMemberExpression(e.left)
        &&e.left.computed&&t.isThisExpression(e.left.object)&&t.isIdentifier(e.left.property,{name:m.params[0].name})
        &&t.isIdentifier(e.right,{name:m.params[1].name});
    }).map(key));
    if(!setters.size)throw Error('source_setter_shape_unproven');
    let bad=false;walk(root,(n)=>{if(own(n,queue.MARK))bad=true;
      if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)){
        const left=t.isAssignmentExpression(n)?n.left:n.argument;
        if(t.isMemberExpression(left)&&t.isThisExpression(left.object)&&!left.computed&&setters.has(left.property.name))bad=true;
      }});
    if(bad)throw Error('source_helper_or_private_marker_mutated');
    const rows=watch.properties.map(handler=>{
      const field=key(handler);
      if(!plainKey(field)||!fields.has(field)||!primitive(one(initial,field)?.value)||!fn(handler))throw Error('source_shallow_watch_shape_unproven');
      return {field,handler};
    });
    const observation=primitiveWrites(ast,root,methods,fields,setters,rows,block.descriptor.template?.content??'');
    let generated,payloadProof=null;
    try{generated=queue.build(rows,[...fields],[...setters]);}catch(e){
      if(e.message!=='callback_payload_requires_separate_proof')throw e;
      payloadProof=require('./source_watch_record_payload_semantics.cjs')(require).prove(ast,root,rows,fields,setters,initial);
      generated=queue.build(rows,[...fields],[...setters],payloadProof);
    }
    if(payloadProof)observation.payload_proof=payloadProof.scope;
    return {ast,root,rows,fields,setters,initial,generated,observation,payloadProof,created:one(root,'created')};
  }
  function plan(source,code,repair=false){
    try{
      const spec=sourceSpec(source),block=parse(code),script=block.descriptor.script;
      if(block.errors.length||!script||block.descriptor.scriptSetup)throw Error('target_parse_unproven');
      const ast=parser.parse(script.content,{sourceType:'unambiguous'}),root=parentOf(ast);
      if(!safe(root)||['mixins','extends','watch'].some(k=>one(root,k)))throw Error('target_owner_unproven');
      let scope;traverse(ast,{Program(p){scope=p.scope;p.stop()}});
      const binding=scope.getBinding('san'),init=binding?.path.node.init;
      if(scope.getBinding('module')||scope.getBinding('require')||scope.getBinding('Promise')||!binding?.constant||binding.kind!=='const'
        ||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1
        ||!t.isStringLiteral(init.arguments[0],{value:'san'}))throw Error('target_runtime_binding_unproven');
      if(spec.payloadProof&&['Object','Math','Number'].some(name=>scope.getBinding(name)))throw Error('target_watch_payload_native_shadowed');
      const factory=one(root,'initData'),inited=one(root,'inited');
      if(!fn(factory)||factory.body.body.length!==1||!t.isReturnStatement(factory.body.body[0])||!safe(factory.body.body[0].argument)
        ||!fn(inited))throw Error('target_state_or_initialization_unproven');
      const prefix=inited.body.body[0],groupPresent=prefix&&same(prefix,spec.generated.block),dispose=one(root,'disposed');
      traverse(ast,{ReferencedIdentifier(p){if(p.node.name==='Promise'&&!p.scope.getBinding('Promise')
        &&!(groupPresent&&p.node.start>=prefix.start&&p.node.end<=prefix.end))
          throw Error('target_watch_scheduler_native_dependency_unproven');
      }});
      if(one(root,queue.MARK)||one(factory.body.body[0].argument,queue.MARK)||dispose&&!fn(dispose))throw Error('target_private_marker_or_cleanup_collision');
      let markerRefs=0;walk(root,n=>{if(own(n,queue.MARK))markerRefs++});
      if(groupPresent?markerRefs!==2||!dispose||!same(dispose.body.body[0],spec.generated.cleanup):markerRefs!==0)throw Error('target_scheduler_prefix_or_cleanup_unproven');
      for(const row of spec.rows)if(!same(one(spec.initial,row.field)?.value,one(factory.body.body[0].argument,row.field)?.value))throw Error('target_initial_watched_value_changed');
      for(const name of spec.setters){
        const m=one(root,name),s=one(one(spec.root,'methods')?.value,name);
        if(!t.isObjectMethod(m)||m.kind!=='method'||m.async||m.generator||m.params.length!==2
          ||m.params.some(p=>!t.isIdentifier(p))||m.body.body.length!==1)throw Error('target_setter_changed');
        const expected=parser.parseExpression('({'+name+'('+m.params.map(p=>p.name).join(',')+'){this.data.set('+m.params.map(p=>p.name).join(',')+')}})').properties[0];
        if(!same(expected.body,m.body)||!s)throw Error('target_setter_changed');
      }
      const expectedHandlers=new Map(spec.rows.map(row=>[row.field,queue.lowerHandler(row.handler,spec.fields,spec.setters,new Set(spec.rows.map(r=>r.field)),spec.payloadProof)]));
      const callbackBody=n=>t.isObjectMethod(n)&&fn(n)?n.body
        :(t.isArrowFunctionExpression(n)||t.isFunctionExpression(n))&&!n.async&&!n.generator&&!n.params.length&&t.isBlockStatement(n.body)?n.body:null;
      // Only erase a single-use local alias in the comparison projection. The
      // full resulting callback must still equal the lowered source body; the
      // emitted scheduler always contains that complete source-derived body.
      function canonicalCallback(n){
        if(!spec.payloadProof)return n;
        const copy=t.cloneNode(n,true);
        function visit(s){
          if(t.isBlockStatement(s)){
            s.body=s.body.map(visit);
            const [a,b]=s.body,d=t.isVariableDeclaration(a,{kind:'const'})&&a.declarations.length===1&&a.declarations[0],c=b?.expression;
            if(s.body.length===2&&d&&t.isIdentifier(d.id)&&d.init&&t.isExpressionStatement(b)
              &&t.isCallExpression(c)&&c.arguments.length===2&&t.isIdentifier(c.arguments[1],{name:d.id.name})
              &&t.isMemberExpression(c.callee)&&t.isIdentifier(c.callee.property,{name:'set'})
              &&t.isMemberExpression(c.callee.object)&&own(c.callee.object,'data')){
              c.arguments[1]=d.init;s.body=[b];
            }
          }else if(t.isIfStatement(s)){
            s.consequent=visit(s.consequent);if(s.alternate)s.alternate=visit(s.alternate);
            for(const k of ['consequent','alternate'])if(t.isBlockStatement(s[k])&&s[k].body.length===1&&t.isExpressionStatement(s[k].body[0]))s[k]=s[k].body[0];
          }
          return s;
        }
        return visit(copy);
      }
      const callbackMatches=(expected,actual)=>actual&&same(canonicalCallback(expected),canonicalCallback(actual));
      const matchedRegistrations=[];let bad=false;
      traverse(ast,{MemberExpression(p){
        if(p.node.start>=root.start&&p.node.end<=root.end&&own(p.node,'watch')
          &&!(p.parentPath.isCallExpression()&&p.parent.callee===p.node))bad=true;
      }});
      walk(root,n=>{
        if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})){
          let left=n.left??n.argument;
          while(t.isMemberExpression(left)&&t.isMemberExpression(left.object))left=left.object;
          if(own(left)&&(['data','watch'].includes(left.property.name)||spec.setters.has(left.property.name)))bad=true;
          if(spec.payloadProof){let base=n.left??n.argument;while(t.isMemberExpression(base))base=base.object;
            if(t.isIdentifier(base)&&['Object','Math','Number','Promise','window','globalThis','self'].includes(base.name))bad=true;}
        }
      });
      traverse(ast,{CallExpression(p){const n=p.node;if(n.start<root.start||n.end>root.end||!own(n.callee,'watch'))return;
        if(groupPresent&&n.start>=prefix.start&&n.end<=prefix.end)return;
        const owner=p.getFunctionParent(),st=p.parentPath,field=n.arguments[0]?.value;
        if(!owner?.isObjectMethod()||owner.node!==inited||!st.isExpressionStatement()||st.parent!==inited.body||n.optional
          ||n.arguments.length!==2||!t.isStringLiteral(n.arguments[0])||!expectedHandlers.has(field)
          ||!callbackMatches(expectedHandlers.get(field),callbackBody(n.arguments[1])))bad=true;
        else matchedRegistrations.push({field,statement:st.node});
      }});
      if(spec.payloadProof)traverse(ast,{CallExpression(p){const n=p.node,c=n.callee;
        if(t.isMemberExpression(c)&&!c.computed&&t.isIdentifier(c.object)&&['Object','Reflect'].includes(c.object.name)
          &&!(t.isIdentifier(c.object,{name:'Object'})&&t.isIdentifier(c.property,{name:'assign'})
            &&t.isObjectExpression(n.arguments[0])&&!n.arguments[0].properties.length))bad=true;
      },ReferencedIdentifier(p){
        if(!['Object','Math','Number'].includes(p.node.name)||p.scope.getBinding(p.node.name))return;
        const parent=p.parentPath,n=parent.node;
        if(p.node.name==='Number'&&parent.isCallExpression()&&n.callee===p.node)return;
        if(parent.isMemberExpression()&&!n.computed&&n.object===p.node&&parent.parentPath.isCallExpression()
          &&parent.parentPath.node.callee===n&&(p.node.name==='Object'&&n.property.name==='assign'
            ||p.node.name==='Math'&&['round','floor','ceil','trunc','abs','min','max','pow'].includes(n.property.name)))return;
        bad=true;
      }});
      if(bad||new Set(matchedRegistrations.map(r=>r.field)).size!==matchedRegistrations.length)throw Error('target_watch_callback_or_owner_changed');
      if(groupPresent&&matchedRegistrations.length)throw Error('target_duplicate_generated_and_direct_watchers');
      const ignored=one(root,'watchers');
      if(ignored){
        if(!t.isObjectProperty(ignored)||!t.isObjectExpression(ignored.value))throw Error('target_ignored_watchers_unproven');
        for(const p of ignored.value.properties){
          const field=key(p);let callback=p;
          if(t.isObjectProperty(p)&&safe(p.value)){
            const o=p.value;
            if(o.properties.some(q=>!['handler','immediate','deep'].includes(key(q)))
              ||['immediate','deep'].some(k=>one(o,k)&&!t.isBooleanLiteral(one(o,k).value,{value:false})))throw Error('target_ignored_watch_options_changed');
            callback=one(o,'handler');
          }
          if(!expectedHandlers.has(field)||!callbackMatches(expectedHandlers.get(field),callbackBody(callback)))throw Error('target_ignored_callback_changed');
        }
      }
      const created=spec.created;
      if(created&&!fn(created))throw Error('source_created_shape_unproven');
      const natives=new Set(['Object','Array','Math','Number','String','Boolean','JSON','Date','Promise','undefined','NaN','Infinity']);
      for(const [tree,hook]of [[spec.ast,created],[ast,inited]])if(hook){
        traverse(tree,{ReferencedIdentifier(p){if(p.node.start<hook.start||p.node.end>hook.end)return;
          const b=p.scope.getBinding(p.node.name);
          if(b?(b.path.node.start<hook.start||b.path.node.end>hook.end):!natives.has(p.node.name))bad=true;
        }});
      }
      if(bad)throw Error('created_external_capture_unproven');
      const reads=new Set([...spec.fields,...(one(spec.root,'props')?.value?.properties??[]).map(key)]);
      function lower(n,parent=null){
        if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(v=>lower(v,parent));
        if(t.isFunction(n)&&!t.isArrowFunctionExpression(n))throw Error('created_receiver_unproven');
        if(t.isCallExpression(n)&&own(n.callee)&&spec.setters.has(n.callee.property.name)){
          if(n.optional||!t.isExpressionStatement(parent)||n.arguments.length!==2||!t.isStringLiteral(n.arguments[0])||!spec.fields.has(n.arguments[0].value))throw Error('created_write_unproven');
          return t.callExpression(parser.parseExpression('this.data.set'),n.arguments.map(a=>lower(a,n)));
        }
        if(t.isMemberExpression(n)&&t.isThisExpression(n.object)){
          if(n.computed||!reads.has(n.property.name))throw Error('created_read_unproven');
          return t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(n.property.name)]);
        }
        if(t.isThisExpression(n))throw Error('created_receiver_escape');
        const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=lower(v,n);return out;
      }
      const remaining=inited.body.body.filter(st=>st!==(groupPresent?prefix:null)&&!matchedRegistrations.some(r=>r.statement===st));
      if(!same(created?lower(created.body):t.blockStatement([]),t.blockStatement(remaining)))throw Error('complete_created_body_not_source_matched');
      let proposed=code;const changes=[];
      if(repair&&!groupPresent){
        const base=script.loc.start.offset,edits=[{start:base+inited.body.start,end:base+inited.body.end,
          text:'{'+spec.generated.code+'\n'+remaining.map(st=>script.content.slice(st.start,st.end)).join('\n')+'}'}];
        if(dispose)edits.push({start:base+dispose.body.start+1,end:base+dispose.body.start+1,text:generate(spec.generated.cleanup).code});
        else edits.push({start:base+root.start+1,end:base+root.start+1,text:'disposed(){'+generate(spec.generated.cleanup).code+'},'});
        if(ignored){
          const index=root.properties.indexOf(ignored),previous=root.properties[index-1],next=root.properties[index+1];
          if(previous&&/^\s*,\s*$/.test(script.content.slice(previous.end,ignored.start)))edits.push({start:base+previous.end,end:base+ignored.end,text:''});
          else if(next&&/^\s*,\s*$/.test(script.content.slice(ignored.end,next.start)))edits.push({start:base+ignored.start,end:base+next.start,text:''});
          else throw Error('ignored_watchers_property_boundary_unproven');
        }
        edits.sort((a,b)=>b.start-a.start);
        for(let i=1;i<edits.length;i++)if(edits[i].end>edits[i-1].start)throw Error('overlapping_shallow_watch_edits');
        for(const e of edits)proposed=proposed.slice(0,e.start)+e.text+proposed.slice(e.end);
        parser.parse(parse(proposed).descriptor.script.content,{sourceType:'unambiguous'});
        changes.push('staged_source_owned_default_shallow_watch_fifo_group_v7');
      }
      return {eligible:true,production_admission:false,source_watch_fields:spec.rows.map(r=>r.field),
        existing_registrations:matchedRegistrations.length,ignored_watchers_present:!!ignored,
        source_callback_payloads_preserved:true,source_created_body_matched:true,observation:spec.observation,
        scheduler:spec.generated.scope,existing_generated_group:!!groupPresent,code:proposed,changes,
        needs_production_caller_and_lifecycle_integration:true};
    }catch(e){return {eligible:false,production_admission:false,reason:e.message};}
  }
  return {sourceSpec,plan};
};
