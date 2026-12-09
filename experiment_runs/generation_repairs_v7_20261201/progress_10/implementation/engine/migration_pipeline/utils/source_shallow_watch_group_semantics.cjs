// Internal primitive shallow-watch scheduler. Admitted only by the complete source-owned planner.
module.exports = function(require) {
  const parser=require('@babel/parser'),t=require('@babel/types'),generate=require('@babel/generator').default;
  const traverse=require('@babel/traverse').default;
  const ident=s=>typeof s==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(s)
    &&!['data','watch','fire','initData','constructor','prototype','__proto__'].includes(s);
  const MARK='__sourceShallowWatchDispose_v7';
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||t.isIdentifier(n.property,{name}));
  function lowerHandler(handler,fields,setters,watched,payloadProof=null){
    if(!t.isObjectMethod(handler)||handler.kind!=='method'||handler.async||handler.generator||handler.params.length
        ||handler.body.directives?.length)throw Error('unsupported_watch_callback_shape');
    const copy=t.cloneNode(handler,true),file=t.file(t.program([t.expressionStatement(t.objectExpression([copy]))]));
    let root;traverse(file,{ObjectMethod(p){root=p;p.stop()}});
    root.traverse({
      Function(p){throw Error('nested_callback_receiver_unproven')},
      ReferencedIdentifier(p){if(!p.scope.getBinding(p.node.name))throw Error('callback_capture_unproven')},
      AssignmentExpression(){throw Error('callback_assignment_unproven')},
      UpdateExpression(){throw Error('callback_update_unproven')},
      NewExpression(){throw Error('callback_allocation_unproven')},
      CallExpression(p){
        const n=p.node;
        if(n.optional||!own(n.callee)||!setters.has(n.callee.property.name)||n.arguments.length!==2
          ||!t.isStringLiteral(n.arguments[0])||!fields.has(n.arguments[0].value)||watched.has(n.arguments[0].value)
          ||!p.parentPath.isExpressionStatement())throw Error('callback_effect_unproven');
        // Start with exception-free literal payloads. The complete future
        // source group must not substitute these for dynamic business values.
        const literal=x=>t.isBooleanLiteral(x)||t.isStringLiteral(x)||t.isNumericLiteral(x)||t.isNullLiteral(x)
          ||t.isArrayExpression(x)&&x.elements.every(v=>v&&literal(v))
          ||t.isObjectExpression(x)&&x.properties.every(v=>t.isObjectProperty(v)&&!v.computed
            &&(v.key.name??v.key.value)!=='__proto__'&&literal(v.value));
        const ordinary=payloadProof?.payload(n.arguments[1]);
        if(!literal(n.arguments[1])&&!ordinary)throw Error('callback_payload_requires_separate_proof');
        p.replaceWith(t.callExpression(parser.parseExpression('this.data.set'),n.arguments.map(v=>ordinary?payloadProof.lower(v):t.cloneNode(v,true))));p.skip();
      },
      MemberExpression(p){if(!t.isThisExpression(p.node.object))return;
        if(p.node.computed||!(payloadProof?.reads??fields).has(p.node.property.name))throw Error('callback_instance_read_unproven');
        p.replaceWith(t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(p.node.property.name)]));p.skip();
      },
      ThisExpression(){throw Error('callback_instance_escape')}
    });
    return root.node.body;
  }
  function build(rows,fieldNames,setterNames,payloadProof=null){
    const fields=new Set(fieldNames),setters=new Set(setterNames),watched=new Set(rows.map(r=>r.field));
    if(rows.length<1||rows.length>8||watched.size!==rows.length||rows.some(r=>!ident(r.field)||!fields.has(r.field))
        ||fieldNames.some(n=>!ident(n))||!setters.size)throw Error('unsupported_watch_group');
    const handlers=rows.map(r=>lowerHandler(r.handler,fields,setters,watched,payloadProof));
    // A lexical block prevents scheduler temporaries from colliding with the
    // original created body. Registration is before source-created effects.
    const block=parser.parse(`{
      let alive=true,waiting=false,flushing=false,cursor=0;
      const queue=[],pending=[],previous=[],handlers=[];
      const reset=()=>{queue.length=0;pending.length=0;waiting=false;flushing=false;cursor=0;};
      const flush=()=>{if(!alive){reset();return;}flushing=true;
        try{for(cursor=0;cursor<queue.length;cursor++){if(!alive)break;const index=queue[cursor];pending[index]=false;handlers[index]();}}
        finally{reset();}};
      const enqueue=index=>{if(!alive||pending[index])return;pending[index]=true;
        queue.push(index);
        if(!waiting){waiting=true;Promise.resolve().then(flush);}};
      this.${MARK}=()=>{alive=false;queue.length=0;pending.length=0;};
    }`).program.body[0];
    const variables=block.body.find(n=>t.isVariableDeclaration(n)&&n.declarations.some(d=>t.isIdentifier(d.id,{name:'queue'}))).declarations;
    variables.find(d=>d.id.name==='previous').init=t.arrayExpression(rows.map(r=>parser.parseExpression(`this.data.get(${JSON.stringify(r.field)})`)));
    variables.find(d=>d.id.name==='handlers').init=t.arrayExpression(handlers.map((body,i)=>{
      const guard=parser.parse(`const current=this.data.get(${JSON.stringify(rows[i].field)});
        if(!((current!==previous[${i}]&&(current===current||previous[${i}]===previous[${i}]))
          ||(current!==null&&typeof current==='object')))return;
        previous[${i}]=current;`,{allowReturnOutsideFunction:true}).program.body;
      return t.arrowFunctionExpression([],t.blockStatement([...guard,...body.body]));
    }));
    rows.forEach((r,i)=>block.body.push(parser.parse(`this.watch(${JSON.stringify(r.field)},()=>enqueue(${i}));`).program.body[0]));
    return {block,cleanup:parser.parse(`this.${MARK}();`).program.body[0],marker:MARK,
      scope:payloadProof?'vue3_same_instance_pre_watch_fifo_source_internal_ordinary_record_payload':
        'staged_vue3_same_instance_pre_watch_fifo_exception_free_literal_callback_payloads',
      production_admission:false,code:generate(block).code};
  }
  return {build,lowerHandler,MARK};
};
