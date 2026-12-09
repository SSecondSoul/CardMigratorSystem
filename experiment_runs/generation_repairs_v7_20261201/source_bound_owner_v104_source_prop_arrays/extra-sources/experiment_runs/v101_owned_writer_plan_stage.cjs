'use strict';
// A repair proposal for MODEL-PRODUCED methods, not a component compiler.
// Restore source-owned mutation semantics only after a complete method match.
// Runtime ownership, callbacks, hooks and whole-artifact reentry remain gates.
const path=require('node:path'),crypto=require('node:crypto'),
  engine=require('node:module').createRequire(path.join(__dirname,'../migration_system/engine/package.json')),
  {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),
  traverse=engine('@babel/traverse').default,generate=engine('@babel/generator').default,
  h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),
  {key,parentOf}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
  {normalize}=engine('./migration_pipeline/utils/source_parent_watch_semantics.cjs');
const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object),
  staticKey=n=>t.isIdentifier(n)&&n.name||t.isStringLiteral(n)&&n.value,
  tree=m=>t.file(t.program([t.expressionStatement(t.objectExpression([JSON.parse(JSON.stringify(m))]))])),
  print=n=>generate(h.clean(n),{compact:true,comments:false}).code;
function canonical(method){
  const file=tree(method),fn=file.program.body[0].expression.properties[0],bindings=[],names=new Set();
  fn.key=t.identifier('__method');fn.computed=false;
  traverse(file,{Identifier(p){names.add(p.node.name)},BindingIdentifier(p){const b=p.scope.getBinding(p.node.name);if(b&&!bindings.includes(b))bindings.push(b)}});
  let prefix='__writerAlpha';while([...names].some(name=>name.startsWith(prefix)))prefix+='_';
  bindings.forEach((b,i)=>b.scope.rename(b.identifier.name,prefix+i));
  return print(file);
}
function restored(method,fields,source){
  // The legacy parent-watch normalizer reserves data/watch as instance names.
  // Here they can legitimately be Source state/prop keys (e.g. chart data).
  // Convert only literal, declared native San accessors before reusing its
  // alias/temporary normalization; keep runtime and business namespaces apart.
  const pre=tree(method);
  traverse(pre,{CallExpression:{exit(p){const n=p.node,c=n.callee;
    if(!t.isMemberExpression(c)||c.computed||!own(c.object)||c.object.property.name!=='data'||!t.isStringLiteral(n.arguments[0]))return;
    const parts=n.arguments[0].value.split('.');
    if(!fields.has(parts[0])||parts.some(part=>!/^[A-Za-z_$][\w$]*$/.test(part)||['__proto__','constructor','prototype'].includes(part)))return;
    const member=parts.reduce((object,part)=>t.memberExpression(object,t.identifier(part)),t.thisExpression());
    if(c.property.name==='get'&&n.arguments.length===1)p.replaceWith(member);
    if(c.property.name==='set'&&n.arguments.length===2)p.replaceWith(t.assignmentExpression('=',member,n.arguments[1]));
  }}});
  const file=tree(normalize(pre.program.body[0].expression.properties[0],fields));
  const sourceInitials=new Set();h.walk(source.body,n=>{
    if(t.isAssignmentExpression(n,{operator:'='})&&own(n.left)&&t.isArrayExpression(n.right)&&!n.right.elements.length)sourceInitials.add(n.left.property.name);
  });
  // Cloning is not waived as equivalent. These are candidate inverse repairs;
  // only the final exact Source method comparison can admit the proposal.
  traverse(file,{BlockStatement:{exit(block){
    const statements=block.get('body');
    for(let i=0;i<statements.length;i++){
      const declaration=statements[i];
      if(!declaration.isVariableDeclaration({kind:'const'})||declaration.node.declarations.length!==1)continue;
      const item=declaration.node.declarations[0];if(!t.isIdentifier(item.id))continue;
      let root=null,empty=t.isArrayExpression(item.init)&&!item.init.elements.length;
      if(t.isArrayExpression(item.init)&&item.init.elements.length===1&&t.isSpreadElement(item.init.elements[0]))root=item.init.elements[0].argument;
      if(t.isObjectExpression(item.init)&&item.init.properties.length===1&&t.isSpreadElement(item.init.properties[0]))root=item.init.properties[0].argument;
      if(t.isCallExpression(item.init)&&t.isMemberExpression(item.init.callee)&&!item.init.callee.computed
        &&t.isIdentifier(item.init.callee.property,{name:'slice'})&&!item.init.arguments.length)root=item.init.callee.object;
      const binding=declaration.scope.getBinding(item.id.name);if(!binding?.constant)continue;
      if(empty){
        const candidates=binding.referencePaths.filter(ref=>ref.parentPath.isAssignmentExpression({operator:'='})&&ref.key==='right'
          &&own(ref.parentPath.node.left)&&fields.has(ref.parentPath.node.left.property.name)&&ref.parentPath.parentPath.isExpressionStatement());
        if(candidates.length===1)root=candidates[0].parentPath.node.left;
      }
      if(!own(root)||!fields.has(root.property.name))continue;
      const commits=binding.referencePaths.filter(ref=>ref.parentPath.isAssignmentExpression({operator:'='})&&ref.key==='right'
        &&print(ref.parentPath.node.left)===print(root)&&ref.parentPath.parentPath.isExpressionStatement());
      if(commits.length!==1)continue;
      const commit=commits[0];
      // Escaping/post-commit aliases require a different identity proof.
      if(binding.referencePaths.some(ref=>ref.node.start<declaration.node.end||ref.node.end>commit.parentPath.parentPath.node.end))continue;
      for(const ref of binding.referencePaths)if(ref!==commit)ref.replaceWith(t.cloneNode(root,true));
      commit.parentPath.parentPath.remove();
      if(empty&&sourceInitials.has(root.property.name))declaration.replaceWith(t.expressionStatement(t.assignmentExpression('=',t.cloneNode(root,true),t.arrayExpression([]))));
      else declaration.remove();
    }
  }}});
  // Expand a captured ordinary member read only in this proposed repair. The
  // final full Source body match decides whether fresh reads are actually the
  // required Source behavior; this is not a general alias-equivalence claim.
  traverse(file,{VariableDeclaration(p){
    if(p.node.kind!=='const'||p.node.declarations.length!==1)return;
    const d=p.node.declarations[0];if(!t.isIdentifier(d.id)||!t.isMemberExpression(d.init))return;
    let root=d.init;while(t.isMemberExpression(root)&&!own(root)){
      if(root.computed&&!t.isStringLiteral(root.property)&&!t.isNumericLiteral(root.property))return;
      root=root.object;
    }
    if(!own(root)||!fields.has(root.property.name))return;
    const binding=p.scope.getBinding(d.id.name);if(!binding?.constant)return;
    for(const ref of binding.referencePaths)ref.replaceWith(t.cloneNode(d.init,true));p.remove();
  }});
  const prefixUpdates=new Set();h.walk(source.body,n=>{
    if(t.isUpdateExpression(n)&&n.prefix&&own(n.argument))prefixUpdates.add(n.argument.property.name+':'+n.operator);
  });
  traverse(file,{BlockStatement(block){const statements=block.get('body');for(let i=0;i<statements.length-1;i++){
    const first=statements[i],next=statements[i+1];if(!first.node||!next.node)continue;
    const decl=first.node.declarations?.[0],write=next.node.expression;
    if(!first.isVariableDeclaration({kind:'const'})||first.node.declarations.length!==1||!t.isObjectExpression(decl?.init)
      ||!t.isAssignmentExpression(write,{operator:'='})||!own(write.left)||!t.isBinaryExpression(write.right)
      ||!['+','-'].includes(write.right.operator)||print(write.right.left)!==print(write.left)||!t.isNumericLiteral(write.right.right,{value:1}))continue;
    const operator=write.right.operator==='+'?'++':'--';if(!prefixUpdates.has(write.left.property.name+':'+operator))continue;
    const matches=decl.init.properties.filter(prop=>t.isObjectProperty(prop)&&print(prop.value)===print(write.right));
    if(matches.length!==1)continue;
    matches[0].value=t.updateExpression(operator,t.cloneNode(write.left,true),true);next.remove();
  }}});
  // Match array identity-changing rewrites against the Source operation in the
  // complete method. There is no component/method-name whitelist.
  const sourceOperations=new Set();h.walk(source.body,n=>{
    if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed)
      sourceOperations.add(print(n.callee.object)+':'+staticKey(n.callee.property));
  });
  traverse(file,{AssignmentExpression:{exit(p){const n=p.node;
    if(n.operator!=='='||!own(n.left)||!p.parentPath.isExpressionStatement()||!t.isObjectExpression(n.right)
      ||n.right.properties.length!==2||!t.isSpreadElement(n.right.properties[0])||print(n.right.properties[0].argument)!==print(n.left))return;
    const prop=n.right.properties[1];if(!t.isObjectProperty(prop)||prop.method||prop.computed||!['Identifier','StringLiteral'].includes(prop.key.type))return;
    const property=staticKey(prop.key);if(['__proto__','prototype','constructor'].includes(property))return;
    p.replaceWith(t.assignmentExpression('=',t.memberExpression(n.left,t.stringLiteral(property),true),prop.value));
  }}});
  // Dot and literal bracket members refer to the same ordinary own property.
  // Canonicalize the generated repair, not arbitrary computed-key domains.
  traverse(file,{MemberExpression(p){if(p.node.computed&&t.isStringLiteral(p.node.property)&&/^[A-Za-z_$][\w$]*$/.test(p.node.property.value)){
    p.node.property=t.identifier(p.node.property.value);p.node.computed=false;
  }}});
  traverse(file,{AssignmentExpression(p){const n=p.node;
    if(n.operator!=='='||!t.isMemberExpression(n.left)||!p.parentPath.isExpressionStatement())return;
    const field=print(n.left),right=n.right;
    if(t.isArrayExpression(right)){
      const xs=right.elements,head=xs[0],tail=xs.at(-1);
      let operation,args;
      if(t.isSpreadElement(head)&&print(head.argument)===print(n.left)&&xs.slice(1).every(x=>x&&!t.isSpreadElement(x))){operation='push';args=xs.slice(1)}
      else if(t.isSpreadElement(tail)&&print(tail.argument)===print(n.left)&&xs.slice(0,-1).every(x=>x&&!t.isSpreadElement(x))){operation='unshift';args=xs.slice(0,-1)}
      if(operation&&args.length&&sourceOperations.has(field+':'+operation))p.replaceWith(t.callExpression(t.memberExpression(n.left,t.identifier(operation)),args));
    }else if(t.isCallExpression(right)&&t.isMemberExpression(right.callee)&&!right.callee.computed
      &&t.isIdentifier(right.callee.property,{name:'slice'})&&print(right.callee.object)===print(n.left)
      &&right.arguments.length===1&&t.isNumericLiteral(right.arguments[0],{value:1})&&sourceOperations.has(field+':shift'))
      p.replaceWith(t.callExpression(t.memberExpression(n.left,t.identifier('shift')),[]));
  }});
  // Native aliases are restored only in their supported Source contexts. Return
  // value/escaped $emit contracts are deliberately not covered by this mapping.
  let sourceElement=false;h.walk(source.body,n=>{if(own(n)&&n.property.name==='$el')sourceElement=true});
  traverse(file,{MemberExpression(p){if(sourceElement&&!fields.has('el')&&own(p.node)&&p.node.property.name==='el')p.node.property=t.identifier('$el')},
    CallExpression(p){if(own(p.node.callee)&&p.node.callee.property.name==='fire'&&p.parentPath.isExpressionStatement())p.node.callee.property=t.identifier('$emit')}});
  // Restore the public async completion contract lost when an awaited timer is
  // rewritten as a trailing callback. Require the complete reconstructed body.
  const proposed=file.program.body[0].expression.properties[0];
  if(source.async&&!proposed.async){
    const last=proposed.body.body.at(-1),call=last?.expression,awaits=source.body.body.filter(s=>t.isExpressionStatement(s)&&t.isAwaitExpression(s.expression));
    if(awaits.length===1&&t.isCallExpression(call)&&t.isIdentifier(call.callee,{name:'setTimeout'})&&call.arguments.length===2
      &&t.isArrowFunctionExpression(call.arguments[0])&&!call.arguments[0].async&&!call.arguments[0].params.length&&t.isBlockStatement(call.arguments[0].body)){
      const awaited=awaits[0].expression.argument,executor=awaited?.arguments?.[0],delay=executor?.body;
      if(t.isNewExpression(awaited)&&t.isIdentifier(awaited.callee,{name:'Promise'})&&awaited.arguments.length===1
        &&t.isArrowFunctionExpression(executor)&&executor.params.length===1&&t.isIdentifier(executor.params[0])
        &&t.isCallExpression(delay)&&t.isIdentifier(delay.callee,{name:'setTimeout'})&&delay.arguments.length===2
        &&t.isIdentifier(delay.arguments[0],{name:executor.params[0].name})&&t.isNumericLiteral(delay.arguments[1])
        &&print(delay.arguments[1])===print(call.arguments[1])){
        proposed.async=true;proposed.body.body.splice(proposed.body.body.length-1,1,t.cloneNode(awaits[0],true),...call.arguments[0].body.body);
      }
    }
    // A second model spelling returns the delay promise's .then(callback).
    // Retain its rejection/return contract by restoring async/await only when
    // the awaited promise and the complete reconstructed body both match.
    const chained=last?.argument;
    if(!proposed.async&&awaits.length===1&&t.isReturnStatement(last)&&t.isCallExpression(chained)
      &&t.isMemberExpression(chained.callee)&&!chained.callee.computed&&t.isIdentifier(chained.callee.property,{name:'then'})
      &&chained.arguments.length===1&&t.isArrowFunctionExpression(chained.arguments[0])&&!chained.arguments[0].async
      &&!chained.arguments[0].params.length&&t.isBlockStatement(chained.arguments[0].body)){
      const awaited=awaits[0].expression.argument,returned=chained.callee.object,
        wrapper=value=>t.objectMethod('method',t.identifier('promise'),[],t.blockStatement([t.returnStatement(t.cloneNode(value,true))]));
      if(t.isNewExpression(awaited)&&t.isIdentifier(awaited.callee,{name:'Promise'})&&awaited.arguments.length===1
        &&canonical(wrapper(awaited))===canonical(wrapper(returned))){
        proposed.async=true;proposed.body.body.splice(proposed.body.body.length-1,1,t.cloneNode(awaits[0],true),...chained.arguments[0].body.body);
      }
    }
  }
  return proposed;
}
function lower(method,fields,owned,runtimeName){
  const file=tree(method),aliases=new Set(),operations=[];let root;
  traverse(file,{ObjectMethod(p){root=p;p.stop()}});
  const bound=new Set(owned),nativeReceivers=new WeakSet(),nativeData=()=>{
    const node=t.memberExpression(t.thisExpression(),t.identifier('data'));nativeReceivers.add(node);return node;
  },get=field=>t.callExpression(t.memberExpression(nativeData(),t.identifier('get')),[t.stringLiteral(field)]),
    call=(name,args)=>t.callExpression(t.memberExpression(t.memberExpression(t.thisExpression(),t.identifier(runtimeName)),t.identifier(name)),args),
    rooted=node=>own(node)?bound.has(node.property.name):t.isMemberExpression(node)?rooted(node.object):false;
  function fromOwned(p){
    const n=p.node;
    if(rooted(n))return true;
    if(t.isIdentifier(n))return aliases.has(p.scope.getBinding(n.name));
    if(t.isMemberExpression(n))return fromOwned(p.get('object'));
    if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&['find','at','splice','shift','pop'].includes(n.callee.property.name))return fromOwned(p.get('callee.object'));
    return false;
  }
  // Only aliases of source-owned records/arrays are instrumented. Parameters,
  // ordinary local copies and arbitrary external objects are not assumed owned.
  let changed=true;while(changed){changed=false;
    root.traverse({VariableDeclarator(p){if(!t.isIdentifier(p.node.id)||!p.node.init||p.parent.kind!=='const')return;
      const b=p.scope.getBinding(p.node.id.name);if(b?.constant&&!aliases.has(b)&&fromOwned(p.get('init'))){aliases.add(b);changed=true}}});
  }
  root.traverse({
    AssignmentExpression:{enter(p){const n=p.node;if(!t.isMemberExpression(n.left))return;
      const member=p.get('left');if(own(n.left)&&fields.has(n.left.property.name)){
        const field=n.left.property.name;
        if(!bound.has(field))throw Error('owned_writer_prop_or_computed_root_write_unproven');
        if(n.operator!=='=')throw Error('owned_writer_root_assignment_operator_unproven');
        operations.push({kind:'root_set',field});
        p.replaceWith(t.callExpression(t.memberExpression(nativeData(),t.identifier('set')),[t.stringLiteral(field),n.right]));return;
      }
      if(!fromOwned(member.get('object')))return;
      if(n.operator!=='=')throw Error('owned_writer_nested_assignment_operator_unproven');
      const property=n.left.computed?n.left.property:t.stringLiteral(n.left.property.name);
      if(t.isStringLiteral(property)&&['__proto__','constructor','prototype'].includes(property.value))throw Error('owned_writer_reflective_key_unproven');
      operations.push({kind:'owned_record_set',dynamic_key:n.left.computed&&!t.isLiteral(property)});
      p.replaceWith(call('set',[n.left.object,property,n.right]));
    }},
    UpdateExpression:{enter(p){const n=p.node;
      if(own(n.argument)&&fields.has(n.argument.property.name)){
        if(!bound.has(n.argument.property.name))throw Error('owned_writer_prop_or_computed_root_write_unproven');
        operations.push({kind:'root_update',field:n.argument.property.name});
        p.replaceWith(call('updateRoot',[t.thisExpression(),t.stringLiteral(n.argument.property.name),t.stringLiteral(n.operator),t.booleanLiteral(n.prefix)]));
      }else if(t.isMemberExpression(n.argument)&&fromOwned(p.get('argument.object'))){
        operations.push({kind:'owned_record_update'});
        p.replaceWith(call('update',[n.argument.object,n.argument.computed?n.argument.property:t.stringLiteral(n.argument.property.name),t.stringLiteral(n.operator),t.booleanLiteral(n.prefix)]));
      }
    }},
    CallExpression:{enter(p){const n=p.node,c=n.callee;
      if(!t.isMemberExpression(c)||c.computed||!['push','unshift','splice','pop','shift','sort','reverse'].includes(c.property.name)||!fromOwned(p.get('callee.object')))return;
      if(n.arguments.some(t.isSpreadElement))throw Error('owned_writer_spread_array_arguments_unproven');
      if(c.property.name==='sort'){
        const compare=n.arguments[0];
        if(n.arguments.length!==1||!t.isArrowFunctionExpression(compare)||compare.async||compare.params.length!==2
          ||compare.params.some(param=>!t.isIdentifier(param))||!t.isBinaryExpression(compare.body,{operator:'-'})
          ||![compare.body.left,compare.body.right].every(value=>t.isMemberExpression(value)&&!value.computed&&t.isIdentifier(value.object)
            &&compare.params.some(param=>param.name===value.object.name)&&!['__proto__','constructor','prototype'].includes(value.property.name)))
          throw Error('owned_writer_pure_numeric_comparator_required');
      }
      operations.push({kind:'owned_array_'+c.property.name});
      p.replaceWith(call('array',[t.stringLiteral(c.property.name),c.object,t.arrayExpression(n.arguments)]));
    }},
    MemberExpression:{exit(p){if(own(p.node)&&p.node.property.name==='$el'){p.node.property=t.identifier('el');return;}
      if(own(p.node)&&p.node.property.name==='$emit'&&p.parentPath.isCallExpression()&&p.parentPath.parentPath.isExpressionStatement()){
        p.node.property=t.identifier('fire');return;
      }
      if(!nativeReceivers.has(p.node)&&own(p.node)&&fields.has(p.node.property.name)){
      p.replaceWith(get(p.node.property.name));p.skip();
    }}}
  });
  return {method:root.node,operations};
}
function plan(source,code){
  const result={eligible:false,production_admission:false,code,methods:[],reviews:[],owners:[],
    source_watchers_or_lifecycles_proven:false,whole_artifact_reentry_proven:false,arbitrary_external_public_keys_proven:false};
  try{
    const s=parse(source),d=parse(code);
    if(s.errors.length||d.errors.length||!s.descriptor.script||!d.descriptor.script||s.descriptor.scriptSetup||d.descriptor.scriptSetup)throw Error('owned_writer_ordinary_sfc_pair_required');
    const sa=parser.parse(s.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),
      base=d.descriptor.script.loc.start.offset,queue=[{source:h.sourceParent(sa),target:parentOf(ta),path:'parent'}],edits=[];
    const intrinsics=new Set(['Date','Math','Array','Object','Number','String','Boolean','JSON']);
    for(const ast of [sa,ta]){
      let modules=0,escape=false;
      traverse(ast,{Program(p){if([...intrinsics].some(name=>p.scope.hasOwnBinding(name)))throw Error('owned_writer_intrinsic_binding_unproven')},
        ReferencedIdentifier(p){if(p.node.name==='module'&&!p.scope.getBinding('module'))modules++;if(p.node.name==='exports'&&!p.scope.getBinding('exports'))escape=true},
        AssignmentExpression(p){checkIntrinsic(p.node.left)},UpdateExpression(p){checkIntrinsic(p.node.argument)},UnaryExpression(p){if(p.node.operator==='delete')checkIntrinsic(p.node.argument)}});
      if(escape||modules!==(ast.program.body.some(t.isExportDefaultDeclaration)?0:1))throw Error('owned_writer_export_namespace_escape_unproven');
    }
    function checkIntrinsic(node){while(t.isMemberExpression(node))node=node.object;
      if(t.isIdentifier(node)&&intrinsics.has(node.name))throw Error('owned_writer_intrinsic_mutation_unproven');}
    let runtimeName='__sourceOwnedWriter_'+crypto.createHash('sha256').update(source).digest('hex').slice(0,14);
    while((source+code).includes(runtimeName))runtimeName+='_';
    for(const owner of queue){
      if(!h.safe(owner.source)||!h.safe(owner.target))throw Error('owned_writer_owner_pair_required');
      const factory=h.one(owner.source,'data'),value=factory?.body?.body?.[0]?.argument,fields=h.declared(owner.source,true),owned=[];
      for(const getter of h.one(owner.source,'computed')?.value?.properties??[])fields.add(key(getter));
      if(factory){if(!t.isObjectMethod(factory)||factory.body.body.length!==1||!h.safe(value))throw Error('owned_writer_simple_data_factory_required');
        for(const item of value.properties)owned.push(key(item));}
      if([...fields].some(name=>['__proto__','constructor','prototype'].includes(name)))throw Error('owned_writer_reflective_namespace_collision');
      result.owners.push({path:owner.path,owned_fields:owned});
      const methods=h.one(owner.source,'methods')?.value;
      for(const sm of methods?.properties??[]){
        if(!t.isObjectMethod(sm)||sm.kind!=='method'||sm.generator)continue;
        const label=key(sm),targetLabel=label==='initData'?'initDataImpl':label,tm=h.one(owner.target,targetLabel);
        if(!t.isObjectMethod(tm))continue;
        let writes=false;h.walk(sm.body,n=>{
          const receiver=t.isAssignmentExpression(n)?n.left:t.isUpdateExpression(n)?n.argument:
            t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&['push','unshift','splice','pop','shift','sort','reverse'].includes(staticKey(n.callee.property))?n.callee.object:null;
          if(receiver)writes=true;
        });
        const asyncCompletionRepair=sm.async&&!tm.async;
        if(!writes&&!asyncCompletionRepair)continue;
        const proposed=restored(tm,fields,sm),expected=normalize(sm,fields);
        if(canonical(proposed)!==canonical(expected)){result.reviews.push({path:owner.path,method:label,reason:'owned_writer_complete_body_mismatch'});continue;}
        try{
          const lowered=lower(proposed,fields,owned,runtimeName);if(!lowered.operations.length&&!asyncCompletionRepair)continue;
          lowered.method.key=t.cloneNode(tm.key,true);
          edits.push({start:base+tm.start,end:base+tm.end,text:generate(lowered.method,{comments:false}).code});
          result.methods.push({path:owner.path,method:label,target_method:targetLabel,operations:lowered.operations,
            async_completion_contract_restored:asyncCompletionRepair,
            complete_source_target_body_match:true,repair_restores_source_identity_not_a_clone_equivalence_waiver:true});
        }catch(error){result.reviews.push({path:owner.path,method:label,reason:error.message});}
      }
      const registry=h.one(owner.source,'components')?.value;
      if(h.safe(registry))for(const item of registry.properties){const tag=key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,owner.source,tag,false),b=h.registered(ta,owner.target,tag,true);
        if(!a||!b)throw Error('owned_writer_registered_pair_required');queue.push({source:a.object,target:b.object,path:owner.path+'.components.'+tag});}
    }
    edits.sort((a,b)=>b.start-a.start);
    if(edits.some((e,i)=>i&&e.end>edits[i-1].start))throw Error('owned_writer_overlapping_method_edits');
    let candidate=code;for(const e of edits)candidate=candidate.slice(0,e.start)+e.text+candidate.slice(e.end);
    const checked=parse(candidate);if(checked.errors.length)throw Error('owned_writer_candidate_sfc_parse_failed');
    parser.parse(checked.descriptor.script.content,{sourceType:'unambiguous'});
    return {...result,eligible:edits.length>0,code:candidate,runtime_name:runtimeName,
      source_sha256:crypto.createHash('sha256').update(source).digest('hex'),target_sha256:crypto.createHash('sha256').update(code).digest('hex')};
  }catch(error){return {...result,error:error.message,eligible:false,code};}
}
module.exports={plan,inspection:Object.freeze({canonical,restored,lower})};
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(plan(input.source,input.code)));}
