'use strict';
const {createRequire}=require('node:module'),path=require('node:path');
const engineRequire=createRequire(path.join(__dirname,'../../package.json'));
// Restore a lost Source await Promise.all in an exact Target timeout wrapper.
// Existing Target method/callee bodies remain the implementation; no Source SFC
// compilation, whole-template replacement or async error-policy waiver.
function sourceAsyncAggregateEdits(source,code,require=engineRequire){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,
    {one,safe,sourceParent,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||t.isIdentifier(n.property,{name}))
  const method=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.generator&&n.params.every(t.isIdentifier)
  const print=n=>Array.isArray(n)?JSON.stringify(n.map(print)):generate(clean(n),{compact:true,comments:false}).code
  const equal=(a,b)=>print(a)===print(b)
  const walk=(n,fn)=>{if(!n||typeof n!=='object')return;if(Array.isArray(n)){n.forEach(v=>walk(v,fn));return}
    fn(n);for(const [k,v]of Object.entries(n))if(!['loc','extra','comments'].includes(k))walk(v,fn)}
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return []
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta),sm=one(sr,'methods')?.value
    if(!safe(sr)||!safe(tr)||!safe(sm)||['mixins','extends'].some(k=>one(sr,k)||one(tr,k))||one(tr,'data')||one(tr,'fire'))return []
    const data=one(sr,'data'),initial=method(data)&&data.body.body.length===1&&t.isReturnStatement(data.body.body[0])&&data.body.body[0].argument
    if(!safe(initial)||initial.properties.some(p=>!t.isObjectProperty(p)||p.computed))return []
    const fields=new Set(initial.properties.map(key)),methods=new Set(sm.properties.map(key))
    if([...fields].some(k=>!k||['data','watch','fire','__proto__','constructor','prototype'].includes(k)))return []
    let native=true,san
    for(const ast of [sa,ta])traverse(ast,{Scope(p){if(['Promise','setTimeout','Reflect','Object'].some(n=>p.scope.hasOwnBinding(n)))native=false},
      AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object
        if(t.isIdentifier(n)&&['Promise','setTimeout','san'].includes(n.name))native=false},
      CallExpression(p){if(t.isIdentifier(p.node.callee)&&['eval','Function'].includes(p.node.callee.name))native=false}})
    traverse(ta,{Program(p){san=p.scope.getBinding('san');if(p.scope.getBinding('require')||p.scope.getBinding('module'))native=false}})
    if(!native||!san?.constant||!san.path.isVariableDeclarator()||san.path.parent.kind!=='const')return []
    const init=san.path.node.init
    if(!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1||!t.isStringLiteral(init.arguments[0],{value:'san'}))return []
    const normalize=m=>{
      const file=t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(m,true)]))]))
      traverse(file,{UnaryExpression(p){if(p.node.operator==='!'&&t.isNumericLiteral(p.node.argument))p.replaceWith(t.booleanLiteral(!p.node.argument.value))},
        CallExpression(p){const n=p.node
          if(!t.isMemberExpression(n.callee)||n.callee.computed||!own(n.callee.object,'data'))return
          const [arg,value]=n.arguments
          if(!t.isStringLiteral(arg)||!fields.has(arg.value))throw Error('unknown_data_path')
          const name=n.callee.property.name,member=t.memberExpression(t.thisExpression(),t.identifier(arg.value))
          if(name==='get'&&n.arguments.length===1)p.replaceWith(member)
          else if(name==='set'&&n.arguments.length===2&&p.parentPath.isExpressionStatement())p.replaceWith(t.assignmentExpression('=',member,value))
          else throw Error('unproven_data_operation')
        },MemberExpression(p){if(own(p.node,'fire')){
          if(!p.parentPath.isCallExpression()||p.key!=='callee'||p.parent.arguments.length!==2)throw Error('escaped_event_api')
          p.node.property=t.identifier('$emit')
        }}})
      return file.program.body[0].expression.properties[0]
    }
    const delayed=(src,dst)=>{
      const slots=src.body.body.map((n,i)=>t.isExpressionStatement(n)&&t.isAwaitExpression(n.expression)?i:-1).filter(i=>i>=0)
      if(slots.length!==1)return null
      const index=slots[0],wait=src.body.body[index],sourcePromise=wait.expression.argument
      if(!t.isNewExpression(sourcePromise)||!t.isIdentifier(sourcePromise.callee,{name:'Promise'})||sourcePromise.arguments.length!==1)return null
      const sourceExecutor=sourcePromise.arguments[0]
      if(!t.isArrowFunctionExpression(sourceExecutor)||sourceExecutor.async||sourceExecutor.params.length!==1||!t.isIdentifier(sourceExecutor.params[0]))return null
      const sourceTimer=t.isBlockStatement(sourceExecutor.body)&&sourceExecutor.body.body.length===1
        ?sourceExecutor.body.body[0].expression:sourceExecutor.body
      if(!t.isCallExpression(sourceTimer)||!t.isIdentifier(sourceTimer.callee,{name:'setTimeout'})||sourceTimer.arguments.length!==2
        ||!t.isIdentifier(sourceTimer.arguments[0],{name:sourceExecutor.params[0].name})||!t.isNumericLiteral(sourceTimer.arguments[1])
        ||sourceTimer.arguments[1].value<0||!Number.isFinite(sourceTimer.arguments[1].value))return null
      const last=dst.body.body.at(-1),promise=t.isReturnStatement(last)&&last.argument
      if(!t.isNewExpression(promise)||!t.isIdentifier(promise.callee,{name:'Promise'})||promise.arguments.length!==1)return null
      const executor=promise.arguments[0]
      if(!t.isArrowFunctionExpression(executor)||executor.async||executor.params.length!==1||!t.isIdentifier(executor.params[0])
        ||!t.isBlockStatement(executor.body)||executor.body.body.length!==1)return null
      const timer=executor.body.body[0].expression
      if(!t.isCallExpression(timer)||!t.isIdentifier(timer.callee,{name:'setTimeout'})||timer.arguments.length!==2
        ||!t.isNumericLiteral(timer.arguments[1])||timer.arguments[1].value<0||!Number.isFinite(timer.arguments[1].value))return null
      const callback=timer.arguments[0]
      if(!t.isArrowFunctionExpression(callback)||callback.async||callback.params.length||!t.isBlockStatement(callback.body))return null
      const completion=callback.body.body.at(-1)?.expression
      if(!t.isCallExpression(completion)||!t.isIdentifier(completion.callee,{name:executor.params[0].name})||completion.arguments.length)return null
      let references=0,bad=false
      walk(executor.body,n=>{if(t.isIdentifier(n,{name:executor.params[0].name}))references++
        if(t.isFunction(n)&&n!==callback&&!t.isArrowFunctionExpression(n))bad=true})
      if(references!==1||bad)return null
      const fixed=t.cloneNode(dst,true)
      fixed.async=true
      fixed.body.body=[...fixed.body.body.slice(0,-1),t.cloneNode(wait,true),...callback.body.body.slice(0,-1).map(n=>t.cloneNode(n,true))]
      return equal(normalize(fixed),src)?fixed:null
    }
    const edits=[]
    for(const src of sm.properties){try{
      const dst=one(tr,key(src))
      if(!method(src)||!src.async||!method(dst)||dst.async||!equal(src.params,dst.params))continue
      const continuation=delayed(src,dst)
      if(continuation){edits.push({start:y.loc.start.offset+dst.start,end:y.loc.start.offset+dst.end,
        replacement:generate(continuation,{comments:false}).code,rule:'source_matched_async_delay_continuation_v36',method:key(src)});continue}
      const sourceTry=src.body.body.at(-1),last=dst.body.body.at(-1)
      if(!t.isTryStatement(sourceTry)||!sourceTry.finalizer||!t.isReturnStatement(last))continue
      const awaits=sourceTry.block.body.map((n,i)=>t.isExpressionStatement(n)&&t.isAwaitExpression(n.expression)?i:-1).filter(i=>i>=0)
      if(awaits.length!==1)continue
      const index=awaits[0],all=sourceTry.block.body[index].expression.argument
      if(!t.isCallExpression(all)||all.optional||!t.isMemberExpression(all.callee)||all.callee.computed
        ||!t.isIdentifier(all.callee.object,{name:'Promise'})||!t.isIdentifier(all.callee.property,{name:'all'})
        ||all.arguments.length!==1||!t.isArrayExpression(all.arguments[0]))continue
      const calls=all.arguments[0].elements
      if(calls.length<2||calls.length>8||calls.some(n=>!t.isCallExpression(n)||n.optional||!own(n.callee)||!methods.has(n.callee.property.name)))continue
      const promise=last.argument,executor=t.isNewExpression(promise)&&t.isIdentifier(promise.callee,{name:'Promise'})&&promise.arguments.length===1&&promise.arguments[0]
      if(!t.isArrowFunctionExpression(executor)||executor.async||executor.params.length!==1||!t.isIdentifier(executor.params[0])
        ||!t.isBlockStatement(executor.body)||executor.body.body.length!==1)continue
      const timer=executor.body.body[0]?.expression,callback=t.isCallExpression(timer)&&t.isIdentifier(timer.callee,{name:'setTimeout'})&&timer.arguments.length===2&&t.isNumericLiteral(timer.arguments[1],{value:0})&&timer.arguments[0]
      if(!t.isArrowFunctionExpression(callback)||callback.async||callback.params.length||!t.isBlockStatement(callback.body)||callback.body.body.length!==1
        ||!t.isTryStatement(callback.body.body[0]))continue
      const attempt=callback.body.body[0],resolve=attempt.finalizer?.body.at(-1)?.expression
      if(!t.isCallExpression(resolve)||!t.isIdentifier(resolve.callee,{name:executor.params[0].name})||resolve.arguments.length)continue
      let resolutionReferences=0,receiverSafe=true
      walk(executor.body,n=>{if(t.isIdentifier(n,{name:executor.params[0].name}))resolutionReferences++
        if(t.isFunction(n)&&n!==callback&&!t.isArrowFunctionExpression(n))receiverSafe=false})
      if(resolutionReferences!==1||!receiverSafe)continue
      const got=attempt.block.body.slice(index,index+calls.length)
      if(got.length!==calls.length||got.some((s,i)=>!t.isExpressionStatement(s)||!equal(normalize(t.objectMethod('method',t.identifier('same'),[],t.blockStatement([s]))).body.body[0].expression,calls[i])))continue
      const fixed=t.cloneNode(dst,true),body=t.cloneNode(attempt,true)
      body.finalizer.body.pop()
      body.block.body.splice(index,calls.length,t.expressionStatement(t.awaitExpression(t.callExpression(t.memberExpression(t.identifier('Promise'),t.identifier('all')),
        [t.arrayExpression(got.map(s=>t.cloneNode(s.expression,true)))]))))
      fixed.async=true;fixed.body.body=[...fixed.body.body.slice(0,-1),body]
      if(!equal(normalize(fixed),src))continue
      edits.push({start:y.loc.start.offset+dst.start,end:y.loc.start.offset+dst.end,
        replacement:generate(fixed,{comments:false}).code,rule:'source_matched_async_aggregate_wait_v35',method:key(src)})
    }catch(_){/* An unsupported method cannot cancel another independent full-body proof. */}}
    return edits
  }catch{return []}
}


function analyze(input){
  const sequential=require('./source_async_sequential_semantics.cjs').analyze(input);
  const ordinary=sourceAsyncAggregateEdits(input.vue||'',input.code),edits=[...ordinary,...sequential.edits];
  const findings=[...ordinary.map(e=>({
    code:e.rule==='source_matched_async_delay_continuation_v36'?'source_async_delay_continuation_not_landed':'source_async_aggregate_wait_not_landed',location:'script.parent.'+e.method+(e.rule==='source_matched_async_delay_continuation_v36'?'/async-delay':'/async-aggregate'),
    message:e.rule==='source_matched_async_delay_continuation_v36'?'Source awaits a timer before its continuation; the matched Target timeout callback changes the returned value, rejection or delay contract.':'Source awaits all child operations before subsequent effects and finally; the matched Target timeout wrapper starts them without waiting.'})),...sequential.findings];
  let code=input.code;
  if(input.repair)for(const e of [...edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
  return {code,findings,edits,changes:input.repair&&edits.length?[...new Set(edits.map(e=>e.rule))]:[],
    proof_scope:'Complete Source aggregate caller body only; helper implementations and framework error policies remain separate checks.'};
}
module.exports={sourceAsyncAggregateEdits,analyze};
if(require.main===module){const fs=require('fs');process.stdout.write(JSON.stringify(analyze(JSON.parse(fs.readFileSync(0,'utf8')))));}





