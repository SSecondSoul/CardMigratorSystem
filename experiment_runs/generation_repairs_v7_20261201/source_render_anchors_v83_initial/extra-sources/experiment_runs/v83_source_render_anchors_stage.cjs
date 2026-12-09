'use strict';
// A bounded scheduling prerequisite, not an arbitrary computed interpreter.
// A callback that replaces an unconditionally render-read root with a fresh
// object/array supplies a render invalidation on normal completion. Exception
// behavior, computed caches, child owners and Target writes are separate gates.
const engine=require('node:module').createRequire(require('node:path').join(__dirname,'../migration_system/engine/package.json'));
function analyze(source,code){
  const {parse}=engine('@vue/compiler-sfc'),dom=engine('@vue/compiler-dom'),parser=engine('@babel/parser'),t=engine('@babel/types'),
    h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
    {normalize}=engine('./migration_pipeline/utils/source_parent_watch_semantics.cjs'),
    traverse=engine('@babel/traverse').default,generate=engine('@babel/generator').default;
  const result={production_admission:false,watchers:[],methods:[],unconditional_root_reads:[],exception_publication_proven:false,
    computed_invalidation_proven:false,child_owner_contracts_proven:false};
  const union=(...sets)=>new Set(sets.flatMap(s=>[...s])),intersect=(a,b)=>new Set([...a].filter(x=>b.has(x)));
  const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object);
  const canon=n=>generate(h.clean(n),{compact:true,comments:false}).code;
  try{
    const s=parse(source),d=parse(code);if(s.errors.length||d.errors.length||!s.descriptor.script||!d.descriptor.script
      ||s.descriptor.scriptSetup||d.descriptor.scriptSetup||!s.descriptor.template)throw Error('ordinary_source_target_sfc_required');
    const a=parser.parse(s.descriptor.script.content,{sourceType:'unambiguous'}),b=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),
      root=h.sourceParent(a),target=parentOf(b),methods=h.one(root,'methods')?.value,fields=h.declared(root,true),watch=h.one(root,'watch')?.value;
    if(!h.safe(root)||!h.safe(target)||!h.safe(methods)||!h.safe(watch))throw Error('closed_owner_options_required');
    function reads(n,locals){
      if(!n)return new Set();
      if(t.isIdentifier(n))return fields.has(n.name)&&!locals.has(n.name)?new Set([n.name]):new Set();
      if(t.isMemberExpression(n))return union(reads(n.object,locals),n.computed?reads(n.property,locals):[]);
      if(t.isLogicalExpression(n))return reads(n.left,locals);
      if(t.isConditionalExpression(n))return union(reads(n.test,locals),intersect(reads(n.consequent,locals),reads(n.alternate,locals)));
      if(t.isArrowFunctionExpression(n)||t.isFunctionExpression(n))return new Set();
      if(t.isCallExpression(n))return union(reads(n.callee,locals),...n.arguments.map(x=>reads(x,locals)));
      if(t.isObjectProperty(n))return union(n.computed?reads(n.key,locals):[],reads(n.value,locals));
      if(t.isObjectMethod(n))return new Set();
      return union(...(t.VISITOR_KEYS[n.type]??[]).flatMap(k=>Array.isArray(n[k])?n[k].map(v=>reads(v,locals)):[reads(n[k],locals)]));
    }
    const expr=(raw,locals)=>reads(parser.parseExpression(raw),locals);
    function template(node,locals){
      if(node.type===5)return expr(node.content.content,locals);
      if(node.type!==1)return union(...(node.children??[]).map(child=>template(child,locals)));
      const directives=node.props.filter(p=>p.type===7);
      if(directives.some(p=>['else','else-if'].includes(p.name)))return new Set();
      const condition=directives.find(p=>p.name==='if');if(condition)return expr(condition.exp.content,locals);
      const loop=directives.find(p=>p.name==='for');
      if(loop){const match=/\s+(?:in|of)\s+([\s\S]+)$/.exec(loop.exp?.content??'');
        if(!match)throw Error('source_loop_read_unproven');return expr(match[1],locals);}
      return union(...directives.filter(p=>['bind','model','show','text','html'].includes(p.name)&&p.exp).map(p=>expr(p.exp.content,locals)),
        ...(node.children??[]).map(child=>template(child,locals)));
    }
    const anchors=template(dom.parse(s.descriptor.template.content),new Set());result.unconditional_root_reads=[...anchors].sort();
    const memo=new Map(),active=new Set();
    function alpha(method){const ast=t.file(t.program([t.expressionStatement(t.objectExpression([JSON.parse(JSON.stringify(method))]))])),bindings=[];
      traverse(ast,{BindingIdentifier(p){const binding=p.scope.getBinding(p.node.name);if(binding&&!bindings.includes(binding))bindings.push(binding)}});
      let fresh='__anchorLocal_';while(canon(ast).includes(fresh))fresh+='_';
      bindings.forEach((binding,index)=>binding.scope.rename(binding.identifier.name,fresh+index));
      bindings.forEach((binding,index)=>binding.scope.rename(binding.identifier.name,'__anchorBinding'+index));return canon(ast);
    }
    const supported=m=>t.isObjectMethod(m)&&m.kind==='method'&&!m.async&&!m.generator;
    function method(name){
      if(memo.has(name))return memo.get(name);
      if(active.has(name))throw Error('recursive_anchor_call_graph');
      const src=h.one(methods,name),tar=h.one(target,name);
      if(!supported(src)||!supported(tar)||alpha(normalize(src,fields))!==alpha(normalize(tar,fields)))throw Error('complete_source_target_anchor_method_mismatch:'+name);
      active.add(name);const paths=statements(src.body.body,new Set());active.delete(name);
      const fresh=paths.length?paths.reduce(intersect):new Set();memo.set(name,fresh);
      result.methods.push({name,normal_completion_fresh_roots:[...fresh].sort(),source_target_complete_method_match:true});return fresh;
    }
    function effects(n){
      if(!n||t.isFunction(n))return new Set();
      if(t.isAssignmentExpression(n)){
        const children=union(effects(n.left),effects(n.right));
        if(n.operator==='='&&own(n.left)&&fields.has(n.left.property.name)&&(t.isObjectExpression(n.right)||t.isArrayExpression(n.right)))children.add(n.left.property.name);
        return children;
      }
      if(t.isCallExpression(n))return union(effects(n.callee),...n.arguments.map(effects),own(n.callee)?method(n.callee.property.name):[]);
      if(t.isLogicalExpression(n))return effects(n.left);
      if(t.isConditionalExpression(n))return union(effects(n.test),intersect(effects(n.consequent),effects(n.alternate)));
      if(t.isObjectMethod(n))return new Set();
      return union(...(t.VISITOR_KEYS[n.type]??[]).flatMap(k=>Array.isArray(n[k])?n[k].map(effects):[effects(n[k])]));
    }
    // Paths include every explicit normal return, as well as fallthrough.
    // Thrown exits are not normal completions and are explicitly not certified.
    function statements(nodes,incoming){
      let continuing=[incoming],returns=[];
      for(const node of nodes){const next=[];
        for(const before of continuing){
          if(t.isReturnStatement(node)){returns.push(union(before,effects(node.argument)));continue;}
          if(t.isThrowStatement(node))continue;
          if(t.isIfStatement(node)){
            const base=union(before,effects(node.test));
            const branches=[node.consequent,node.alternate];
            for(const branch of branches){
              if(!branch){next.push(base);continue;}
              const result=flow(t.isBlockStatement(branch)?branch.body:[branch],base);next.push(...result.continuing);returns.push(...result.returns);
            }
          }else if(t.isBlockStatement(node)){
            const result=flow(node.body,before);next.push(...result.continuing);returns.push(...result.returns);
          }else if(t.isExpressionStatement(node)||t.isVariableDeclaration(node)||t.isEmptyStatement(node))next.push(union(before,effects(node)));
          else throw Error('source_anchor_control_flow_unproven:'+node.type);
        }
        continuing=next;if(!continuing.length)break;
      }
      return [...returns,...continuing];
    }
    function flow(nodes,incoming){
      // Keep return-vs-fallthrough distinction when nesting conditionals.
      let continuing=[incoming],returns=[];
      for(const node of nodes){const next=[];
        for(const before of continuing){
          if(t.isReturnStatement(node)){returns.push(union(before,effects(node.argument)));continue;}
          if(t.isThrowStatement(node))continue;
          if(t.isIfStatement(node)){
            const base=union(before,effects(node.test));
            for(const branch of [node.consequent,node.alternate]){
              if(!branch){next.push(base);continue;}
              const result=flow(t.isBlockStatement(branch)?branch.body:[branch],base);next.push(...result.continuing);returns.push(...result.returns);
            }
          }else if(t.isBlockStatement(node)){const result=flow(node.body,before);next.push(...result.continuing);returns.push(...result.returns);}
          else if(t.isExpressionStatement(node)||t.isVariableDeclaration(node)||t.isEmptyStatement(node))next.push(union(before,effects(node)));
          else throw Error('source_anchor_control_flow_unproven:'+node.type);
        }
        continuing=next;if(!continuing.length)break;
      }
      return {continuing,returns};
    }
    for(const prop of watch.properties){
      const field=key(prop),handler=t.isObjectMethod(prop)?prop:h.one(prop.value,'handler');
      const row={field,eligible:false,normal_flow_only:true,automatic_production_repair:false};result.watchers.push(row);
      try{
        if(!fields.has(field)||!supported(handler)||!t.isObjectProperty(prop)||!h.safe(prop.value)
          ||prop.value.properties.some(p=>!['handler','deep'].includes(key(p)))||!t.isBooleanLiteral(h.one(prop.value,'deep')?.value,{value:true}))throw Error('default_deep_watch_shape_required');
        const paths=statements(handler.body.body,new Set()),fresh=paths.length?paths.reduce(intersect):new Set(),visible=intersect(fresh,anchors);
        Object.assign(row,{eligible:visible.size>0,fresh_roots:[...fresh].sort(),render_anchors:[...visible].sort(),
          reason:visible.size?null:'no_guaranteed_fresh_unconditional_render_anchor'});
      }catch(error){row.reason=error.message;}
    }
    return result;
  }catch(error){return {...result,error:error.message};}
}
exports.analyze=analyze;
if(require.main===module){const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(analyze(p.source,p.code)));}
