'use strict';
// Reentry of an existing model-produced San repair. No original component or
// second template is embedded as metadata. Reconstruct the analysis projection
// and regenerate the COMPLETE owned portion before trusting any private name.
const path=require('node:path'),crypto=require('node:crypto'),engine=require('node:module').createRequire(path.join(__dirname,'../../../package.json')),
  {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),traverse=engine('@babel/traverse').default,
  generate=engine('@babel/generator').default,h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),
  {parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),{assemble}=require('./compiler.cjs');
const own=(node,name)=>t.isMemberExpression(node)&&!node.computed&&t.isThisExpression(node.object)&&t.isIdentifier(node.property,{name}),
  hash=text=>crypto.createHash('sha256').update(text).digest('hex'),
  removeEmpty=node=>{if(!node||typeof node!=='object')return node;if(Array.isArray(node))return node.filter(n=>!t.isEmptyStatement(n)).map(removeEmpty);
    const copy={...node};for(const name of t.VISITOR_KEYS[node.type]??[])copy[name]=removeEmpty(node[name]);return copy;},
  canonicalAst=ast=>JSON.stringify(h.clean(removeEmpty(ast))),
  astOf=text=>parser.parse(text,{sourceType:'unambiguous'});
function signature(code){
  const result=parse(code),d=result.descriptor;
  if(result.errors.length||!d.script||!d.template||d.scriptSetup||d.customBlocks.length)throw Error('owner_artifact_sfc_shape_unproven');
  return JSON.stringify({script:canonicalAst(astOf(d.script.content)),script_attrs:d.script.attrs,
    template:d.template.content,template_attrs:d.template.attrs,styles:d.styles.map(s=>({attrs:s.attrs,content:s.content}))});
}
function project(source,code){
  const parsed=parse(code),d=parsed.descriptor,src=parse(source);
  if(parsed.errors.length||src.errors.length||!d.script||!src.descriptor.script)throw Error('owner_artifact_script_required');
  const ast=astOf(d.script.content),sa=astOf(src.descriptor.script.content),root=parentOf(ast),sr=h.sourceParent(sa),compiled=h.one(root,'compiled');
  const first=compiled?.body?.body.find(statement=>t.isExpressionStatement(statement)&&t.isAssignmentExpression(statement.expression)
    &&t.isMemberExpression(statement.expression.left)&&!statement.expression.left.computed
    &&t.isThisExpression(statement.expression.left.object)&&/^__sourceOwners_[0-9a-f]+_*$/.test(statement.expression.left.property.name));
  if(!first)throw Error('owner_artifact_root_setup_missing');
  const namespace=first.expression.left.property.name,writer=compiled.body.body.find(statement=>t.isExpressionStatement(statement)
    &&t.isAssignmentExpression(statement.expression)&&t.isCallExpression(statement.expression.right)
    &&t.isIdentifier(statement.expression.right.callee,{name:namespace+'Bridge'}))?.expression.left.property.name;
  if(!writer||!/^__sourceOwnedWriter_[0-9a-f]+_*$/.test(writer))throw Error('owner_artifact_writer_binding_missing');
  const member=(name,method)=>t.memberExpression(t.memberExpression(t.thisExpression(),t.identifier(name)),t.identifier(method)),
    assignment=statement=>t.isExpressionStatement(statement)&&t.isAssignmentExpression(statement.expression,{operator:'='})?statement.expression:null;
  const queue=[[sr,root]],seen=new Set();
  function tail(owner,label,predicates){
    const hook=h.one(owner,label);if(!t.isObjectMethod(hook))throw Error('owner_artifact_owned_hook_missing:'+label);
    hook.body.body=hook.body.body.filter(statement=>!t.isEmptyStatement(statement));
    for(let i=predicates.length-1;i>=0;i--){if(!predicates[i](hook.body.body.at(-1)))throw Error('owner_artifact_hook_tail_mismatch:'+label);hook.body.body.pop();}
  }
  const assigned=name=>statement=>own(assignment(statement)?.left,name),
    called=(name,method)=>statement=>t.isExpressionStatement(statement)&&t.isCallExpression(statement.expression)
      &&h.same(statement.expression.callee,member(name,method));
  for(const [s,o]of queue){
    if(!h.safe(s)||!h.safe(o)||seen.has(o))throw Error('owner_artifact_unique_registered_pair_required');seen.add(o);
    const setup=h.one(o,'compiled');if(!t.isObjectMethod(setup))throw Error('owner_artifact_setup_required');
    setup.body.body=setup.body.body.filter(statement=>!t.isEmptyStatement(statement));
    for(const predicate of [assigned(namespace),assigned(writer),assigned(namespace+'Methods'),called(namespace,'prepare')]){
      if(!predicate(setup.body.body[0]))throw Error('owner_artifact_setup_prefix_mismatch');setup.body.body.shift();
    }
    tail(o,'inited',[assigned(namespace+'Lists'),assigned(namespace+'Off')]);
    tail(o,'disposed',[called(namespace+'Off','dispose'),called(namespace+'Lists','dispose'),called(namespace+'Methods','dispose'),
      ...(o===root?[called(namespace,'dispose')]:[])]);
    const attached=h.one(o,'attached'),mounted=h.one(s,'mounted');
    if(mounted){
      if(!t.isObjectMethod(attached))throw Error('owner_artifact_mounted_wrapper_missing');
      const body=attached.body.body.filter(statement=>!t.isEmptyStatement(statement)),call=body[0]?.expression,callback=call?.arguments?.[1];
      if(!called(namespace,'mounted')(body[0])||call.arguments.length!==2||!t.isThisExpression(call.arguments[0])
        ||!t.isArrowFunctionExpression(callback)||callback.params.length||!t.isBlockStatement(callback.body)
        ||body.length!==(o===root?2:1)||o===root&&!called(namespace,'flushMounted')(body[1]))throw Error('owner_artifact_mounted_wrapper_mismatch');
      attached.body=t.cloneNode(callback.body,true);
    }else if(o===root){
      if(!t.isObjectMethod(attached))throw Error('owner_artifact_root_mount_flush_missing');
      const body=attached.body.body.filter(statement=>!t.isEmptyStatement(statement));
      if(!called(namespace,'flushMounted')(body[0]))throw Error('owner_artifact_root_mount_flush_mismatch');attached.body.body=body.slice(1);
    }
    const methods=h.one(s,'methods')?.value;
    for(const sourceMethod of methods?.properties??[]){
      const method=h.one(o,key(sourceMethod)==='initData'?'initDataImpl':key(sourceMethod));if(!t.isObjectMethod(method))continue;
      const file=t.file(t.program([t.expressionStatement(t.objectExpression([method]))]));
      traverse(file,{CallExpression:{exit(p){
        const n=p.node,c=n.callee;if(!t.isMemberExpression(c)||c.computed||!own(c.object,writer))return;
        const args=n.arguments,operation=c.property.name;
        const property=(object,key)=>t.memberExpression(object,t.isStringLiteral(key)&&/^[$A-Z_a-z][$\w]*$/.test(key.value)?t.identifier(key.value):key,
          !(t.isStringLiteral(key)&&/^[$A-Z_a-z][$\w]*$/.test(key.value)));
        if(operation==='set'&&args.length===3)p.replaceWith(t.assignmentExpression('=',property(args[0],args[1]),args[2]));
        else if(operation==='array'&&args.length===3&&t.isStringLiteral(args[0])&&['push','unshift','splice','pop','shift','sort','reverse'].includes(args[0].value)
          &&t.isArrayExpression(args[2])&&args[2].elements.every(Boolean))p.replaceWith(t.callExpression(t.memberExpression(args[1],t.identifier(args[0].value)),args[2].elements));
        else if(['update','updateRoot'].includes(operation)&&args.length===4&&t.isStringLiteral(args[2])&&['++','--'].includes(args[2].value)&&t.isBooleanLiteral(args[3]))
          p.replaceWith(t.updateExpression(args[2].value,property(args[0],args[1]),args[3].value));
        else throw Error('owner_artifact_writer_operation_unproven');
      }}});
    }
    const registry=h.one(s,'components')?.value;
    if(registry&&!h.safe(registry))throw Error('owner_artifact_registry_unproven');
    for(const item of registry?.properties??[]){const tag=key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,s,tag,false),b=h.registered(ast,o,tag,true);
      if(!a||!b)throw Error('owner_artifact_registered_child_missing');queue.push([a.object,b.object]);}
  }
  const declarations=new Set(['Deps','Cache','Jobs','Runtime','Lists','Bridge','Number','Bind','Make','Specs'].map(suffix=>namespace+suffix));
  let evaluateName;
  for(const statement of ast.program.body)if(t.isVariableDeclaration(statement)&&statement.declarations.some(v=>t.isIdentifier(v.id,{name:namespace+'Deps'}))){
    const extra=statement.declarations.filter(v=>!declarations.has(v.id.name));
    if(extra.length!==1||!t.isIdentifier(extra[0].id)||!/^__sourceIdentityProfile_[0-9a-f]+_*$/.test(extra[0].id.name))throw Error('owner_artifact_header_profile_unproven');
    evaluateName=extra[0].id.name;declarations.add(evaluateName);
  }
  if(!evaluateName)throw Error('owner_artifact_header_missing');
  let removed=0;
  ast.program.body=ast.program.body.filter(statement=>{
    if(!t.isVariableDeclaration(statement)||!statement.declarations.some(v=>t.isIdentifier(v.id)&&declarations.has(v.id.name)))return true;
    if(statement.kind!=='const'||statement.declarations.some(v=>!t.isIdentifier(v.id)||!declarations.has(v.id.name)))throw Error('owner_artifact_header_declaration_escape');
    removed+=statement.declarations.length;return false;
  });
  if(removed!==declarations.size)throw Error('owner_artifact_header_inventory_mismatch');
  const script=generate(removeEmpty(ast),{comments:false}).code;
  if(script.includes(namespace)||script.includes(writer)||script.includes(evaluateName))throw Error('owner_artifact_private_binding_escape');
  return {projection:code.slice(0,d.script.loc.start.offset)+script+code.slice(d.script.loc.end.offset),namespace,owners:seen.size};
}
function inspect(source,code){
  const result={landed:false,code,production_admission:false,diagnostic_waiver_allowed:false,source_rewritten:false,model_calls:0};
  try{
    const projected=project(source,code),rebuilt=assemble(source,projected.projection);
    if(!rebuilt.eligible)throw Error('owner_artifact_rebuild_declined:'+rebuilt.error);
    if(signature(code)!==signature(rebuilt.code))throw Error('owner_artifact_complete_regeneration_mismatch');
    const script=parse(code).descriptor.script.content,scriptAst=astOf(script),safeSanReferences=[],trustedHeaderSpans=[];
    for(const statement of scriptAst.program.body)if(t.isVariableDeclaration(statement)
      &&statement.declarations.some(d=>t.isIdentifier(d.id)&&[projected.namespace+'Deps',projected.namespace+'Make'].includes(d.id.name)))
      trustedHeaderSpans.push([Buffer.byteLength(script.slice(0,statement.start),'utf8'),Buffer.byteLength(script.slice(0,statement.end),'utf8')]);
    traverse(scriptAst,{Program(p){const binding=p.scope.getBinding('san');
      for(const ref of binding?.referencePaths??[]){const parent=ref.parentPath;
        if(parent.isCallExpression()&&t.isIdentifier(parent.node.callee)
          &&(parent.node.callee.name===projected.namespace+'Runtime'&&ref.key===0
            ||parent.node.callee.name===projected.namespace+'Lists'&&ref.key===1))safeSanReferences.push(ref.node.start);
      }
    }});
    return {...result,landed:true,...projected,source_sha256:hash(source),artifact_sha256:hash(code),
      projection_sha256:hash(projected.projection),whole_owned_artifact_regenerated:true,
      safe_native_san_reference_offsets:safeSanReferences,
      trusted_header_utf8_spans:trustedHeaderSpans,
      owner_contracts:rebuilt.owners,
      compiler_methods:rebuilt.writer_methods,source_watch_effects_bound:rebuilt.source_watch_callbacks_and_effect_graph_bound,
      not_a_whole_component_equivalence_claim:true};
  }catch(error){return {...result,reason:error.message};}
}
function repair(source,code){
  if(code.includes('__sourceOwners_'))return inspect(source,code);
  const proposal=assemble(source,code);if(!proposal.eligible)return {landed:false,code,production_admission:false,reason:proposal.error};
  const checked=inspect(source,proposal.code);
  return checked.landed?checked:{...checked,code};
}
exports.inspect=inspect;exports.repair=repair;exports.project=project;
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));try{
  process.stdout.write(JSON.stringify((input.repair?repair:inspect)(input.source,input.code)));
}catch(error){process.stdout.write(JSON.stringify({landed:false,code:input.code,reason:error.message}));process.exitCode=1;}}

