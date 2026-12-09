// Staged source/target ownership proof; intentionally not a production adapter.
module.exports=function(require,queue){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),
    {one,safe,sourceParent,walk}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {key,parentOf}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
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
    const generated=queue.build(rows,[...fields],[...setters]);
    return {ast,root,rows,fields,setters,initial,generated,created:one(root,'created')};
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
      const factory=one(root,'initData'),inited=one(root,'inited');
      if(!fn(factory)||factory.body.body.length!==1||!t.isReturnStatement(factory.body.body[0])||!safe(factory.body.body[0].argument)
        ||!fn(inited))throw Error('target_state_or_initialization_unproven');
      const prefix=inited.body.body[0],groupPresent=prefix&&same(prefix,spec.generated.block),dispose=one(root,'disposed');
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
      const expectedHandlers=new Map(spec.rows.map(row=>[row.field,queue.lowerHandler(row.handler,spec.fields,spec.setters,new Set(spec.rows.map(r=>r.field)))]));
      const callbackBody=n=>t.isObjectMethod(n)&&fn(n)?n.body
        :(t.isArrowFunctionExpression(n)||t.isFunctionExpression(n))&&!n.async&&!n.generator&&!n.params.length&&t.isBlockStatement(n.body)?n.body:null;
      const matchedRegistrations=[];let bad=false;
      traverse(ast,{CallExpression(p){const n=p.node;if(n.start<root.start||n.end>root.end||!own(n.callee,'watch'))return;
        if(groupPresent&&n.start>=prefix.start&&n.end<=prefix.end)return;
        const owner=p.getFunctionParent(),st=p.parentPath,field=n.arguments[0]?.value;
        if(!owner?.isObjectMethod()||owner.node!==inited||!st.isExpressionStatement()||st.parent!==inited.body||n.optional
          ||n.arguments.length!==2||!t.isStringLiteral(n.arguments[0])||!expectedHandlers.has(field)
          ||!callbackBody(n.arguments[1])||!same(expectedHandlers.get(field),callbackBody(n.arguments[1])))bad=true;
        else matchedRegistrations.push({field,statement:st.node});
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
          if(!expectedHandlers.has(field)||!callbackBody(callback)||!same(expectedHandlers.get(field),callbackBody(callback)))throw Error('target_ignored_callback_changed');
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
        source_callback_payloads_preserved:true,source_created_body_matched:true,
        scheduler:spec.generated.scope,existing_generated_group:!!groupPresent,code:proposed,changes,
        needs_production_caller_and_lifecycle_integration:true};
    }catch(e){return {eligible:false,production_admission:false,reason:e.message};}
  }
  return {sourceSpec,plan};
};
